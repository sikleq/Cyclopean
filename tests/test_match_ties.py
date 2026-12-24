"""The last looks at a window's ties and the rules of Fable's audit of every change (2026-12-24)."""
from builders import row_rules
from pipeline import classify, field_labels, flags, match_rules, semantics
from pipeline.match_score import ent_key
from pipeline.match_ties import closest, drop_looks, own_line_only, stated_values, states, untie
from pipeline.match_values import MChange


def change(path='m_mapAbilityProperties.WeaponPower.m_strValue', label='Weapon Damage', old=None, new=12, op='add', eid='upgrade_x',
           file='abilities.vdata', kind='item', unit='%', status='hidden', lines=()):
    c = MChange(file, eid, path, op, old, new, 'balance', kind, None, label, False, [1])
    c.unit, c.status, c.lines = unit, status, list(lines)
    return c


def line(text, status='unmatched', changes=()):
    return {'text': text, 'status': status, 'changes': list(changes)}


def stated(text, c, name='rapid recharge'):
    ln = line(text)
    n = stated_values([{'title': '', 'lines': [ln]}], [c], {name: [f'{c.file}:{c.eid}']}, lambda _: False)
    return n, ln


def test_a_hidden_value_its_own_line_states_is_documented():
    c = change()
    n, ln = stated('Rapid Recharge: Now gains +12% Weapon Damage (T1 Extra Charge gives +6%)', c)
    assert n == 1 and c.status == 'documented' and ln['status'] == 'documented' and ln['changes'] == [c.key]


def test_a_value_stays_hidden_when_the_line_names_another_property_or_number():
    for text in ('Rapid Recharge: Now gains +12% Fire Rate', 'Rapid Recharge: Now gains +14% Weapon Damage',
                 'Rapid Recharge: Weapon Damage increased by 12%', 'Other Thing: Now gains +12% Weapon Damage'):
        c = change()
        assert stated(text, c)[0] == 0 and c.status == 'hidden', text


def test_a_damage_resistance_is_the_bullets_and_the_spirits_but_bullet_is_not_spirit():
    spirit = {'label': 'Spirit Resist', 'path': 'm_mapAbilityProperties.TechResist.m_strValue', 'new': 80}
    assert stated('Rapid Recharge: provides 80% Damage Resistance', change(**spirit))[0] == 1
    assert stated('Rapid Recharge: provides 80% Bullet Resist', change(**spirit))[0] == 0


def test_a_change_keeps_only_the_line_that_gives_its_numbers():
    own, other = 'Vindicta: Assassinate T2 reduced from +120 to +110', 'All objectives now take 50% less damage'
    c = change(label='T2: Damage', old=120, new=110, op='change', unit='', status='documented', lines=[own, other])
    a, b = line(own, 'documented', [c.key]), line(other, 'described', [c.key])
    assert own_line_only([{'title': '', 'lines': [a, b]}], [c]) == 1
    assert c.lines == [own] and a['changes'] == [c.key] and b == {'text': other, 'status': 'unmatched', 'changes': []}


def test_the_line_with_the_numbers_beats_one_whose_percent_happens_to_fit():
    own, other = 'Doorman: Hotel Guest cost of stay damage reduced from 150 to 75', 'Doorman: Gun pierces, damage reduced by 50%'
    c = change(label='Damage', old=150, new=75, op='change', unit='', status='documented', lines=[own, other])
    own_line_only([{'title': '', 'lines': [line(own, 'documented', [c.key]), line(other, 'documented', [c.key])]}], [c])
    assert c.lines == [own]


def test_a_change_no_line_gives_numbers_for_keeps_them_all():
    c = change(old=5, new=6, op='change', status='described', lines=['A: reworked', 'A: now stronger'])
    assert own_line_only([], [c]) == 0 and len(c.lines) == 2


def test_a_move_by_a_percent_states_no_value():
    assert not states(change(new=10, unit=''), 'Haze: Sleep dagger hitbox reduced by 10%')


def test_a_class_named_first_makes_a_line_global_and_small_clips_round_either_way():
    num = semantics.__dict__.get('_num') or (lambda v: float(v))
    cat = {f'abilities.vdata:gun{i}': {'kind': 'weapon', 'id': f'gun{i}'} for i in range(2)}
    guns = [change(path='m_mapWeaponInfos.primary.m_iClipSize', label='Ammo', old=o, new=n, op='change', eid=f'gun{i}', kind='weapon', unit='')
            for i, (o, n) in enumerate(((8, 9), (30, 31)))]
    assert len(match_rules.global_line('Base ammo increased by 5% (except for Haze and Wraith)', guns, cat, num)) == 2


def test_neutral_souls_cover_every_camp_and_not_its_health():
    cat = {'npc_units.vdata:a': {'kind': 'neutral', 'id': 'a'}}
    souls = change(path='m_flGoldReward', label='Soul Bounty', old=100, new=85, op='change', eid='a', file='npc_units.vdata', kind='neutral')
    health = change(path='m_nMaxHealth', label='Health', old=100, new=85, op='change', eid='a', file='npc_units.vdata', kind='neutral')
    assert match_rules.global_line('Neutrals soul values reduced by 15%', [souls, health], cat, float) == [souls]
    assert match_rules.global_line('Small neutrals bounty reduced by 15%', [souls], cat, float) is None


def test_work_on_sounds_and_looks_is_not_looked_for_in_the_data():
    topic = match_rules.untracked_topic
    assert topic('Updated bounce pad sound') == 'sound' and topic('Remastered weapon fire for Paradox') == 'sound'
    assert topic('Added new effects for Knockdown') == 'visual'
    assert topic('Hovering items in the shop will now highlight their components') == 'interface'
    assert topic('Walkers now regenerate out of combat') is None
    assert topic('Doorways now reveal on the minimap for enemies', has_subject=True) is None


def side(path, old, new, kind='ability'):
    return semantics.direction(path, old, new, kind)[0]


def test_the_side_valves_own_words_give():
    prop = 'm_mapAbilityProperties.{}.m_strValue'.format
    worse = [('RegenIncomingDamageDuration', 14, 16), ('DamageToStack', 100, 120), ('RevealOnDamageDuration', 0.25, 1),
             ('DrowsyDuration', 0.25, 0.35), ('MinDistance', 6, 7), ('MoveSpeedReduction', 25, 40),
             ('InfestDamageTakenPercent', 35, 30)]
    for name, old, new in worse:
        assert side(prop(name), old, new) == 'nerf', name
    assert side(prop('AllyOutgoingDamagePercent'), -50, -30) == 'buff'
    assert side(prop('MultiHitPenaltyPercentage'), 50, 65) == 'buff'
    assert side(prop('BuildUpPerShot'), 0.92, 1.06, 'item') == 'nerf'          # "Buildup is now 15% harder"
    assert side(prop('BuildUpPerShot'), 5, 6) == 'buff'                        # a hero's own venom
    assert side(prop('TickRate'), 1, 0.25) == 'changed'


def test_a_property_named_a_percent_prints_one():
    assert field_labels.prop_unit({'dothealthpercent_postfix': '% DPS'}, 'DotHealthPercent') == '%'
    assert field_labels.prop_unit({}, 'SlideResist') == '%'
    assert field_labels.prop_unit({}, 'BonusHealth') == ''


def test_the_games_words_stand_for_the_engines():
    assert field_labels.game_words('Rejuvinator Drop Duration') == 'Rejuvenator Drop Duration'
    assert field_labels.game_words('Tier1 Kill Souls') == 'Guardian Kill Souls'
    assert field_labels.game_words('Idol Drop Height') == 'Urn Drop Height'
    added, _ = flags.diff('m_projectileInfo.m_nBehaviors', None, 'PBF_StickToTarget | PBF_DisableTouchOnHit')
    assert added == [('sticks to targets', 0)]


def test_a_multiplier_written_out_as_one_is_no_change():
    assert classify.category('m_mapStartingStats.ECritDamageReceivedScale', None, 1) == 'technical'
    assert classify.category('m_mapStartingStats.ECritDamageReceivedScale', None, 0.75) == 'balance'


def test_one_stat_in_two_fields_reads_once():
    def r(label, path, status='hidden', old='15%', new='12%'):
        return {'key': f'abilities.vdata:upgrade_x:{path}', 'path': path, 'label': label, 'op': 'change', 'old_s': old, 'new_s': new,
                'status': status}
    rows = row_rules.drop_twins([r('Radius', 'a'), r('Ability Range', 'b', 'documented'), r('Damage', 'c', old='1', new='2')])
    assert [(x['label'], x['status']) for x in rows] == [('Ability Range', 'documented'), ('Damage', 'hidden')]
    assert len(row_rules.drop_twins([r('Radius', 'a', old='15m', new='12m'), r('Ability Range', 'b', old='15m', new='12m')])) == 2


def test_the_line_that_names_the_entity_beats_one_with_the_same_numbers():
    own, other = 'Metal Skin duration reduced from 4s to 3s', 'Rejuv duration reduced from 4 to 3 minutes'
    c = change(label='Duration', old=4, new=3, op='change', unit='s', status='documented', lines=[other, own])
    ls = [line(other, 'documented', [c.key]), line(own, 'documented', [c.key])]
    own_line_only([{'title': '', 'lines': ls}], [c], {'metal skin': [ent_key(c)]})
    assert c.lines == [own]
    assert ls[0]['changes'] == [] and ls[0]['status'] == 'unmatched'


def test_the_line_that_names_the_property_beats_its_twin():
    own, other = 'Veil Walker: Spirit Shield increased from 200 to 250', 'Veil Walker: Bullet Shield increased from 200 to 250'
    c = change(label='Spirit Shield', old=200, new=250, op='change', unit='', status='documented', lines=[other, own])
    own_line_only([{'title': '', 'lines': [line(other, 'documented', [c.key]), line(own, 'documented', [c.key])]}], [c], {})
    assert c.lines == [own]


def test_a_line_about_a_sound_holds_no_numbers():
    text = 'Now plays a sound every time a stack is gained.'
    c = change(label='Heal Per Stack', old=30, new=20, op='change', unit='', status='described', lines=[text])
    ln = line(text, 'described', [c.key])
    assert drop_looks([{'title': '', 'lines': [ln]}], [c]) == 1
    assert c.status == 'hidden' and c.lines == []
    assert ln['changes'] == [] and (ln['status'], ln['topic']) == ('untracked', 'sound')


def test_a_line_under_a_heading_is_let_go_too():
    text = 'Now plays a sound every time a stack is gained.'
    c = change(label='Heal Per Stack', old=30, new=20, op='change', unit='', status='described', lines=[f'Restorative Locket: {text}'])
    ln = line(text, 'described', [c.key])
    assert drop_looks([{'title': '', 'lines': [ln]}], [c]) == 1
    assert c.status == 'hidden' and ln['changes'] == []


def test_a_line_that_only_mentions_a_look_keeps_its_change():
    text = 'Effects revision, damage reduced from 30 to 20'
    c = change(label='Damage', old=30, new=20, op='change', unit='', status='documented', lines=[text])
    assert drop_looks([{'title': '', 'lines': [line(text, 'documented', [c.key])]}], [c]) == 0
    assert c.status == 'documented'


def test_untie_frees_only_the_rows_in_its_scope_and_patch():
    text = 'Bullet damage falloff now maxes out at ~65m instead of ~70m'
    gun = change(label='Bullet Damage', old=5, new=6, op='change', unit='', status='described', lines=[text])
    fix = [{'patch': 'p', 'line': 'Bullet damage falloff', 'match': [{'path': gun.path}]}]
    ln = line(text, 'described', [gun.key])
    scope = lambda m, c: m['path'] == c.path
    assert untie('other', [{'title': '', 'lines': [ln]}], [gun], fix, scope) == 0
    assert untie('p', [{'title': '', 'lines': [ln]}], [gun], fix, scope) == 1
    assert gun.status == 'hidden' and ln['status'] == 'unmatched'


def test_a_channel_that_is_the_effect_itself_is_better_longer():
    from pipeline import semantics
    path = 'm_mapAbilityProperties.AbilityChannelTime.m_strValue'
    assert semantics.turned('citadel_ability_bebop_laser_beam', path, semantics.direction(path, 8, 10, 'ability')[0]) == 'buff'
    assert semantics.turned('citadel_ability_lash_ultimate', path, semantics.direction(path, 2, 2.3, 'ability')[0]) == 'nerf'
    assert semantics.turned('ability_frank_painaura', 'm_mapAbilityProperties.AbilityDuration.m_strValue', 'nerf') == 'buff'


def test_valves_own_words_give_the_tag():
    from pipeline.match import tag_by_words
    row = {'key': 'k', 'file': 'abilities.vdata', 'id': 'viscous_telepunch', 'path': 'r', 'op': 'change', 'dir': 'buff'}
    lines = [{'text': 'Viscous: Puddle Punch Range reduced from 70m to 60m', 'changes': ['k']}]
    fixes = [{'patch': 'p', 'line': 'Puddle Punch Range reduced', 'tag': 'nerf', 'match': [{'path': '^r$'}]}]
    assert tag_by_words('p', [{'lines': lines}], [row], fixes) == 1 and row['dir'] == 'nerf'
    assert tag_by_words('p', [{'lines': [{**lines[0], 'changes': []}]}], [{**row, 'dir': 'buff'}], fixes) == 0


def test_every_line_fix_names_a_patch_a_line_and_why():
    import re
    from pipeline.match import load_line_fixes
    fixes = load_line_fixes()
    assert fixes['not_this_line'] and fixes['tag']
    for f in fixes['not_this_line'] + fixes['tag']:
        assert f['patch'] and f['line'] and f['why'] and f['match']
        assert all(re.compile(m[k]) for m in f['match'] for k in ('path', 'id') if m.get(k))
    assert {f['tag'] for f in fixes['tag']} <= {'buff', 'nerf', 'changed'}


def test_a_matcher_run_that_breaks_leaves_the_old_patches(tmp_path, monkeypatch):
    import pytest
    from pipeline import match
    (tmp_path / '2026-01-01.json.gz').write_bytes(b'old')
    monkeypatch.setattr(match, 'OUT', tmp_path)
    monkeypatch.setattr(match, 'group', lambda: ['patch'])
    monkeypatch.setattr(match, 'reassign_ambiguous', lambda *a: 0)

    def broken(*a):
        raise NameError('untie')
    monkeypatch.setattr(match, 'build_patch', broken)
    with pytest.raises(NameError):
        match.run()
    assert (tmp_path / '2026-01-01.json.gz').read_bytes() == b'old'


def test_a_slow_on_dannys_jetpack_is_his_loss():
    for leaf in ('Lateral', 'Vertical'):
        path = f'm_flSlowEffectiveness{leaf}'
        assert semantics.direction(path, 0.7, 0.8, 'ability')[0] == 'nerf'
        assert semantics.direction(path, 0.5, 0.35, 'ability')[0] == 'buff'


def test_a_coefficient_reads_the_stat_it_grew_with_then():
    from pipeline import labels
    from pipeline.match_window import _window_change
    path = 'm_mapAbilityProperties.Damage.m_subclassScaleFunction.m_flStatScale'
    tok = {'Damage_label': 'Damage'}
    now = {'label': 'Damage (light melee damage scaling)', 'unit': '', 'sign': '', 'src': 'loc'}
    old = labels.canonical
    labels.canonical = lambda key, d: now
    try:
        c = _window_change('abilities.vdata', 'hook', {'path': path, 'op': 'add', 'new': 2, 'cat': 'balance'}, {'kind': 'ability'}, [5339], False, tok, {})
        later = _window_change('abilities.vdata', 'hook', {'path': path, 'op': 'change', 'old': 1, 'new': 2, 'cat': 'balance', 'scaled_by': 'ELightMeleeDamage'},
                               {'kind': 'ability'}, [6433], False, tok, {})
    finally:
        labels.canonical = old
    assert c.shown == 'Damage (spirit scaling)' and later.shown == now['label']


def test_a_charge_delay_that_left_its_upgrade_for_the_ability_is_no_change():
    from pipeline.match_window import mark_moved_delays
    path = 'm_mapAbilityProperties.AbilityCooldownBetweenCharge.m_strValue'
    tier = 'm_vecAbilityUpgrades[1].m_vecPropertyUpgrades{AbilityCooldownBetweenCharge}.m_strBonus'
    base, gone = change(path=path, old=0, new=7, op='change', eid='a'), change(path=tier, old=7, new=None, op='remove', eid='a')
    other, less = change(path=path, old=0, new=7, op='change', eid='b'), change(path=tier, old=9, new=None, op='remove', eid='b')
    assert mark_moved_delays([base, gone, other, less]) == 1
    assert base.moved and gone.moved and not other.moved and not less.moved


def test_a_bonus_given_another_way_is_a_rework():
    from builders.render import tag_of
    from pipeline.match_window import given_another_way
    reg = 'm_vecAutoRegisterModifierValueFromAbilityPropertyName'
    always, proc = 'm_AutoIntrinsicModifiers{modifier_intrinsic_base}', 'm_AutoIntrinsicModifiers{watcher}.m_ProcModifier'
    rate = change(path='m_mapAbilityProperties.BonusFireRate.m_strValue', old=20, new=35, op='change')
    lists = [change(path=f'{always}.{reg}', old=['Lifesteal', 'BonusFireRate'], new=['Lifesteal'], op='change'),
             change(path=f'{proc}.{reg}', old='BonusSpirit', new='BonusFireRate, BonusSpirit', op='change')]
    assert given_another_way([rate, *lists]) == {rate.key}
    renamed = [change(path=f'{always}.{reg}', old=['BonusFireRate'], new=[], op='change'),
               change(path='m_AutoIntrinsicModifiers{stats}.' + reg, old=[], new=['BonusFireRate'], op='change')]
    assert given_another_way([rate, *renamed]) == set()
    assert tag_of({'op': 'change', 'dir': 'changed', 'cat': 'balance', 'rebuilt': True})[0] == 'rework'


def test_an_old_copy_of_a_live_item_does_not_read_as_the_item_gone():
    from pipeline.match import entity_events
    cat = {k: {'file': 'abilities.vdata', 'id': k, 'name': 'Armor Piercing Rounds', 'first': [f, ''], 'last': [6956, ''], 'alive': True}
           for k, f in (('upgrade_aprounds', 5554),)}
    x = {'file': 'abilities.vdata', 'id': 'upgrade_old', 'kind': 'item', 'name': 'Armor Piercing Rounds', 'build': 6540}
    ev = entity_events({'entities_removed': [x]}, '', {}, cat, [{'build': 6540}])[0]['change']
    assert ev['label'] == 'An old copy removed from the game files' and ev['copy']
    alone = entity_events({'entities_removed': [{**x, 'name': 'Combo Breaker'}]}, '', {}, cat, [{'build': 6540}])[0]['change']
    assert alone['label'] == 'Removed from the game files' and 'copy' not in alone
    new = entity_events({'entities_added': [{**x, 'build': 6000}]}, '', {}, cat, [{'build': 6000}])[0]['change']
    assert new['label'] == 'Added to the game files'                 # an item that comes is news
    both = {'entities_removed': [x, {**x, 'id': 'upgrade_aprounds'}]}      # the two went together: neither lives on
    assert not any('copy' in e['change'] for e in entity_events(both, '', {}, cat, [{'build': 6540}]))
    renamed = {'k': {**cat['upgrade_aprounds'], 'name': 'Armor Piercer'}}  # today's name is another, the window's is the same
    tok = {'upgrade_aprounds': 'Armor Piercing Rounds'}
    assert entity_events({'entities_removed': [x]}, '', tok, renamed, [{'build': 6540}])[0]['change']['copy']


def test_a_line_whose_change_landed_later_with_other_numbers_is_tied_by_hand():
    from types import SimpleNamespace as NS

    import pytest
    from pipeline.match import landed_by_hand
    row = {'key': 'k', 'file': 'misc.vdata', 'id': 'medic', 'path': 'm_flBase', 'op': 'change', 'status': 'hidden', 'cat': 'balance', 'builds': [9]}
    ln = {'text': 'Medic heal reduced from 16% to 14%', 'status': 'unmatched', 'changes': []}
    a = {'sections': [{'lines': [ln]}], 'line_counts': {'unmatched': 1}, 'entities': []}
    b = {'sections': [], 'entities': [{'changes': [row]}], 'counts': {'hidden': 1, 'described': 0}}
    results = [(NS(id='a', title='A'), a), (NS(id='b', title='B'), b)]
    x = {'patch': 'a', 'in': 'b', 'line': 'medic heal reduced', 'match': [{'path': '^m_flBase$'}]}
    assert landed_by_hand(results, [x]) == 1
    assert row['status'] == 'described' and row['noted_in'] == {'patch': 'a', 'title': 'A'} and b['counts'] == {'hidden': 0, 'described': 1}
    assert ln['status'] == 'described' and ln['late']['patch'] == 'b' and a['line_counts'] == {'unmatched': 0, 'described': 1}
    with pytest.raises(ValueError):
        landed_by_hand(results, [{**x, 'match': [{'path': 'nothing'}]}])


def test_a_line_is_found_under_its_own_heading():
    from pipeline.match import _line_under
    ls = [{'text': t} for t in ('Mystic Burst', 'Now uses charge-up mechanic.', 'Quicksilver Reload', 'Now uses charge-up mechanic.')]
    s = [{'lines': ls}]
    assert _line_under(s, 'now uses charge-up', '') is ls[1]
    assert _line_under(s, 'now uses charge-up', 'quicksilver reload') is ls[3]
    assert _line_under(s, 'now uses charge-up', 'phantom strike') is None


def test_one_small_buff_is_a_net_buff_not_mixed():
    from builders.weights import net_of
    buff = {'op': 'change', 'dir': 'buff', 'cat': 'balance', 'pct': 3.5, 'path': 'x'}
    nerf = {**buff, 'dir': 'nerf'}
    assert net_of([buff]) == 'buff' and net_of([nerf, nerf]) == 'nerf'
    assert net_of([buff, nerf]) == 'mix'


def test_a_longer_fuse_of_sticky_bomb_is_a_nerf():
    from pipeline import semantics
    for field in ('FuseTime', 'AbilityDuration'):
        path = f'm_mapAbilityProperties.{field}.m_strValue'
        d, _ = semantics.direction(path, 3.0, 3.5, 'ability')
        assert semantics.turned('citadel_ability_sticky_bomb', path, d) == 'nerf'


def _gone_and_came(was, now, old, new, eid='trooper_melee'):
    base = {'file': 'npc_units.vdata', 'id': eid, 'cat': 'balance', 'status': 'hidden', 'dir': 'changed', 'pct': None, 'builds': [1]}
    return [{**base, 'key': f'npc_units.vdata:{eid}:{was}', 'path': was, 'op': 'remove', 'label': 'Attack Trooper Max Range', 'old_s': old, 'new_s': '—'},
            {**base, 'key': f'npc_units.vdata:{eid}:{now}', 'path': now, 'op': 'add', 'label': 'Max Range vs Trooper', 'old_s': '—', 'new_s': new}]


def test_a_field_valve_renamed_is_no_removal_and_no_news():
    was, now = 'm_flAttackTrooperMaxRange', 'm_VSTrooper.m_flMaxRange'
    assert row_rules.merge_renames(_gone_and_came(was, now, '17.78m', '17.78m')) == []
    one = row_rules.merge_renames(_gone_and_came(was, now, '17.78m', '20m'))
    assert len(one) == 1 and (one[0]['old_s'], one[0]['new_s']) == ('17.78m', '20m')
    assert len(row_rules.merge_renames(_gone_and_came(was, 'm_VSShrine.m_flMaxRange', '17.78m', '17.78m'))) == 2     # another foe


def test_a_number_the_notes_give_with_a_unit_carries_it():
    unit = lambda path, **kw: field_labels.describe(path, {}, **kw).get('unit')
    assert unit('m_sModifer.m_vecModifierValues{MODIFIER_VALUE_FIRE_RATE}.m_valueMin') == '%'
    assert unit('m_MapModCostBonuses.EItemSlotType_WeaponMod{4800}.flBonus') == '%'
    assert not unit('m_MapModCostBonuses.EItemSlotType_Tech{4800}.flBonus')                 # flat Spirit Power
    assert unit('m_flKillCheckWindow') == 's' and unit('m_flFirstBounceDetonateTimer') == 's'
    assert unit('m_mapAbilityProperties.BounceGrace.m_strValue') == 's' and unit('m_mapAbilityProperties.DecayingResist.m_strValue') == '%'


def test_the_notes_los_is_the_labels_line_of_sight():
    from pipeline.match_values import words
    label = field_labels.describe('m_mapAbilityProperties.RopeSnapNoLOSDuration.m_strValue', {})['label']
    assert label == 'Rope Snap No Line of Sight Duration'
    assert 'sight' in words(label) & words('Billy: Chain Gang time to break LOS increased by 0.1s')


def test_what_a_percent_gains_is_percent():
    tok = {'bonusfirerate_postfix': '%', 'cooldown_postfix': 's'}
    unit = lambda path, **kw: field_labels.describe(path, tok, **kw).get('unit') or ''
    grows = 'm_mapAbilityProperties.%s.m_subclassScaleFunction.m_flStatScale'
    assert unit(grows % 'BonusFireRate') == '%'
    assert unit(grows % 'MaxBonusBulletDamage') == '%'          # Kinetic Carbine: flat base, percent growth
    assert unit('m_mapAbilityProperties.MaxBonusBulletDamage.m_strValue') == ''
    assert unit(grows % 'Damage') == '' and unit(grows % 'Cooldown') == ''
    tier = 'm_vecAbilityUpgrades[2].m_vecPropertyUpgrades{BonusFireRate%s}.%s'
    assert unit(tier % ('|EAddToScale', 'm_strBonus'), kind='ability') == '%'
    assert unit(tier % ('|EMultiplyScale', 'm_strBonus'), kind='ability') == ''
    assert unit(tier % ('', 'm_strStreetBrawlBonus'), kind='ability') == '%'


def test_every_projectile_flag_of_the_data_has_words():
    import gzip
    import json
    import re
    from pathlib import Path
    from pipeline import flags
    seen = set()
    for f in (Path(__file__).parents[1] / 'data/patches').glob('*.json.gz'):
        seen |= set(re.findall(r'PBF_([A-Za-z]+)', json.dumps(json.loads(gzip.decompress(f.read_bytes())))))
    assert len(seen) > 10
    plumbing = {'DisableRemoveOnTouchTrackedTarget', 'DisableRemoveOnDoneTracking', 'DisableTouchOnHit', 'NotTurnTowardVelocity',
                'TouchAllEntitiesEachTick', 'DisableTriggerProjectileImpactBehavior'}
    assert seen - set(flags.PROJECTILE) - plumbing == set()
    from builders.render import _short_flag, readable_value
    assert _short_flag('PBF_DisableTouchOnHit') == readable_value('PBF_DisableTouchOnHit') == 'disable touch on hit'
    assert readable_value('MODIFIER_VALUE_TECH_POWER') == 'Spirit Power'


def test_of_two_lines_with_the_same_numbers_a_change_keeps_the_one_with_its_words():
    bullet, spirit = 'Veil Walker: Bullet Shield increased from 200 to 250', 'Veil Walker: Spirit Shield increased from 200 to 250'
    for label, own in (('Spirit Shield Health', spirit), ('Bullet Shield Health', bullet)):
        assert closest(change(label=label, old=200, new=250, op='change', unit=''), [bullet, spirit], {}) == [own]
    # a value that came may belong to both: the aura that went and the runner's own resist (2026-05-28)
    aura, own = 'Urn no longer provides the +35% Spirit Resist aura for the behind team', 'Urn runner now gains +35% Spirit Resist'
    assert closest(change(label='Trailing Team Bonus Spirit Resist', new=35), [aura, own], {}) == [aura, own]
    base, bonus = 'Vindicta: Assassinate base damage reduced from 120 to 100', 'Vindicta: Assassinate bonus damage reduced from 120 to 100'
    assert closest(change(label='Max Bonus Damage', old=120, new=100, op='change'), [base, bonus], {}) == [bonus]


def test_minutes_on_a_line_are_no_old_value():
    from pipeline.match_lines import _old_from_notes
    text = 'Powerups now start weaker and grow stronger (from 10 minutes to 40 minutes)'
    power = change(path='m_sModifer.m_vecModifierValues{MODIFIER_VALUE_TECH_POWER}.m_valueMax', new=40, unit='')
    _old_from_notes(power, [(10.0, 40.0)], text)
    assert power.op == 'add' and power.old is None
    when = change(path='m_flMatchTimeMinsForLevel2Pickups', new=40, unit='')
    _old_from_notes(when, [(10.0, 40.0)], text)
    assert when.op == 'change' and when.old == 10


def _speeds(projectile, gun_was, gun_now, eid='citadel_ability_hornet_sting'):
    return [change(path='m_projectileInfo.m_flSpeed', old=projectile, new=None, op='remove', eid=eid, unit=''),
            change(path='m_mapWeaponInfos.primary.m_flBulletSpeed', old=gun_was, new=gun_now, op='change', eid=eid, unit='')]


def test_a_projectile_fired_as_a_bullet_keeps_its_own_old_speed():
    from pipeline.match import change_json
    from pipeline.match_window import fired_as_bullet
    # "Crow Familiar projectile speed increased from 3500 to 4750": the gun block's 10000 was never used
    (c,) = fired_as_bullet(_speeds(3500, 10000, 4750))
    assert (c.op, c.old, c.new, change_json(c)['dir']) == ('change', 3500, 4750, 'buff')
    assert fired_as_bullet(_speeds(1600, 10000, 1600)) == []             # Pulse Grenade: nothing changed
    assert len(fired_as_bullet(_speeds(3500, 9000, 4750))) == 2          # a gun with a speed of its own
    other = _speeds(3500, 10000, 4750)
    other[0].eid = 'ability_other'
    assert len(fired_as_bullet(other)) == 2


def test_the_rows_of_the_last_audit_stand_on_their_own_lines():
    """The 18 rows the audit left open (2026-12-24), in the data the site is built from."""
    from builders import archive

    def lines_of(pid, eid, path):
        keys = {c['key'] for e in archive.patch(pid)['entities'] if e['id'] == eid for c in e['changes'] if c.get('path') == path}
        assert keys, (pid, eid, path)
        return [ln['text'] for s in archive.patch(pid)['sections'] for ln in s['lines'] if keys & set(ln['changes'])]

    prop = 'm_mapAbilityProperties.%s.m_strValue'
    for pid, eid, path, words in (
            ('2024-10-24', 'upgrade_veil_walker', prop % 'TechShieldMaxHealth', 'Spirit Shield'),
            ('2024-11-21', 'ability_immobilize_trap', 'm_vecAbilityUpgrades[1].m_vecPropertyUpgrades{TetherDuration}.m_strBonus', 'T2 changed'),
            ('2024-12-06', 'citadel_ability_hornet_sting', 'm_mapWeaponInfos.primary.m_flBulletSpeed', 'projectile speed'),
            ('2026-03-25', 'ability_nano_dash', prop % 'ImpactDamage', 'base damage'),
            ('2026-06-04', 'ability_golden_idol', prop % 'TrailingTeamBonusSprintSpeed', '+4m to +5m'),
            ('2026-06-04', 'ability_golden_idol', prop % 'TrailingTeamBonusDebuffResist', 'Debuff Resistance'),
            ('2026-09-29', 'neutral_sinners_sacrifice', 'm_flMiniGameFastChance', 'variable timings')):
        got = lines_of(pid, eid, path)
        assert len(got) == 1 and words in got[0], (pid, got)
    surge = 'm_mapAbilityProperties.BonusPerChain.m_subclassScaleFunction.m_flStatScale'
    assert lines_of('2026-03-06', 'ability_power_surge', surge) == []
    powers = [c for e in archive.patch('2024-11-21')['entities'] if e['id'] == 'casting_powerup_pickup' for c in e['changes']
              if 'TECH_POWER' in str(c.get('path')) and c['path'].endswith('m_valueMax')]
    assert powers and all(c['op'] == 'add' for c in powers)
