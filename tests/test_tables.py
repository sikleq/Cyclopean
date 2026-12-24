"""Stats tables: the hero / unit column functions against values from the original sheet, and the table pages
(builders/tables_pages.py)."""
import json
import re
from pathlib import Path

from pipeline.hero_table import evaluate
from pipeline.unit_table import evaluate as unit_eval

from tests.helpers import site_css


def _hero(weapon: dict, **stats) -> tuple[dict, dict]:
    hero = {
        'm_mapBoundAbilities': {'ESlot_Weapon_Primary': 'w'},
        'm_mapStartingStats': stats,
        'm_mapStandardLevelUpUpgrades': {'MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL': 0.226286},
        'm_mapLevelInfo': {str(i): {'m_bUseStandardUpgrade': i > 1} for i in range(1, 16)},
    }
    return hero, {'w': {'m_WeaponInfo': weapon}}


def test_abrams_like_single_bullet_reload_matches_sheet():
    hero, abilities = _hero({'m_flBulletDamage': 4.05, 'm_iBullets': 9, 'm_flCycleTime': 0.6, 'm_iClipSize': 9,
                             'm_reloadDuration': 0.3525, 'm_bReloadSingleBullets': True,
                             'm_flReloadSingleBulletsInitialDelay': 0.705}, EMaxHealth=570)
    v = evaluate(hero, abilities)
    assert round(v['reload'], 4) == 1.0575                       # sheet value
    assert round(v['reload_full'], 4) == round(0.705 + 9 * 0.3525, 4)
    assert round(v['bullet_dmg_max'], 3) == round(4.05 + 0.226286 * 14, 3)   # 14 boons, as in the sheet
    assert round(v['dps'], 2) == round(4.05 * 9 / 0.6, 2)
    assert v['hp'] == 570


def test_a_headshot_counts_the_shooters_own_scale():
    """The column read the gun alone, 1.65 for all: Drifter's own scale 0.55 makes it 1.3575 (mechanics base,
    crit_headshot F8 / F14), and a gun that cannot crit has no headshot number (F28 / F33: Paige)."""
    from pipeline.hero_table import evaluate_alt
    gun = {'m_flBulletDamage': 10, 'm_flCycleTime': 0.2, 'm_flCritBonusStart': 1.65}
    for scale, want in ((0.55, 1.3575), (0.6, 1.39), (0.7, 1.455), (0.75, 1.4875), (0.8, 1.52), (1.0, 1.65)):
        assert evaluate(*_hero(gun, ECritDamageBonusScale=scale))['headshot'] == want
    assert evaluate(*_hero(gun))['headshot'] == 1.65                               # no such stat before build 5247
    assert evaluate(*_hero({**gun, 'm_bCanCrit': True}))['headshot'] == 1.65
    assert evaluate(*_hero({**gun, 'm_bCanCrit': False}))['headshot'] is None
    assert evaluate(*_hero({'m_flBulletDamage': 10}))['headshot'] is None
    hero, abilities = _hero(gun, ECritDamageBonusScale=0.8)
    hero['m_mapBoundAbilities']['ESlot_Weapon_Secondary'] = 'alt'
    abilities['alt'] = {'m_WeaponInfo': gun}
    assert evaluate_alt(hero, abilities)['headshot'] == 1.52                       # the scale is the hero's


def test_the_built_table_has_every_heros_own_headshot():
    import json
    from pathlib import Path
    from builders.tables_pages import _fmt
    t = json.loads((Path(__file__).resolve().parent.parent / 'data/tables/heroes.json').read_text('utf-8'))
    digits = next(c['digits'] for c in t['columns'] if c['key'] == 'headshot')
    rows = {h['name']: h for h in t['heroes']}
    shown = {n: _fmt(rows[n]['values']['headshot'], digits) for n in ('Haze', 'Drifter', 'Celeste', 'The Doorman')}
    assert shown == {'Haze': '1.65', 'Drifter': '1.3575', 'Celeste': '1.4875', 'The Doorman': '1.455'}
    assert rows['Paige']['values']['headshot'] is None and rows['Viscous']['alt']['values']['headshot'] is None
    # The Doorman's own nerfs are in the history beside the gun's
    assert [round(s[3], 4) for s in rows['The Doorman']['history']['headshot']] == [1.8, 1.6, 1.4875, 1.455]


def test_the_alt_fire_has_its_own_gun_numbers():
    """Review 2026-10-05: Viscous, Shiv, Yamato showed only a slim "Alt fire" line — no file the site reads carried the
    alt gun's numbers. The gun bound to ESlot_Weapon_Secondary is evaluated like the gun on the weapon alone (per-boon
    growth is the hero's), with what one shot takes of the clip; None for a hero without one, MISSING for an alt fire
    the build cut from abilities.vdata."""
    from pipeline.hero_table import ALT_COLUMNS, MISSING, evaluate_alt
    hero, abilities = _hero({'m_flBulletDamage': 10.34, 'm_flCycleTime': 0.21, 'm_iClipSize': 20})
    assert evaluate_alt(hero, abilities) is None
    hero['m_mapBoundAbilities']['ESlot_Weapon_Secondary'] = 'alt'
    abilities['alt'] = {'m_mapWeaponInfos': {'primary': {
        'm_flBulletDamage': 42, 'm_flCycleTime': 1.26, 'm_iClipSize': 10, 'm_reloadDuration': 2.1,
        'm_iAmmoConsumedPerShot': 5, 'm_flBulletSpeed': 1500, 'm_flRange': 1000}}}
    v = evaluate_alt(hero, abilities, 6746)
    assert v['bullet_dmg'] == 42 and round(v['dps'], 2) == round(42 / 1.26, 2) and v['ammo_shot'] == 5
    assert round(v['bullet_speed'], 1) == 38.1 and round(v['range'], 1) == 25.4 and v['clip'] == 10
    assert 'dps_max' not in v and 'bullet_dmg_lvl' not in v and set(v) == {c.key for c in ALT_COLUMNS}
    # the primary's numbers stay the primary's
    assert evaluate(hero, abilities)['bullet_dmg'] == 10.34
    # a hero in development firing another hero's guns: the stand-in's alt fire is not its own
    assert set(evaluate_alt(hero, abilities, borrowed=True).values()) == {MISSING}
    del abilities['alt']
    assert set(evaluate_alt(hero, abilities).values()) == {MISSING}


def test_burst_weapon_bullets_per_second():
    """A burst of n waits the gap after every bullet, the last too, then the cycle: n / (n × gap + cycle) (the game's
    ERoundsPerSecond, mechanics base weapon_damage F52 / F56: Seven 3 / (3 × 0.084 + 0.2625) = 5.83). It was
    (n − 1) × gap, ~20% too many bullets for burst guns."""
    hero, abilities = _hero({'m_flBulletDamage': 10, 'm_flCycleTime': 0.2625, 'm_iBurstShotCount': 3,
                             'm_flIntraBurstCycleTime': 0.084, 'm_iClipSize': 30})
    v = evaluate(hero, abilities)
    assert round(v['bps'], 2) == 5.83
    # one bullet a "burst": the gap does not count (ERoundsPerSecond takes it only when n > 1)
    hero, abilities = _hero({'m_flBulletDamage': 10, 'm_flCycleTime': 0.5, 'm_iBurstShotCount': 1,
                             'm_flIntraBurstCycleTime': 0.1, 'm_iClipSize': 30})
    assert evaluate(hero, abilities)['bps'] == 2


def test_a_gun_that_spins_up_counts_dps_at_full_spin():
    """The game's rate comes from m_flMaxSpinCycleTime (mechanics base weapon_damage F53): McGinnis 0.084, not the
    first shots' 0.21; -1.0 = the gun has no spin-up. The Fire Interval column keeps the file's own number."""
    gun = {'m_flBulletDamage': 6.32, 'm_flCycleTime': 0.21, 'm_iClipSize': 66}
    v = evaluate(*_hero({**gun, 'm_flMaxSpinCycleTime': 0.084}))
    assert (round(v['bps'], 2), round(v['dps'], 1), v['cycle']) == (11.9, 75.2, 0.21)
    for no_spin in (-1.0, 0.0):
        assert round(evaluate(*_hero({**gun, 'm_flMaxSpinCycleTime': no_spin}))['dps'], 1) == 30.1


def test_item_cost_from_tier_price_table():
    from pipeline.item_table import evaluate as item_eval
    item = {'m_iItemTier': 'EModTier_3', 'm_mapAbilityProperties': {
        'AbilityCooldown': {'m_strValue': '27'}, 'BonusHealth': {'m_strValue': '0',
                                                                 'm_eProvidedPropertyType': 'MODIFIER_VALUE_HEALTH_MAX'}}}
    v = item_eval(item, [0, 800, 1600, 3200, 6400, 9999])
    assert v['tier'] == 3 and v['cost'] == 3200 and v['cooldown'] == 27
    assert 'health_max' not in v          # zero = the item has no such bonus


def _item(sections, props, tier=1):
    """An abilities.vdata item: tooltip sections [(type, [prop, ...])] over m_mapAbilityProperties."""
    return {'m_iItemTier': f'EModTier_{tier}', 'm_mapAbilityProperties': props,
            'm_vecTooltipSectionInfo': [{'m_eAbilitySectionType': f'EArea_{kind}',
                                         'm_vecSectionAttributes': [{'m_vecAbilityProperties': names}]}
                                        for kind, names in sections]}


HP = 'MODIFIER_VALUE_HEALTH_MAX'
SP = 'MODIFIER_VALUE_TECH_POWER'


def test_item_numbers_come_from_its_card():
    """2026-10-04: 14 hardcoded columns hid every item's own number (Headshot Booster +45)."""
    from pipeline.item_table import evaluate
    item = _item([('Innate', ['BonusHealth']), ('Passive', ['HeadShotBonusDamage', 'AbilityCooldown']),
                  ('Active', ['TechPower'])],
                 {'BonusHealth': {'m_strValue': '30', 'm_eProvidedPropertyType': HP},
                  'HeadShotBonusDamage': {'m_strValue': '45'},
                  'AbilityCooldown': {'m_strValue': '9'},
                  # a stat given only while the active runs is the item's effect, not an always-on stat
                  'TechPower': {'m_strValue': '150', 'm_eProvidedPropertyType': SP,
                                'm_eStatsUsageFlags': 'ConditionallyApplied'},
                  'Radius': {'m_strValue': '22m'}})                 # not on the card: not read
    v = evaluate(item, [0, 800])
    assert v == {'tier': 1, 'cost': 800.0, 'health_max': 30.0, 'fx:HeadShotBonusDamage': 45.0, 'cooldown': 9.0,
                 'fx:TechPower': 150.0}
    # before m_eStatsUsageFlags (2025-04) the game marked the same with m_UsageFlags
    old = _item([('Active', ['TechPower'])], {'TechPower': {
        'm_strValue': '150', 'm_eProvidedPropertyType': SP, 'm_UsageFlags': 'APUsageFlag_ModifierConditional'}})
    assert 'fx:TechPower' in evaluate(old, [0, 800])
    # TechPower and SpiritPower provide one stat: one Spirit Power column
    a = _item([('Innate', ['TechPower'])], {'TechPower': {'m_strValue': '14', 'm_eProvidedPropertyType': SP}})
    b = _item([('Innate', ['SpiritPower'])], {'SpiritPower': {'m_strValue': '20', 'm_eProvidedPropertyType': SP}})
    assert evaluate(a, [])['tech_power'] == 14 and evaluate(b, [])['tech_power'] == 20


def test_item_stat_on_a_trigger_is_an_effect():
    """Review 2026-10-04: Spirit Sap's -30 Spirit Power (the active's debuff on the target) was an
    always-on chip because the game left its usage flags empty; Active Reload's Move Speed after a
    perfect reload too (a Passive section with its own cooldown / duration)."""
    from pipeline.item_table import evaluate
    sap = _item([('Innate', ['BonusHealth']), ('Active', ['TechPowerReduction'])],
                {'BonusHealth': {'m_strValue': '50', 'm_eProvidedPropertyType': HP},
                 'TechPowerReduction': {'m_strValue': '-30', 'm_eProvidedPropertyType': SP}})
    assert evaluate(sap, []) == {'tier': 1, 'cost': None, 'health_max': 50.0, 'fx:TechPowerReduction': -30.0}
    move = {'m_strValue': '0.75m', 'm_eProvidedPropertyType': 'MODIFIER_VALUE_MOVEMENT_SPEED_MAX'}
    reload_ = _item([('Passive', ['BonusMoveSpeed', 'AbilityDuration'])],
                    {'BonusMoveSpeed': move, 'AbilityDuration': {'m_strValue': '7'}})
    assert 'fx:BonusMoveSpeed' in evaluate(reload_, [])
    # a plain Passive stat (Superior Cooldown's +20% cooldown reduction) stays a stat
    cdr = {'m_strValue': '20', 'm_eProvidedPropertyType': 'MODIFIER_VALUE_COOLDOWN_REDUCTION_PERCENTAGE'}
    assert 'cooldown_reduction_percentage' in evaluate(_item([('Passive', ['CooldownReduction'])],
                                                             {'CooldownReduction': cdr}), [])


def _history(builds: list[tuple[int, dict]]) -> dict:
    """item_table's history of 'upgrade_x' over [(build, item)] (newest last), as build() assembles it."""
    from pipeline.item_table import _raw_keys, collect, evaluate, item_history
    snaps = [(b, f'2026-01-{b:02d}', {'upgrade_x': it}, [0, 800]) for b, it in builds]
    series, metas, enums = collect(snaps)
    last = builds[-1][1]
    raw, now = _raw_keys(last), evaluate(last, [0, 800])
    cols = {k for k in now if not k.startswith('fx:')}
    return item_history(series['upgrade_x'], metas['upgrade_x'], raw, now, cols, enums.aliases())


OLD_WD, NEW_WD = 'MODIFIER_VALUE_BASEATTACK_DAMAGE_PERCENT', 'MODIFIER_VALUE_WEAPON_DAMAGE_INCREASE'


def test_item_history_follows_the_property_not_the_stat_name():
    """Review 2026-10-04: keyed by the provided stat, Valve's enum rename (6541) and a property newly
    listed on the card made 77 fake "added" entries and dropped what came before (Extended Magazine's
    Weapon Damage 15 -> 12 -> 6 -> 8 read "added 2026-06-03: 8")."""
    def mag(wd: str, ptype: str, card=('WeaponDamage',)):
        return _item([('Innate', list(card))],
                     {'WeaponDamage': {'m_strValue': wd, 'm_eProvidedPropertyType': ptype},
                      'Close': {'m_strValue': '15m'}})
    h = _history([(1, mag('15', OLD_WD)), (2, mag('12', OLD_WD)),       # a change before the rename stays
                  (3, mag('12', NEW_WD)),                                # renamed enum, same value: nothing
                  (4, mag('12', NEW_WD, ('WeaponDamage', 'Close')))])    # newly on the card: no addition
    assert h['history'] == {'weapon_damage_increase': [[2, '2026-01-02', 15.0, 12.0, 'nerf']]}
    assert h['removed'] == []


def test_item_history_joins_a_renamed_property():
    """A property renamed with the stat it gives (BonusSpirit -> TechPower) keeps its predecessor's
    history; a respelled plain number (…TooltipOnly, a typo fixed) too, but not a coincidence."""
    def it(props: dict, card: list):
        return _item([('Innate', card)], props)
    old = {'BonusSpirit': {'m_strValue': '25', 'm_eProvidedPropertyType': SP},
           'RicochetTargetsTooltipOnly': {'m_strValue': '2'}, 'MaxStacks': {'m_strValue': '20'}}
    new = {'TechPower': {'m_strValue': '8', 'm_eProvidedPropertyType': SP},
           'RicochetTargets': {'m_strValue': '2'}, 'AbilityCooldown': {'m_strValue': '20'}}
    h = _history([(1, it(old, list(old))), (2, it(old, list(old))), (3, it(new, list(new)))])
    assert h['history']['tech_power'] == [[3, '2026-01-03', 25.0, 8.0, 'nerf']]
    assert 'fx:RicochetTargets' not in h['history']
    # MaxStacks 20 -> a 20s cooldown is not one property: the cooldown is new, the stacks are gone
    assert h['history']['cooldown'] == [[3, '2026-01-03', None, 20.0, 'changed']]
    assert [(r['key'], r['history']) for r in h['removed']] == \
        [('fx:MaxStacks', [[3, '2026-01-03', 20.0, None, 'changed']])]


def test_item_history_steps_carry_the_item_pages_direction():
    """Review 2026-10-04: the table coloured |new| vs |old| under one polarity, 33 steps opposite to the
    item page: Toxic Bullets' anti-heal -30 -> -35 is a buff, Glass Cannon's drawback -15 -> -13 too."""
    def it(heal: str, loss: str):
        return _item([('Innate', ['MaxHealthLossPercent']), ('Passive', ['HealAmpReceivePenaltyPercent'])],
                     {'HealAmpReceivePenaltyPercent': {'m_strValue': heal, 'm_eStatsUsageFlags': 'ConditionallyApplied',
                                                       'm_eProvidedPropertyType': 'MODIFIER_VALUE_HEAL_AMP_RECEIVE_PERCENT'},
                      'MaxHealthLossPercent': {'m_strValue': loss, 'm_bIsNegativeAttribute': 'true',
                                               'm_eProvidedPropertyType': 'MODIFIER_VALUE_HEALTH_MAX_PERCENT'}})
    h = _history([(1, it('-30', '-15')), (2, it('-35', '-13'))])
    assert h['history']['fx:HealAmpReceivePenaltyPercent'] == [[2, '2026-01-02', -30.0, -35.0, 'buff']]
    assert h['history']['health_max_percent'] == [[2, '2026-01-02', -15.0, -13.0, 'buff']]
    assert h['odir'] == {'fx:HealAmpReceivePenaltyPercent': 'buff', 'health_max_percent': 'buff'}


def test_item_card_speeds_print_metres_per_second():
    """Review 2026-10-04: Sprint Speed chips said "+2m" under an "m/s" column."""
    from pipeline.abilities import is_speed
    from pipeline.item_table import _unit
    assert is_speed({'m_eProvidedPropertyType': 'MODIFIER_VALUE_SPRINT_SPEED_BONUS'})
    assert is_speed({'m_eDisplayType': 'EMaxMoveSpeed'})
    assert not is_speed({'m_eProvidedPropertyType': 'MODIFIER_VALUE_MOVEMENT_SPEED_SLOW_PERCENT'})
    assert not is_speed({'m_eProvidedPropertyType': 'MODIFIER_VALUE_TECH_RANGE_PERCENT'})
    assert _unit('+2m', 'MODIFIER_VALUE_SPRINT_SPEED_BONUS') == 'm/s' and _unit('15m') == 'm'


def test_stat_families_by_the_provided_stat():
    from pipeline.item_table import family
    assert family('MODIFIER_VALUE_WEAPON_DAMAGE_INCREASE') == 'Weapon'
    assert family('MODIFIER_VALUE_BULLET_ARMOR_DAMAGE_RESIST') == 'Vitality'     # a resist, not a bullet stat
    assert family('MODIFIER_VALUE_MOVEMENT_SLOW_RESISTANCE') == 'Vitality'
    assert family('MODIFIER_VALUE_SPRINT_SPEED_BONUS') == 'Movement'
    assert family('MODIFIER_VALUE_TECH_POWER') == 'Spirit'
    # never dropped, and never a second "Utility" group apart from cooldown / duration (it broke folding)
    assert family('MODIFIER_VALUE_SOMETHING_NEW') == 'Other'


def test_item_columns_are_the_stats_several_items_give():
    from pipeline.item_table import STAT_MIN_ITEMS, derive_columns, row_effects
    card = {'BonusHealth': {'label': 'Bonus Health', 'value': '+30', 'css': 'health'},
            'BonusSprintSpeed': {'label': 'Sprint Speed', 'value': '+0.75m', 'css': 'move_speed'},
            'HeadShotBonusDamage': {'label': 'Head Shot Bonus Damage', 'value': '+45', 'css': 'bullet_damage'}}
    items = [{'values': {'health_max': 30.0 + i, 'cooldown': 9.0},
              'raw': {'health_max': ('BonusHealth', HP), 'cooldown': ('AbilityCooldown', '')},
              'card': card} for i in range(STAT_MIN_ITEMS)]
    items[0]['values']['sprint_speed_bonus'] = 0.75                  # one item only: an effect, not a column
    items[0]['raw']['sprint_speed_bonus'] = ('BonusSprintSpeed', 'MODIFIER_VALUE_SPRINT_SPEED_BONUS')
    cols = derive_columns(items)
    keys = [c['key'] for c in cols]
    assert keys == ['tier', 'cost', 'health_max', 'cooldown', 'duration']
    hp = cols[2]
    assert (hp['label'], hp['group'], hp['unit'], hp['css'], hp['pol'], hp['stat']) == \
        ('Bonus Health', 'Vitality', '', 'health', 1, True)
    assert cols[3]['group'] == 'Utility' and cols[3]['pol'] == -1 and cols[3]['unit'] == 's'
    # what has no column is listed with the card's label and value, in the card's order
    raw = {'health_max': ('BonusHealth', HP), 'sprint_speed_bonus': ('BonusSprintSpeed', 'x'),
           'fx:HeadShotBonusDamage': ('HeadShotBonusDamage', '')}
    fx = row_effects(raw, {'sprint_speed_bonus': 0.75, 'fx:HeadShotBonusDamage': 45.0}, card, set(keys))
    assert [(e['label'], e['value'], e['digits']) for e in fx] == [('Sprint Speed', '+0.75m', 2),
                                                                     ('Head Shot Bonus Damage', '+45', 0)]


def test_item_stat_added_later_is_an_addition():
    """A key first seen after the item's own first build starts from None there, so its history says
    "added on <date>" instead of treating the late value as the first one."""
    from pipeline.hero_table import history_changes
    from pipeline.item_table import track
    series, first = {}, {}
    track(series, first, 'upgrade_x', 100, '2025-01-01', {'tier': 1, 'cost': 800.0})
    track(series, first, 'upgrade_x', 200, '2025-02-01', {'tier': 1, 'cost': 800.0, 'health_max': 30.0})
    track(series, first, 'upgrade_x', 300, '2025-03-01', {'tier': 1, 'cost': 800.0})
    assert history_changes(series['upgrade_x']['health_max']) == [[200, '2025-02-01', None, 30.0],
                                                                  [300, '2025-03-01', 30.0, None]]
    assert history_changes(series['upgrade_x']['cost']) == []


def test_unit_columns_follow_field_moves():
    old = {'m_nMaxHealth': 300, 'm_flPlayerDPS': 28, 'm_WeaponInfo': {'m_flRange': 1574.8}}
    new = {'m_nMaxHealth': 300, 'm_VSPlayer': {'m_flBaseDPS': 30}, 'm_mapWeaponInfos': {'primary': {'m_flRange': 1574.8}}}
    a, b = unit_eval(old), unit_eval(new)
    assert a['dps_hero'] == 28 and b['dps_hero'] == 30
    assert round(a['range'], 1) == round(b['range'], 1) == 40.0


def test_hero_table_layout_keeps_every_column_and_hides_details():
    from builders.stat_heads import DETAIL_GROUPS
    from builders.tables_pages import DETAILS, HERO_LAYOUT, laid_out
    cols = [{'key': 'dps', 'label': 'DPS', 'group': 'Damage'}, {'key': 'spread', 'label': 'Spread', 'group': 'Damage'},
            {'key': 'brand_new', 'label': 'Brand new stat', 'group': 'Damage'}]
    out = laid_out(cols, HERO_LAYOUT)
    assert [c['key'] for c in out] == ['dps', 'spread', 'brand_new']          # nothing dropped, details last
    assert out[0]['group'] == 'Weapon' and out[1]['group'] == 'Spread' and out[2]['group'] == DETAILS
    assert {'Spread', DETAILS} <= DETAIL_GROUPS
    # one line in the main view, at most two short ones in Details
    for group, entries in HERO_LAYOUT:
        for _, short in entries:
            assert len(short) <= 13 if group not in DETAIL_GROUPS else all(len(w) <= 10 for w in short.split('|'))
            assert short.count('|') <= (group in DETAIL_GROUPS), short


def test_a_hero_stats_column_nobody_has_today_waits_under_details(monkeypatch):
    """Review 2026-10-05: "Bullet res" read "—" for all 44 heroes; it goes under Details with its history."""
    from builders import tables_pages
    cols = [{'key': 'hp', 'label': 'Health', 'group': 'Vitality', 'pol': 1, 'digits': 0},
            {'key': 'bullet_resist', 'label': 'Bullet Resist', 'group': 'Vitality', 'pol': 1, 'digits': 0}]
    heroes = [{'id': 'hero_atlas', 'name': 'Abrams', 'state': 'release', 'type': 'x_Brawler',
               'values': {'hp': 800, 'bullet_resist': None}, 'history': {}, 'spirit_scaled': []}]
    monkeypatch.setattr(tables_pages, 'heroes_data', lambda: {'columns': cols, 'heroes': heroes, 'build': 1,
                                                              'date': '2026-10-01'})
    html = tables_pages.heroes_table()
    head = html.split('<thead>')[1].split('</thead>')[0]
    assert re.search(r'g-details[^>]*>[^<]*Bullet', head) and not re.search(r'g-details[^>]*>[^<]*Health', head)


def test_unit_table_names_and_copies():
    from builders.tables_pages import merge_copies, non_empty, unit_label
    assert unit_label({'id': 'npc_neutral_bug', 'name': 'npc_neutral_bug'}) == 'Bug'
    assert unit_label({'id': 'trooper_zipline_container', 'name': 'trooper_zipline_container'}) == 'Trooper Zipline Container'
    assert unit_label({'id': 'npc_boss_tier2', 'name': 'Walker'}) == 'Walker'
    rows = [{'id': f'w{i}', 'name': 'Walker', 'values': {'hp': 6000, 'x': None}} for i in range(4)]
    rows.append({'id': 'g', 'name': 'Guardian', 'values': {'hp': 5500, 'x': None}})
    merged = merge_copies(rows)
    assert [(r['name'], r.get('copies')) for r in merged] == [('Walker', 4), ('Guardian', None)]
    cols = [{'key': 'hp'}, {'key': 'x'}]
    assert [c['key'] for c in non_empty(cols, merged)] == ['hp']


def test_hero_stats_boons_and_roles():
    from builders.tables_pages import boon_attrs
    r = {'values': {'hp': 800, 'hp_lvl': 49, 'dps': 51.4, 'bullet_dmg': 3.6, 'bullet_dmg_lvl': 0.1}}
    assert boon_attrs(r, {'key': 'hp'}) == ' data-per="49"'
    # DPS grows with the bullet: 51.4 * 0.1 / 3.6 per boon
    assert boon_attrs(r, {'key': 'dps'}) == ' data-per="1.42778"'
    assert boon_attrs(r, {'key': 'reload'}) == ''


def test_heavy_melee_grows_by_the_light_steps_times_heavy_over_light():
    """The game adds the light melee's boon step × heavy / light to the heavy melee (mechanics base melee_parry F5,
    build 6916): 1.58 × 116 / 50 = 3.67 a boon, 244 at 35 boons; it grew by the light step, 171 at 35."""
    from builders.tables_pages import boon_attrs
    r = {'values': {'light_melee': 50, 'heavy_melee': 116, 'melee_lvl': 1.58}}
    assert boon_attrs(r, {'key': 'light_melee'}) == ' data-per="1.58"'
    assert boon_attrs(r, {'key': 'heavy_melee'}) == ' data-per="3.6656"'
    assert round(116 + 35 * 3.6656) == 244


ITEM_COLS = [{'key': 'tier', 'label': 'Tier', 'group': 'Shop', 'pol': 0, 'digits': 0, 'unit': ''},
             {'key': 'cost', 'label': 'Cost', 'group': 'Shop', 'pol': -1, 'digits': 0, 'unit': '', 'css': 'souls'},
             {'key': 'health_max', 'label': 'Bonus Health', 'group': 'Vitality', 'pol': 1, 'digits': 0, 'unit': '',
              'css': 'health', 'stat': True},
             {'key': 'bullet_armor_damage_resist', 'label': 'Bullet Resist', 'group': 'Vitality', 'pol': 1,
              'digits': 0, 'unit': '%', 'css': 'bullet_armor_up', 'stat': True},
             {'key': 'cooldown', 'label': 'Cooldown', 'group': 'Utility', 'pol': -1, 'digits': 2, 'unit': 's',
              'css': 'cooldown'}]


BOOSTER = {'id': 'upgrade_headshot_booster', 'name': 'Headshot Booster', 'slot': 'Weapon',
           'values': {'tier': 1, 'cost': 800.0, 'health_max': 30.0, 'cooldown': 9.0},
           'shown': {'health_max': '+30', 'cooldown': '9s'},
           'effects': [{'key': 'fx:HeadShotBonusDamage', 'label': 'Head Shot Bonus Damage', 'value': '+45',
                        'css': 'bullet_damage', 'pol': 1, 'digits': 0}],
           'history': {'health_max': [[5554, '2025-05-08', 40.0, 30.0]],
                       'bullet_armor_damage_resist': [[5554, '2025-05-08', 4.0, None]],
                       'fx:HeadShotBonusDamage': [[6000, '2025-12-01', 40.0, 45.0]]}}


def test_item_stats_show_what_an_item_does():
    """Owner complaint 6 (2026-10-04): Item Stats was 67-84% dashes and never showed an item's own numbers.
    The always-on stats are chips in one cell (one sortable column each on demand), every other card
    number is an Effect chip with its label and unit, each with its own history."""
    from builders.tables_pages import effects_cell, item_columns, stats_cell
    cols = item_columns(ITEM_COLS)
    assert [c['key'] for c in cols] == ['tier', 'cost', 'stats', 'health_max', 'bullet_armor_damage_resist',
                                        'effect', 'cooldown', 'builds']
    stat_cols = [c for c in cols if c.get('stat')]
    assert all(c['lazy'] and c['cls'] == 'stc' for c in stat_cols)    # no per-stat cells in the page
    html = stats_cell(BOOSTER, stat_cols, '2025-01-01')
    assert 'class="sc f-v has-hist recent"' in html and 'data-col="health_max" data-sort="30.0"' in html
    assert '<b>+30</b> <i>Bonus Health</i>' in html and 'data-spp' in html
    assert 'data-hist=\'[[5554,"2025-05-08",40.0,30.0]]\'' in html
    # a stat the item lost keeps its history for the column view, as an empty marker
    assert 'class="sc gone has-hist recent" data-col="bullet_armor_damage_resist"' in html
    assert 'data-sort="1"' in html                                       # one stat now
    fx = effects_cell(BOOSTER, '2026-01-01')
    assert '<b>+45</b> <i>Head Shot Bonus Damage</i>' in fx and 'Headshot Booster · Head Shot Bonus Damage' in fx
    assert 'class="fx has-hist"' in fx and 'data-col="effect"' in fx and 'data-pol="0"' in fx
    empty = {**BOOSTER, 'values': {}, 'effects': [], 'history': {}}
    assert '<span class="dash">—</span>' in stats_cell(empty, stat_cols, '') and 'data-sort=""' in effects_cell(empty, '')


def test_item_table_bands_tiers_and_lazy_columns():
    from builders.tables_pages import item_columns, render_table, tier_starts
    rows = [{**BOOSTER, 'id': f'i{n}', 'name': f'I{n}', 'slot': slot, 'values': {**BOOSTER['values'], 'tier': tier}}
            for n, (slot, tier) in enumerate([('Weapon', 1), ('Weapon', 1), ('Weapon', 2), ('Spirit', 2)])]
    assert tier_starts(rows) == {'i0', 'i2', 'i3'}
    cols = item_columns(ITEM_COLS)
    html = render_table(cols, rows, lambda r: f'<td class="name">{r["name"]}</td>', 'Item',
                        section_of=lambda r: (r['slot'], f' data-cat="{r["slot"][0].lower()}"'),
                        cells_by_key={'stats': lambda r, c, cut: '<td class="sumc"></td>',
                                      'effect': lambda r, c, cut: '<td class="fxc"></td>',
                                      'builds': lambda r, c, cut: '<td class="xcol"></td>'},
                        group_cls={'Vitality': 'stc', 'Stats': 'sumc'})
    # one band row per category, spanning the table; the box at the page's left edge like every table's (2026-10-17)
    assert html.count('<tr class="sec"') == 2 and '<tr class="sec" data-cat="s">' in html
    assert 'class="sec-fill"' in html and 'class="table-fade"' in html
    # a lazy column: its header says how to build its cells, the rows have none
    assert re.search(r'data-col="health_max"[^>]*data-cell-cls="grp-start( g-odd)? stc"', html)
    assert 'data-col="health_max" data-sort' not in html
    # units in headers, the game's property icon before the label
    assert 'Cooldown <span class="u">s</span>' in html and 'Bullet Resist <span class="u">%</span>' in html
    assert 'stats/prop/cooldown.svg' in html
    assert '<th colspan="2" class="cat stc" data-group="Vitality">' in html


def test_item_effects_mark_the_active_and_recent_losses():
    """Review 2026-10-04: "+70% Spirit Lifesteal" while Infuser runs sat beside its always-on +13% with
    nothing between them; a number the item lost left no trace on the table."""
    from builders.tables_pages import effects_cell
    row = {**BOOSTER, 'effects': BOOSTER['effects'] + [
        {'key': 'fx:Lifesteal', 'label': 'Spirit Lifesteal', 'value': '+70%', 'css': None, 'pol': 1, 'digits': 0,
         'active': True}],
        'removed': [{'key': 'fx:PerKill', 'label': 'Weapon Damage per Kill', 'css': None, 'pol': 1, 'digits': 0,
                     'history': [[6700, '2026-09-20', 10.0, None, 'changed']]},
                    {'key': 'fx:Old', 'label': 'Old Thing', 'css': None, 'pol': 1, 'digits': 0,
                     'history': [[5000, '2024-08-01', 3.0, None, 'changed']]}],
        'odir': {'fx:HeadShotBonusDamage': 'buff'}}
    html = effects_cell(row, '2026-08-20')
    # the "Active" tag before the first active number, which is framed apart
    assert html.index('<span class="fx-tag">Active</span>') < html.index('class="fx fx-act')
    assert html.index('Head Shot Bonus Damage') < html.index('fx-tag')
    # lost lately: struck through with its history; lost long ago: only on the item's page
    assert 'class="fx fx-gone has-hist recent"' in html and '<b>10</b> <i>Weapon Damage per Kill</i>' in html
    assert 'Old Thing' not in html
    assert 'data-sort="2"' in html                                      # what the item does now
    assert 'data-odir="buff"' in html                                   # the whole history's direction


def test_item_stats_refuse_an_old_items_json():
    """Review 2026-10-04: the old items.json built a broken page (two Stats groups, empty cells) without
    failing; CI deploys committed data, so a stale file must stop the build."""
    import pytest
    from builders.tables_pages import check_items_data
    with pytest.raises(RuntimeError, match='old format'):
        check_items_data({'columns': ITEM_COLS[:2], 'items': [{'id': 'x', 'values': {}}]})
    with pytest.raises(RuntimeError):
        check_items_data({'columns': ITEM_COLS, 'items': [{'id': 'x', 'values': {}}]})
    check_items_data({'columns': ITEM_COLS, 'items': [BOOSTER]})


def test_item_unknown_stat_family_is_one_group_before_effects():
    """A new provided stat no family word matches is "Other", next to the stat families: as "Utility" it
    sat before Effect while Cooldown sat after it — two "Utility" groups the folding merged by name."""
    from builders.tables_pages import item_columns, render_table
    new = {'key': 'something_new', 'label': 'New', 'group': 'Other', 'pol': 1, 'digits': 0, 'unit': '', 'stat': True}
    cols = item_columns(ITEM_COLS[:4] + [new] + ITEM_COLS[4:])
    groups = [c['group'] for c in cols]
    assert groups == ['Shop', 'Shop', 'Stats', 'Vitality', 'Vitality', 'Other', 'Effect', 'Utility', 'Builds']
    html = render_table(cols, [BOOSTER], lambda r: '<td class="name"></td>', 'Item',
                        cells_by_key={'stats': lambda r, c, cut: '<td></td>', 'effect': lambda r, c, cut: '<td></td>',
                                      'builds': lambda r, c, cut: '<td></td>'}, table_attrs=' data-heat-by="tier"')
    assert html.count('data-group="Utility">') == 1 and '<table class="stats" data-heat-by="tier">' in html


def test_table_bar_scrolls_away_and_its_legend_wraps():
    """The sticky bar covered the column headers (a third of a phone); the 489px legend chip scrolled
    the page sideways at 390px; the heatmap is on by default on Item Stats."""
    from builders.tables_pages import _toolbar
    bar = _toolbar('Item…', heat_on=True)
    assert 'class="toolbar tbl-bar"' in bar and 'data-heatmap checked' in bar
    # what the corner notch means and no more (owner 2026-12-23)
    assert '<span class="chip legend-hist">changed within 45 days</span>' in bar and 'hover' not in bar
    assert 'data-heatmap checked' not in _toolbar('Hero…')
    css = site_css()
    # static on a phone or a short window; a desktop keeps it under the site bar (tests/test_vis_layout.py)
    assert ('@media (max-width: 760px), (max-height: 560px) { .toolbar.tbl-bar, .toolbar.dyn-bar { position: static; } }'
            in css)
    assert '.chip.legend-hist { white-space: normal; max-width: 100%; }' in css
    # a unit without art: the glyph gets the icon's fixed box (Shrine's grew to a 300x210 picture)
    assert 'table.stats td.name img, table.stats td.name .glyph { flex: none; width: 22px; height: 22px;' in css


# ---- Hero Stats, owner 2026-12-23: every header says its field, growth with Spirit, no eye on an arrival -----------


def _heroes():
    from builders.tables_pages import heroes_data
    t = heroes_data()
    return t, {h['name']: h for h in t['heroes']}


def test_every_hero_stats_header_names_its_field():
    """"In every column header say what this field is called in the files, and the full name if you shorten it"."""
    from builders.stat_heads import DETAILS, HEADS
    from builders.tables_pages import hero_columns, heroes_table
    t, _ = _heroes()
    cols = hero_columns(t)
    assert [c['key'] for c in cols if not c['field']] == []
    raw = re.compile(r'm_[A-Za-z]+|E[A-Z][A-Za-z]+|MODIFIER_VALUE_[A-Z_]+')
    assert [c['key'] for c in cols if not raw.search(c['field'])] == []
    head = heroes_table().split('<thead>')[1].split('</thead>')[0]
    assert head.count(' data-field="') == len(cols) and head.count('<th data-col=') == len(cols)
    assert 'data-tooltip="Full-Spin Fire Interval (s)" data-field="m_flMaxSpinCycleTime"' in head
    assert '>Full spin<br>interval</th>' in head
    assert 'small purple' not in head and 'Gun that spins up: m_flCycleTime = m_flMaxSpinCycleTime' in head      # owner 2026-12-24
    # each group stands once, or its header folds the wrong columns
    groups = [c['group'] for c in cols]
    assert len({g for g in groups}) == sum(1 for a, b in zip([None, *groups], groups) if a != b)
    # a line of the table that no column answers to is a typo or a field the files dropped for good
    assert set(HEADS) <= {c['key'] for c in cols} and DETAILS not in groups


def test_a_files_column_that_says_nothing_is_left_out_until_a_build_moves_it():
    from builders.stat_heads import is_constant
    same = [{'values': {'g.m_x': 0.5}, 'history': {}}, {'values': {'g.m_x': 0.5}, 'history': {}}]
    assert is_constant('g.m_x', same) and not is_constant('hp', same)
    assert not is_constant('g.m_x', [same[0], {'values': {'g.m_x': 0.5}, 'history': {'g.m_x': [[1, 'd', 0.4, 0.5]]}}])
    # an absent flag is not the "yes" of the others; an absent number is the 0 the others write
    assert not is_constant('g.m_x', [{'values': {'g.m_x': 1.0}}, {'values': {}}])
    assert is_constant('g.m_x', [{'values': {'g.m_x': 0.0}}, {'values': {}}])


def test_the_starting_stats_few_heroes_have_are_columns():
    """Four stats some heroes start with had no column at all (heroes.vdata, build 6947)."""
    t, rows = _heroes()
    main = {c['key'] for c in t['columns']}
    for name, key, want in (('Rem', 'melee_resist', -5), ('Mina', 'debuff_resist', -8), ('Graves', 'bullet_lifesteal', 8),
                            ('Rat King', 'spirit_ls_eff', 75), ('Rat King', 'bullet_ls_eff', 75), ('Haze', 'spirit_ls_eff', 100)):
        assert key in main and rows[name]['values'][key] == want, (name, key)
    assert rows['Haze']['values']['melee_resist'] is None
    # the scales were not in the files before build 5554: every hero had them whole, that is no "added" step
    assert 'spirit_ls_eff' not in rows['Haze']['history'] and [s[2:4] for s in rows['Rat King']['history']['spirit_ls_eff']]


def test_what_spirit_adds_stands_in_the_stats_own_cell():
    """Owner 2026-12-23: Venator's resists grow with Spirit (the game's panel: 0% and a purple × 0.122), the table had a
    dash in both cells. Every m_mapScalingStats entry of every hero is somewhere in the table."""
    from builders.common import slug
    from builders.tables_pages import heroes_table
    t, rows = _heroes()
    html = heroes_table()

    def cell(code: str, key: str) -> str:
        tr = next(r for r in html.split('<tr') if slug('heroes.vdata', f'hero_{code}') + '"' in r)
        return re.search(rf'<td class="([^"]*)" data-col="{key}" data-sort="([^"]*)"[^>]*(?:\'[^\']*\'[^>]*)*>(.*?)</td>', tr).groups()
    for key in ('bullet_resist', 'spirit_resist'):
        cls, sort, text = cell('priest', key)
        assert text == '0<span class="grow">.122</span>' and sort == '0.0' and 'g-details' not in cls
    assert cell('frank', 'hp_regen')[2] == '1.5<span class="grow">.08</span>'
    assert cell('warden', 'bps')[2].endswith('>.008</span>') and cell('warden', 'fire_rate')[2] == '0<span class="grow">.21</span>'
    # Fire Rate stood in Details as "Bonus": the owner could not find it (2026-12-23)
    assert 'g-details' not in cell('warden', 'fire_rate')[0] and '>Fire rate' in html
    # a hero whose files give no such stat keeps the dash
    assert cell('haze', 'spirit_resist')[2] == '<span class="dash">—</span>'
    from pipeline.hero_table import COLUMNS
    col_of = {c.scaling_stat: c.key for c in COLUMNS if c.scaling_stat}
    n = 0
    for h in t['heroes']:
        for stat, scale in h['scaling'].items():
            assert f'>{scale:.3g}</span>'.replace('>0.', '>.') in cell(h['id'].removeprefix('hero_'), col_of[stat])[2], (h['name'], stat)
            n += 1
    assert n >= 13 and rows['Venator']['values']['spirit_resist'] == 0


def test_the_growth_has_its_own_history():
    from pipeline.hero_table import spirit_growth
    _, rows = _heroes()
    steps = rows['Grey Talon']['grow']['move']['history']
    assert [s[2:4] for s in steps][-1] == [0.014, 0.0084] and steps[-1][4] == 'nerf'
    assert [None, 0.04] in [s[2:4] for s in steps] and [0.04, None] in [s[2:4] for s in steps]      # gone and back in 2024
    # a stat the hero no longer raises keeps its steps; the reload's scale reads as a percent, not as seconds
    assert rows['Warden']['grow']['reload'] == {'now': None, 'history': [[4375, '2024-07-11', '-0.65%', None, 'changed']]}
    # only what Spirit Power raises: Vindicta's reload grew with weapon power in 2024, Paradox had a bare number
    hero = {'m_mapScalingStats': {'EReloadSpeed': {'eScalingStat': 'EWeaponPower', 'flScale': -0.0065}, 'EMaxMoveSpeed': 6.5,
                                  'EClipSize': {'eScalingStat': 'ETechPower', 'flScale': 0.5}}}
    assert spirit_growth(hero) == {'s.EClipSize': 0.5}


def test_no_eye_on_a_heros_arrival_and_one_on_what_came_later():
    """Owner 2026-12-23: "if a hero was only just added, its stats were obviously just added too: do not mark them"."""
    _, rows = _heroes()

    def eyes(name: str, key: str) -> dict:
        return {s[0]: len(s) > 5 for s in rows[name]['history'][key]}
    # a stand-in's 780 health becoming Rat King's own 800 at its release; Billy's vote-time numbers and release
    assert rows['Rat King']['released'][0] == 6736 and eyes('Rat King', 'hp')[6736] is False
    assert rows['Billy']['released'][0] == 5789 and not any(v for b, v in eyes('Billy', 'bullet_dmg').items() if b <= 5789)
    assert not any(len(s) > 5 for h in rows.values() for k in h['history'] for s in h['history'][k] if s[0] <= h['released'][0])
    # Drifter's bullet a day after his release, in the same patch: a real change the notes left out
    assert rows['Drifter']['released'][0] == 5852 and eyes('Drifter', 'bullet_dmg')[5869] is True
    # The Doorman's hidden headshot nerf was the hero's scale, not the gun's number
    assert eyes('The Doorman', 'headshot')[6627] is True and eyes('The Doorman', 'headshot')[5958] is False


def test_when_a_hero_is_out():
    from pipeline.hero_table import is_out
    assert is_out({'m_eHeroDevelopmentState': 'EHeroDevState_Release', 'm_bInDevelopment': True})       # Baba, Violet
    assert not is_out({'m_eHeroDevelopmentState': 'EHeroDevState_PreRelease'})
    assert is_out({'m_bDisabled': False}) and not is_out({'m_bDisabled': 'true'})
    assert not is_out({'m_bDisabled': False, 'm_bPrereleaseOnly': True})
    assert not is_out({'m_bInDevelopment': True}) and is_out({'m_bInDevelopment': True, 'm_bAvailableInHeroLabs': True})


def test_a_number_the_files_dropped_is_gone_from_the_table():
    """92 cells kept the last value of a field the newest files no longer hold (Haze's 800 first segment)."""
    from pipeline.hero_table import MISSING, with_gone
    seen = {'g.m_x', 'h.EY', 's.EZ'}
    assert with_gone({'h.EY': 1.0}, seen, False) == {'h.EY': 1.0, 'g.m_x': None, 's.EZ': None}
    assert with_gone({'h.EY': 1.0}, seen, True)['g.m_x'] == MISSING           # the gun itself is cut or borrowed
    _, rows = _heroes()
    assert rows['Haze']['values']['g.m_flBulletFirstSegmentMinLength'] is None
    assert rows['Graves']['values']['h.EBuildUpRate'] is None


def test_flags_and_shares_read_as_on_the_change_rows():
    from builders.tables_pages import _shown, as_read
    cols = [{'key': 'g.m_bCanZoom', 'kind': 'flag', 'digits': 3}, {'key': 'g.p', 'kind': 'share', 'digits': 3}]
    row = as_read({'values': {'g.m_bCanZoom': 0.0, 'g.p': 0.75}, 'history': {
        'g.m_bCanZoom': [[1, 'd', 1.0, 0.0, 'changed']], 'g.p': [[1, 'd', 0.55, 0.75, 'buff', 1]]}}, cols)
    assert _shown(row['values']['g.m_bCanZoom'], cols[0]) == 'no' and row['values']['g.p'] == 75
    assert row['history'] == {'g.m_bCanZoom': [[1, 'd', 'yes', 'no', 'changed']], 'g.p': [[1, 'd', 55.0, 75.0, 'buff', 1]]}
    assert _shown(None, cols[0]) == '<span class="dash">—</span>'


def test_two_growths_do_not_answer_for_each_other(monkeypatch):
    """Both paths end in flScale: Grey Talon's hidden bullet nerf (5554) put the eye on his move speed's growth too."""
    from builders import stat_eyes
    from tests.helpers import ch
    rows = (ch(path='m_mapScalingStats.EBulletDamage.flScale', old_s='0.12', new_s='0.07'),
            ch(path='m_mapScalingStats.EMaxMoveSpeed.flScale', old_s='0.02', new_s='0.01', status='documented'))
    monkeypatch.setattr(stat_eyes, '_rows_by_build', lambda: {('heroes.vdata:h', 9): rows})
    assert stat_eyes.step_hidden(['heroes.vdata:h'], 9, 'm_mapScalingStats.EBulletDamage.flScale', 0.12, 0.07)
    assert not stat_eyes.step_hidden(['heroes.vdata:h'], 9, 'm_mapScalingStats.EMaxMoveSpeed.flScale', 0.02, 0.01)
    # a column moved by two fields: either one's row speaks
    both = ('m_WeaponInfo.m_flCritBonusStart', 'm_mapScalingStats.EBulletDamage.flScale')
    assert stat_eyes.step_hidden(['heroes.vdata:h'], 9, both, 1.6, 1.5)


def test_a_number_is_not_rounded_twice():
    """Warden's 0.190476 stamina a second was kept as 0.1905 and then shown as 0.191."""
    from builders.tables_pages import _fmt
    from pipeline.hero_table import _round
    assert _fmt(_round(0.190476, 3), 3) == '0.19'
    assert _fmt(_heroes()[1]['Warden']['values']['stamina_regen'], 3) == '0.19'


def test_the_tail_of_a_float_is_no_change():
    """Kept to one more digit, 16 numbers "changed" from 4.749 to 4.74901, two of them with the hidden eye."""
    from types import SimpleNamespace
    from pipeline.hero_table import _add_point, history_changes
    series = {}
    for n, v in enumerate((4.749, 4.74901, 4.8, None, 4.8)):
        _add_point(series, {'x': v}, SimpleNamespace(build=n, date='2026-01-01'))
    assert history_changes(series['x']) == [[2, '2026-01-01', 4.749, 4.8], [3, '2026-01-01', 4.8, None], [4, '2026-01-01', None, 4.8]]
    # the smallest real steps, a growth's, stay: 0.0088 -> 0.0084
    assert history_changes([[1, 'd', 0.0088], [2, 'd', 0.0084]]) == [[2, 'd', 0.0088, 0.0084]]


# ---- nothing the files hold is left out in silence (owner 2026-12-23: "why was it not there, what else is missing?") ----

# a number two heroes differ in that no column shows, and why
NOT_A_COLUMN = {
    'ECritDamageBonusScale': 'inside Headshot', 'EAirDashDuration': 'Air dash', 'EGroundDashDuration': 'Dash',
    'm_flBulletSpeed': 'Speed', 'm_BulletSpeedCurve': 'Speed', 'm_reloadDuration': 'Reload', 'm_bReloadSingleBullets': 'Reload',
    'm_flReloadSingleBulletsInitialDelay': 'Reload', 'm_flIntraBurstCycleTime': 'Burst gap',
    'm_iAmmoConsumedPerShot': 'one everywhere; an alternate fire has its column',
    'm_flBulletGravityScaleOverDistance': 'a curve: Gravity curve says yes', 'm_flBulletSpeedScaleOverDistance': 'a curve: Speed curve says yes',
    'm_ShootSpreadPenaltyPerShotNormalization': 'a rule, not a number', 'm_NpcAimingSpread': 'bots', 'm_nRecoilSeed': 'a random seed',
    # the melee, jump and gun abilities
    'm_flCooldownOnMiss': 'the same as on a hit', 'm_flAttackStateTime': 'a stage inside the hit', 'm_flReloadPauseDuration': 'Billy, 0',
    'AbilityUnitTargetLimit': 'Graves aims by cone', 'BreakableConeAngle': 'Graves aims by cone', 'BreakableConeRange': 'Graves aims by cone',
    'FakeCritDamageVsNPC': 'Graves aims by cone', 'HitsToHeadshot': 'Graves aims by cone', 'MaxRange': 'Graves aims by cone',
    'RicochetRange': 'Graves aims by cone', 'TargetingConeAngle': 'Graves aims by cone', 'TargetingConeOuterAngle': 'Graves aims by cone',
    'TargetingConeAngleDuringSplitshot': 'Graves aims by cone', 'TetherMinimumDuration': 'Graves aims by cone',
    'BulletsPerDegree': 'one template in three guns', 'ChargeTime': 'one template in three guns', 'MaxRotation': 'one template in three guns',
    'MinRotation': 'one template in three guns', 'ChargeLevel2ExplosionRadius': "Deadman Danny's charge", 'HeatGain': "Deadman Danny's charge",
    'ProcBuildUpPercent': "Deadman Danny's charge", 'NoWindUpTime': 'Bebop, 0.05', 'WindUpSpread': 'Victor, -1',
    'm_vecScatterOffsets': 'pellet positions', 'm_vecOriginOffsets': 'pellet positions', 'm_mapImpactEffects': 'effects',
}


def test_every_number_two_heroes_differ_in_has_a_column():
    import pytest
    from builders.stat_heads import HEADS
    from builders.tables_pages import hero_columns
    from pipeline import cache, tracker
    from pipeline.hero_panels import COLUMN, _NOT_A_STAT
    from pipeline.hero_table import COLUMN_FIELDS, COLUMNS, JUMP_SLOT, MELEE_SLOT, PRIMARY_SLOT, WATCH, weapon_info
    if not tracker.TRACKER.exists():
        pytest.skip('no tracker clone')
    t, _ = _heroes()
    commit = tracker.head_build().commit
    heroes, abilities = (cache.vdata_blob(tracker.blob_id(commit, f)) for f in WATCH)
    shown = {c['key'] for c in hero_columns(t)}
    have = {k.split('.')[1] for k in shown if k[1:2] == '.'} | {s for s, k in COLUMN.items() if k in shown} | COLUMN_FIELDS
    missing = []
    for part in ('m_mapStartingStats', 'm_mapStandardLevelUpUpgrades', 'gun'):
        rows = [weapon_info(heroes[h['id']], abilities) if part == 'gun' else heroes[h['id']].get(part) or {} for h in t['heroes']]
        for field in sorted({k for r in rows for k in r}):
            said = {json.dumps(r[field], sort_keys=True).replace('.0', '') for r in rows if field in r and not isinstance(r[field], str)}
            if len(said) > 1 and field not in have and field not in NOT_A_COLUMN and not _NOT_A_STAT.search(field):
                missing.append((part, field, sorted(said)[:4]))
    props = {c.path.split('.')[1] for c in COLUMNS if (c.path or '').startswith('m_mapAbilityProperties.')}
    for slot in (PRIMARY_SLOT, MELEE_SLOT, JUMP_SLOT):
        said = {}
        for h in t['heroes']:
            ab = abilities[heroes[h['id']]['m_mapBoundAbilities'][slot]]
            for k, v in (ab.get('m_mapAbilityProperties') or {}).items():
                said.setdefault(k, []).append(str(v.get('m_strValue')))
            for attack in (ab.get('m_mapAttacks') or {}).items():
                for k, v in attack[1].items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        said.setdefault((attack[0], k), []).append(str(float(v)))
        for k, vals in said.items():
            name = k if isinstance(k, str) else k[1]
            if (len(set(vals)) > 1 or len(vals) < len(t['heroes'])) and name not in props | COLUMN_FIELDS and name not in NOT_A_COLUMN:
                missing.append((slot, k, sorted(set(vals))[:4]))
    assert not missing, missing
    assert {'alt_dmg_lvl', 'tunnels', 'a.dps', 'g.m_AimingShootSpreadPenalty', 'g.m_VerticallRecoil.most'} <= shown <= shown | set(HEADS)


def test_the_melee_and_gravity_numbers_of_the_files():
    """Owner 2026-12-23 (from the mechanics project): Billy's faster light melee, Rat King's wider hit, the lighter heroes."""
    _, rows = _heroes()
    got = {k: {n: r['values'].get(k) for n, r in rows.items()} for k in ('light_every', 'melee_angle', 'hero_gravity')}
    assert got['light_every'].pop('Billy') == 0.65 and set(got['light_every'].values()) == {0.75}
    assert got['melee_angle'].pop('Rat King') == 40 and set(got['melee_angle'].values()) == {30}
    assert {n: v for n, v in got['hero_gravity'].items() if v} == {'Celeste': -25, 'Solomon': -25, 'Ivy': -10}
    # the attacks' block came with build 4330: that is no "added 0.75" on every hero
    assert not [n for n, r in rows.items() if any(s[2] is None for s in r['history'].get('light_every') or ())]
    from pipeline.hero_table import MISSING, light_every
    assert light_every({'m_mapBoundAbilities': {'ESlot_Weapon_Melee': 'm'}}, {}, {'m': {}}) == MISSING


def test_a_role_is_one_the_games_hero_grid_names():
    """Owner 2026-12-24: "only the categories the game has". Healer is a value in heroes.vdata with no name in the grid."""
    from pipeline.hero_table import grid_role
    tok = {'Citadel_HeroGrid_Mystic': 'Mystic', 'Citadel_HeroGrid_Brawler': 'Brawler'}
    t = 'ECitadelHeroType_'
    assert grid_role([t + 'Brawler', t + 'Healer'], tok) == 'Brawler'
    assert grid_role([t + 'Brawler', t + 'Mystic'], tok) == 'Mystic'
    assert grid_role([t + 'Brawler', t + 'Healer'], {**tok, 'Citadel_HeroGrid_Healer': 'Healer'}) == 'Healer'
    assert grid_role([t + 'Healer'], tok) == grid_role([''], tok) == grid_role([], tok) == ''
    heroes = json.loads((Path(__file__).resolve().parent.parent / 'data/tables/heroes.json').read_text('utf-8'))['heroes']
    assert {h['type'] for h in heroes} == {'Mystic', 'Brawler', 'Assassin', 'Marksman'}
