"""The hero page's game panels (pipeline/hero_panels.py, builders/hero_panels.py; owner 2026-10-22): the stats each
panel lists come from the hero's m_ShopStatDisplay, values read the game's way (checked against the game's own Warden
panels), and every per-boon number is of its own build's boon count."""
from __future__ import annotations

import json
from pathlib import Path

from pipeline import hero_panels as hp

ROOT = Path(__file__).resolve().parent.parent

WARDEN = {
    'm_mapStartingStats': {'EMaxMoveSpeed': 6.3, 'EReloadSpeed': 1, 'ECritDamageReceivedScale': 1.0,
                           'ECritDamageBonusScale': 1.0, 'ETechDuration': 1, 'ETechRange': 1,
                           'EHeroSpiritLifestealEffectiveness': 1.0, 'EStaminaRegenPerSecond': 0.222222,
                           'EOOCHealthRegen': 0},
    'm_mapScalingStats': {'ERoundsPerSecond': {'eScalingStat': 'ETechPower', 'flScale': 0.008},
                          'EFireRate': {'eScalingStat': 'ETechPower', 'flScale': 0.21}},
    'm_ShopStatDisplay': {
        'm_eWeaponStatsDisplay': {
            'm_vecDisplayStats': ['EBulletDamage', 'ERoundsPerSecond', 'EFireRate', 'EReloadSpeed', 'ECritDamageBonusScale'],
            'm_vecOtherDisplayStats': ['ELightMeleeDamage'],
            'm_eWeaponAttributes': 'EWeaponAttribute_MediumRange | EWeaponAttribute_Projectile',
            'm_strWeaponImage': 'panorama:"file://{images}/heroes/guns/warden_gun.psd"'},
        'm_eVitalityStatsDisplay': {
            'm_vecDisplayStats': ['EMaxHealth', 'EHeroSpiritLifestealEffectiveness', 'ECritDamageReceivedScale'],
            'm_vecOtherDisplayStats': ['EMaxMoveSpeed', 'EStaminaCooldown']},
        'm_eSpiritStatsDisplay': {'m_vecDisplayStats': ['ETechCooldown', 'ETechDuration', 'ETechRange']},
    },
}


def test_panels_are_the_heros_own_lists_in_order():
    p = hp.panels(WARDEN)
    assert p['weapon'] == {'stats': ['EBulletDamage', 'ERoundsPerSecond', 'EFireRate', 'EReloadSpeed',
                                     'ECritDamageBonusScale'], 'other': ['ELightMeleeDamage']}
    assert p['vitality']['other'] == ['EMaxMoveSpeed', 'EStaminaCooldown']
    assert p['spirit'] == {'stats': ['ETechCooldown', 'ETechDuration', 'ETechRange'], 'other': []}


def test_gun_tags_and_no_picture():
    """Owner 2026-10-22: the game's gun picture is not shown — only the gun's tags are kept."""
    assert hp.gun(WARDEN) == {'attrs': ['EWeaponAttribute_MediumRange', 'EWeaponAttribute_Projectile']}
    assert hp.gun({}) == {'attrs': []}


def test_values_read_the_games_way():
    """Warden's panels in the game: Fire Rate 0%, Reload Reduction 0%, Crit Bonus Scale 0%, Lifesteal Effectiveness
    100%, Crit Reduction 0%, Stamina Cooldown 4.5s, Ability Duration / Range 0% — from 1.0 scales and 0.222/s."""
    v = hp.own_values(WARDEN)
    assert v['EFireRate'] == 0 and v['EReloadSpeed'] == 0 and v['ECritDamageBonusScale'] == 0
    assert v['ECritDamageReceivedScale'] == 0
    assert round(v['EStaminaCooldown'], 2) == 4.5
    assert v['ETechDuration'] == 0 and v['ETechRange'] == 0 and v['ETechCooldown'] == 0
    # a stat a Hero Stats column holds is not repeated here: the tile reads the column (and its history)
    assert 'EBulletDamage' not in v and 'EMaxMoveSpeed' not in v and 'ERoundsPerSecond' not in v
    assert 'EHeroSpiritLifestealEffectiveness' not in v                          # a column since 2026-12-23


def test_a_stat_the_hero_does_not_start_with_is_the_panels_zero():
    """The resists, debuff resist and bullet lifesteal are columns now (Mina -8, Graves 8): a hero without one still has
    its tile, 0%, as in the game."""
    from builders import hero_panels as bp
    row = {'values': {'debuff_resist': None, 'bullet_lifesteal': 8.0}}
    assert bp.value_of(row, 'EDebuffResist') == 0 and bp.value_of(row, 'EMeleeResist') == 0
    assert bp.value_of(row, 'EBulletLifesteal') == 8 and bp.value_of(row, 'EMaxHealth') is None


def test_a_scale_stat_the_hero_lacks_reads_neutral():
    assert hp.start_value('ECritDamageBonusScale', {}) == 0          # missing 1.0 scale: no bonus
    assert hp.start_value('EHeroSpiritLifestealEffectiveness', {}) == 100
    assert round(hp.start_value('EReloadSpeed', {'EReloadSpeed': 0.8}), 6) == 20   # a 0.8 scale: 20% reduction
    assert hp.start_value('EDebuffResist', {}) == 0


def test_every_stat_name_comes_from_the_games_words():
    t = json.loads((ROOT / 'data' / 'tables' / 'heroes.json').read_text(encoding='utf-8'))
    labels = t['panel_labels']
    # every stat a panel lists (an Advanced starting stat may have no StatDesc word: it is read from its name)
    listed = {s for h in t['heroes'] for p in h['panels'].values() for s in p['stats'] + p['other']}
    assert listed and all(labels['stats'].get(s) for s in listed), [s for s in listed if not labels['stats'].get(s)]
    assert all(labels['attrs'].values()) and all(labels['text'].values())
    assert labels['stats']['EFireRate'] == 'Fire Rate' and labels['stats']['ERoundsPerSecond'] == 'Bullets per sec'
    assert labels['stats']['EClipSize'] == 'Ammo' and labels['stats']['EStaminaCooldown'] == 'Stamina Cooldown'


def test_boons_are_counted_per_build_in_the_history():
    """Owner 2026-10-22: a per-boon sum in the history uses that moment's boons. Haze had 11 boons until build 5201
    and 35 since 2025-11-21; its Max Bullet DMG step of 2025-05-27 (5648) is a boon count change alone."""
    t = json.loads((ROOT / 'data' / 'tables' / 'heroes.json').read_text(encoding='utf-8'))
    haze = next(h for h in t['heroes'] if h['id'] == 'hero_haze')
    steps = {s[0]: (s[2], s[3]) for s in haze['history']['boons']}
    assert steps[5201] == (11, 14) and steps[5648] == (19, 20) and steps[5983] == (33, 35)
    assert haze['values']['boons'] == 35
    lvl = {s[0] for s in haze['history']['bullet_dmg_lvl']}
    assert 5648 not in lvl and 5648 in {s[0] for s in haze['history']['bullet_dmg_max']}


def _warden_row() -> dict:
    t = json.loads((ROOT / 'data' / 'tables' / 'heroes.json').read_text(encoding='utf-8'))
    return next(h for h in t['heroes'] if h['id'] == 'hero_warden'), t['columns']


def test_a_tile_is_dim_at_zero_and_framed_when_spirit_raises_it():
    from builders import hero_panels as bp
    row, cols = _warden_row()
    by_key = {c['key']: c for c in cols}
    fire = bp.tile(row, 'EFireRate', by_key, 'Warden', '../')
    assert 'zero' in fire and 'spirit' in fire and '× 0.21' in fire and '>Fire Rate<' in fire
    bps = bp.tile(row, 'ERoundsPerSecond', by_key, 'Warden', '../')
    assert 'zero' not in bps and '× 0.008' in bps and 'data-hist' in bps         # the column's history stays
    life = bp.tile(row, 'EHeroSpiritLifestealEffectiveness', by_key, 'Warden', '../')
    assert '100<span class="u">%</span>' in life and 'zero' not in life


def test_spirit_power_impact_lists_the_gun_then_the_abilities():
    from builders import hero_panels as bp
    row, _ = _warden_row()
    cards = [{'slot': 'Signature_2', 'important': [{'label': 'Barrier', 'value': '125', 'scale': 0.8, 'scale_by': None,
                                                     'css': 'combat_barrier'}]},
             {'slot': 'Signature_1', 'important': [{'label': 'Damage', 'value': '60', 'scale': 0.63, 'scale_by': None,
                                                     'css': 'tech_damage'},
                                                    {'label': 'Heal', 'value': '75%', 'scale': 1, 'scale_by': 'Healing',
                                                     'css': 'healing'}]},
             {'slot': 'Weapon_Primary', 'important': [{'label': 'X', 'value': '1', 'scale': 1, 'scale_by': None}]}]
    rows = bp.impact_rows(row, cards, '../')
    names = [r.split('class="l">')[1].split('<')[0] for r in rows]
    assert names == ['Bullets per sec', 'Fire Rate', 'Damage', 'Barrier']


def test_advanced_keeps_the_files_numbers_no_column_or_panel_shows():
    """Owner 2026-10-22: an Advanced switch with more of the files' stats than the Hero Stats table — every numeric
    starting stat and gun field no column or panel shows; sounds, particles and seeds are not stats; engine distances
    are metres."""
    gun_info = {'m_flBulletDamage': 17.34, 'm_reloadDuration': 2.9, 'm_flShootMoveSpeedPercent': 0.75,
                'm_flCritBonusEndRange': 1500.0, 'm_bCanZoom': True, 'm_strShootSound': 'Warden.Wpn.Fire',
                'm_szMuzzleFlashEffectName': 'x.vpcf', 'm_nRecoilSeed': 1234, 'm_flZoomFOV': 35.0}
    hero = {**WARDEN, 'm_mapStartingStats': {**WARDEN['m_mapStartingStats'], 'EMoveAcceleration': 4,
                                            'EAirDashDistanceInMeters': 8.0}}
    adv = hp.advanced(hero, gun_info, {'m_flBulletDamage', 'EMaxMoveSpeed', 'EStaminaRegenPerSecond'})
    assert adv['g.m_flShootMoveSpeedPercent'] == 0.75 and adv['g.m_bCanZoom'] == 1 and adv['g.m_flZoomFOV'] == 35
    assert round(adv['g.m_flCritBonusEndRange'], 2) == 38.1                       # 1500 units = 38.1 m
    assert adv['h.EMoveAcceleration'] == 4 and adv['h.EAirDashDistanceInMeters'] == 8
    for gone in ('g.m_flBulletDamage', 'g.m_reloadDuration', 'g.m_strShootSound', 'g.m_szMuzzleFlashEffectName',
                 'g.m_nRecoilSeed', 'h.EMaxMoveSpeed', 'h.EReloadSpeed', 'h.ECritDamageBonusScale',
                 'h.EHeroSpiritLifestealEffectiveness', 'h.EStaminaRegenPerSecond'):
        assert gone not in adv, gone


def test_advanced_names_read_as_words_and_have_history():
    from builders import hero_panels as bp
    assert bp.adv_label('g.m_flShootMoveSpeedPercent') == 'Shoot Move Speed Percent'
    assert bp.adv_label('g.m_flCritBonusAgainstNPCs') == 'Crit Bonus Against NPCs'
    assert bp.adv_label('g.m_flZoomFOV') == 'Zoom FOV' and bp.adv_label('g.m_bCanZoom') == 'Can Zoom'
    assert bp.adv_label('h.EAirDashDistanceInMeters') == 'Air Dash Distance'
    # owner 2026-10-22: every characteristic is in the Hero Stats tab, the files' ones hidden with Details; the hero
    # page's "Advanced" is a link there (Details open, the hero's row in view)
    t = json.loads((ROOT / 'data' / 'tables' / 'heroes.json').read_text(encoding='utf-8'))
    cols = {c['key']: c for c in bp.adv_columns(t['heroes'])}
    assert cols['g.m_flBulletWhizDistance']['label'] == 'Bullet Whiz Distance (m)'
    # one number for every hero, ever: no column (4 for all 44; owner 2026-12-23), but the dashes' distance stays
    assert 'h.EMoveAcceleration' not in cols and 'h.EAirDashDistanceInMeters' in cols
    from builders.tables_pages import heroes_table
    html = heroes_table()
    assert 'data-col="g.m_flShootMoveSpeedPercent"' in html and 'm_fl' not in html.split('data-col=')[0]
    row, _ = _warden_row()
    assert 'tables/heroes.html#details&amp;hero=warden' in bp.adv_link(row, '../')


def test_boon_card_says_its_own_builds_count():
    from builders import hero_panels as bp
    row, cols = _warden_row()
    html = bp.boon_card(row, {c['key']: c for c in cols}, 'Warden', '../')
    assert 'At each threshold, Warden gains:' in html and '>35</b>' in html
    assert 'Base Bullet Damage' in html and 'Base Health' in html and 'Weapon Range' not in html   # 0 gains left out
