"""The Game section (coverage audit 2026-10-05, part 2): everything that is not one hero, item or unit — the Soul Urn,
crates, powerups, souls, respawn, the level curve, console variables — on pages of its own, the archive's console
variables whole, ability / item / hero name and description changes on their pages, and a check that every gameplay
row of data/patches lands on a page."""
import re

import pytest

from tests.helpers import make_ch

ch = make_ch(key='k:x')


ROW = {'id': '2026-06-04', 'date': '2026-06-04', 'title': 'Minor Update - 06-04-2026'}


# ---- where an entry goes ---------------------------------------------------------------------------------------

@pytest.mark.parametrize('subject, where', [
    ('misc.vdata:citadel_idol_cashin#global', ('urn', 'urn')),
    ('abilities.vdata:ability_golden_idol#ability_other', ('urn', 'urn')),
    ('misc.vdata:xp_orb_idol_dropoff#global', ('urn', 'urn')),          # the Urn's souls before every soul orb
    ('misc.vdata:citadel_koth_cashin#global', ('urn', 'rift')),
    ('misc.vdata:xp_orb_trooper#global', ('souls', 'orbs')),
    ('generic_data.vdata:m_flLanePhaseGoldShareFrac#global', ('souls', 'share')),
    ('generic_data.vdata:m_ObjectiveParams#global', ('souls', 'objectives')),
    ('misc.vdata:citadel_breakable_item_container#global', ('breakables', 'crates')),
    ('misc.vdata:gun_powerup_pickup#global', ('pickups', 'powerups')),
    ('misc.vdata:wp_permanent_pickup_lv2#global', ('pickups', 'buffs')),
    ('generic_data.vdata:m_RejuvParams#global', ('pickups', 'rejuv')),
    ('heroes.vdata:@all:m_mapLevelInfo.10.m_bUseStandardUpgrade', ('progression', 'levels')),
    ('heroes.vdata:@all:m_MapModCostBonuses.EItemSlotType_Armor{16000}.flBonus', ('progression', 'invest')),
    ('heroes.vdata:hero_base#hero', ('progression', 'every')),
    ('abilities.vdata:@all:m_nUpgradeSlotCost', ('shop', 'prices')),
    ('abilities.vdata:@all:m_mapAttacks.EAttackType_Heavy.m_flAttackEventTime', ('combat', 'melee')),
    ('abilities.vdata:citadel_ability_dash#shared', ('combat', 'moves')),
    ('modifiers.vdata:modifier_citadel_catapult_damage_watcher#modifier', ('combat', 'rules')),
    ('npc_units.vdata:trooper_base#trooper', ('troopers', 'troopers')),
    ('npc_units.vdata:neutral_base#neutral', ('camps', 'camps')),
    ('generic_data.vdata:m_StreetBrawl#global', ('modes', 'brawl')),
    ('convar:citadel_player_spawn_time_max_ramp_1', ('respawn', 'respawn')),
    ('convar:citadel_crate_reward_base', ('breakables', 'crates')),        # a crate's reward is the crate's
    ('convar:citadel_koth_warning_time', ('urn', 'rift')),
    ('convar:citadel_trooper_gold_reward', ('souls', 'rewards')),
    ('convar:citadel_tick_gold_period_duration_s', ('souls', 'rewards')),
    ('misc.vdata:something_new#global', ('other', 'objects')),           # nothing is lost
    # Halloween 2026 (build 6826): a cauldron is the event's, not a crate; the candy is no hero's move
    ('misc.vdata:citadel_breakable_prop_candy_cauldron#global', ('events', 'halloween')),
    ('misc.vdata:citadel_breakable_prop_punchable_troll#global', ('events', 'halloween')),
    ('abilities.vdata:seasonal_ability_eat_halloween_candy#shared', ('events', 'halloween')),
    ('modifiers.vdata:modifier_citadel_halloween_mask#modifier', ('events', 'halloween')),
    ('convar:citadel_halloween_candy_heavy_melee_drop_percent', ('events', 'halloween')),
    ('abilities.vdata:cosmetic_ability_snowball#shared', ('events', 'winter')),
    ('misc.vdata:citadel_breakable_prop_tough_crate#global', ('breakables', 'crates')),
    # Ranked (2026-11-13): a season's rules are the Ranked system's, not "Other"
    ('ranked_seasons.vdata:season_2#', ('ranked', 'seasons')),
    ('ranked_seasons.vdata:default_ranked#', ('ranked', 'seasons')),
])
def test_every_subject_has_a_system(subject, where):
    from builders.game_systems import place
    assert place(subject) == where


def test_the_game_takes_what_no_hero_item_or_unit_page_shows():
    from builders.game_systems import claimed, place_entity
    assert claimed({'file': 'abilities.vdata', 'id': 'ability_x', 'owner': 'hero_haze'})
    assert claimed({'file': 'abilities.vdata', 'id': 'upgrade_x', 'kind': 'item'})
    assert claimed({'file': 'abilities.vdata', 'id': 'citadel_ability_tier2boss_stomp', 'units': ['npc_boss_tier2']})
    assert claimed({'file': 'npc_units.vdata', 'id': 'trooper_normal'})
    assert not claimed({'file': 'npc_units.vdata', 'id': 'trooper_base', 'template': True})
    assert not claimed({'file': 'abilities.vdata', 'id': 'ability_golden_idol', 'kind': 'ability_other'})
    assert not claimed({'file': 'abilities.vdata', 'id': 'citadel_ability_jump', 'kind': 'shared'})
    # where the pages are built, exactly the rest: a hero with no page leaves its rows to the Game
    assert place_entity('abilities.vdata:ability_x', {'file': 'abilities.vdata', 'id': 'ability_x', 'owner': 'hero_z',
                                                      'kind': 'ability'}, pages=set()) == ('other', 'abilities')
    # scenery is no page's (classify.decor_entity): a shared edit spread over the breakable props lands on the cars
    assert place_entity('misc.vdata:vehicle_car_01', {'file': 'misc.vdata', 'id': 'vehicle_car_01'}) is None
    assert place_entity('generic_data.vdata:m_OutlineColorEnemy',
                        {'file': 'generic_data.vdata', 'id': 'm_OutlineColorEnemy'}) is None


def test_names_never_show_an_id():
    from builders.game_systems import name_of
    assert name_of('misc.vdata:citadel_idol_cashin') == 'Soul Urn delivery'
    assert name_of('npc_units.vdata:trooper_base', {'file': 'npc_units.vdata', 'id': 'trooper_base',
                                                    'template': True, 'name': 'trooper_base'}) == 'Trooper template'
    assert name_of('modifiers.vdata:modifier_citadel_something', {'file': 'modifiers.vdata',
                                                                  'id': 'modifier_citadel_something',
                                                                  'name': 'modifier_citadel_something'}) == 'Something'
    assert name_of('misc.vdata:citadel_breakable_prop_xyz_base', {'file': 'misc.vdata',
                                                                   'id': 'citadel_breakable_prop_xyz_base'}
                   ).endswith('(template)')
    assert name_of('loot_tables.vdata:all_items') == 'Loot table: All items'


def test_every_system_icon_is_in_the_game_files_or_a_site_glyph():
    from builders.common import GLYPHS
    from builders.game_systems import missing_icons, systems
    assert missing_icons() == []
    for s in systems():
        if s.icon.startswith('glyph:'):
            assert s.icon[6:] in GLYPHS, s.id


def test_game_and_unit_art_comes_from_the_extracted_game_files():
    """Review 2026-10-05: unit cards, the Game tiles and their groups were site glyphs. The art they take now is the
    game's own for the same thing (minimap marker, ping-wheel or HUD icon, the summoning ability's art), picked in
    data/overrides/game_icons.json and unit_icons.json: every image a rule names is one extract_icons pulls from the
    VPK, every manifest entry it made is a file in icons/, and the pages read the new keys."""
    import json
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / 'tools'))
    import extract_icons
    from builders.common import entity_icon, icon_manifest
    game = json.loads((root / 'data' / 'overrides' / 'game_icons.json').read_text(encoding='utf-8'))
    units = json.loads((root / 'data' / 'overrides' / 'unit_icons.json').read_text(encoding='utf-8'))
    images = game['systems'] + [r[1] for r in game['rules']] + [r[1] for r in units['rules']]
    for rel in images:
        assert any(f'panorama/images/{rel}'.startswith(p) for p in extract_icons.PREFIXES) or \
            rel.startswith('heroes/') and '/' not in rel[len('heroes/'):], rel          # heroes/ root files: HERO_ROOT
        assert not rel.startswith(('http', '//')) and rel.endswith(('_psd.png', '_png.png', '.svg')), rel
    for pattern, *_ in game['rules'] + units['rules']:
        re.compile(pattern)
    man = icon_manifest()
    for key, path in man.items():
        if path.startswith(('game/', 'units/_class/', 'units/_mark/')):
            assert (root / 'icons' / path).exists(), key
    assert man['unit:destroyable_building'] == 'units/_class/shield_generator.webp'         # 'Push Shrine' ping
    assert man['misc:citadel_item_pickup_idol'] == 'game/soul_jar_marker.webp'              # the Urn on the minimap
    assert entity_icon('modifiers.vdata', 'modifier_idol_pickup_aura', 'modifier', '../') == \
        '../icons/game/soul_jar_marker.webp'


def test_a_marker_lost_on_an_empty_canvas_is_cut_to_its_art():
    """extract_icons.trimmed: a 20x24 minimap marker on a 64x64 canvas showed as a speck on a 44px unit card."""
    import sys
    from pathlib import Path
    from PIL import Image
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
    from extract_icons import trimmed
    im = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    im.paste(Image.new('RGBA', (20, 24), (255, 255, 255, 255)), (22, 20))
    out = trimmed(im)
    assert out.size == (26, 26) and out.getchannel('A').getbbox() == (3, 1, 23, 25)
    full = Image.new('RGBA', (64, 64), (255, 0, 0, 255))                    # a portrait keeps its framing
    assert trimmed(full) is full


# ---- console variables ----------------------------------------------------------------------------------------

def cv(name, op='change', old=None, new=None, build=6601, flags='developmentonly gamedll defensive', status='hidden'):
    return {'name': name, 'op': op, 'old': old, 'new': new, 'build': build, 'flags': flags, 'status': status}


def test_the_patch_count_holds_its_console_variables(monkeypatch):
    """Review 2026-10-05: 2026-09-16's banner said 8 off the pages, its Game icons 12 — the console variables the
    Game pages and icons show were in no count."""
    from builders import game_systems, patch_counts
    monkeypatch.setattr(game_systems, 'convar_start', lambda: None)
    p = {'entities': [], 'extras': {'convars': [cv('citadel_player_spawn_time_max_ramp_1', old='35', new='37')]}}
    c = patch_counts.count(p, frozenset())
    assert c['changes'] == 1 and c['not_in_notes'] == 1 and patch_counts.off_pages(c) == 1


def test_console_variables_become_history_rows():
    from builders.game_systems import convar_changes
    rows = [cv('citadel_player_spawn_time_max_ramp_1', old='35', new='37', build=6690, status='documented'),
            cv('citadel_player_spawn_time_max_ramp_1', old='37', new='38', build=6694),
            cv('citadel_player_gold_reward_min', old='250', new='200'),
            cv('citadel_koth_warning_time', op='add', new='25', flags='gamedll clientdll replicated cheat'),
            cv('citadel_koth_spawn_window', op='remove', old='60', flags='gamedll cheat'),
            cv('citadel_crate_reward_base', op='desc', new='Reward'),                     # a description: no change
            cv('citadel_hud_scale', old='1', new='2', flags='clientdll archive'),          # the client's: archive only
            cv('citadel_crate_drop_duration_override', old='-1', new='5', flags='gamedll cheat'),   # a test hook
            cv('citadel_player_gold_reward_max', op='add', new='9', build=6395)]          # the tracking's first build
    got = {c['id']: c for c in convar_changes(rows, start_build=6395)}
    assert set(got) == {'citadel_player_spawn_time_max_ramp_1', 'citadel_player_gold_reward_min',
                        'citadel_koth_warning_time', 'citadel_koth_spawn_window'}
    spawn = got['citadel_player_spawn_time_max_ramp_1']
    # in the game's unit (game_systems.convar_value: a respawn ramp is seconds)
    assert (spawn['old_s'], spawn['new_s'], spawn['builds'], spawn['status']) == ('35s', '38s', [6690, 6694], 'documented')
    # a longer respawn is worse for whoever dies; fewer souls for a kill too
    assert spawn['dir'] == 'nerf' and got['citadel_player_gold_reward_min']['dir'] == 'nerf'
    assert got['citadel_koth_warning_time']['op'] == 'add' and got['citadel_koth_spawn_window']['op'] == 'remove'
    assert spawn['label'] == 'citadel_player_spawn_time_max_ramp_1'     # the one id a page shows (AGENTS)


def test_a_console_variables_unit_comes_from_whole_words_of_its_name():
    """The config's "ratio" (a bare number) matched inside "du-ratio-n": every *_duration read as a bare number (the Soul
    Urn's decay "45" for 45s, Soul rewards' neutral gold "180"), "celebration_delay" too."""
    from builders.game_systems import convar_unit, convar_value
    assert convar_value('citadel_idol_decay_duration', '45') == '45s'
    assert convar_value('citadel_player_neutral_gold_duration', '180') == '180s'
    assert convar_unit('citadel_trooper_celebration_delay') == ('s', '')
    assert convar_unit('citadel_trooper_instant_gold_ratio_laning') == ('', '')        # a real ratio stays bare
    assert convar_value('citadel_bounty_aoe_radius', '2165.35') == '55m'
    assert convar_unit('citadel_strange_thing') == ('', '')                              # "range" inside a word


def test_a_console_variable_without_a_side_moves_up_or_down():
    from builders.game_systems import convar_change, convar_side
    assert convar_side('citadel_player_gold_comeback_multiplier') == 0
    assert convar_change('citadel_player_gold_comeback_multiplier', 'change', '2.1', '2.268', 'hidden', [])['dir'] == 'up'
    assert convar_change('citadel_crate_respawn_interval', 'change', '360', '300', 'hidden', [])['dir'] == 'buff'


def test_the_rules_table_has_todays_values_and_their_history(monkeypatch):
    import builders.game_systems as gs
    from builders.game_rules import ledger, rules_page
    raw = [({'id': '2026-03-10', 'date': '2026-03-10'},
            [cv('citadel_player_spawn_time_max_ramp_1', op='add', new='30', build=6395),
             cv('citadel_hud_scale', op='add', new='1', build=6395, flags='clientdll')]),
           ({'id': '2026-06-30', 'date': '2026-06-30'}, [cv('citadel_player_spawn_time_max_ramp_1', old='30', new='35')]),
           ({'id': '2026-09-16', 'date': '2026-09-16'},
            [cv('citadel_player_spawn_time_max_ramp_1', old='35', new='38', build=6694)])]
    monkeypatch.setattr(gs, 'convar_start', lambda: 6395)       # the tracking's first build: a snapshot
    led = ledger(raw)
    html = rules_page(raw)
    spawn = led['citadel_player_spawn_time_max_ramp_1']
    assert spawn['value'] == '38' and [h[2:] for h in spawn['hist']] == [[30, 35], [35, 38]]
    assert 'citadel_player_spawn_time_max_ramp_1' in html and 'citadel_hud_scale' not in html
    assert re.search(r'data-hist=.*?\[6694,"2026-09-16",35,38\]', html)
    # review 2026-10-05: a search over the variables, no scroll box of its own, a variable added since the
    # tracking began reads NEW (not "—" beside a date)
    assert 'data-search-target="table.game-rules tbody tr:not(.sec)"' in html and 'table-scroll' not in html
    added = rules_page(raw + [({'id': '2026-09-20', 'date': '2026-09-20'},
                               [cv('citadel_player_spawn_time_min', op='add', new='5', build=6700)])])
    row = added.split('data-search="citadel_player_spawn_time_min"')[1].split('</tr>')[0]
    assert 'class="tag new"' in row


def test_the_designers_test_objects_are_on_no_game_page():
    """Review 2026-10-05: "Item projectile test 01, … + 4 more" led the Shop page, "Herotest orbspawner" sat on
    Souls; the Hero Labs target dummy is real."""
    from builders.game_systems import is_dev, place_entity
    for eid in ('item_projectile_test_01', 'citadel_herotest_orbspawner', 'neutral_camp_bug_herotest', 'x_debug'):
        assert is_dev({'id': eid}) and place_entity(f'misc.vdata:{eid}', {'file': 'misc.vdata', 'id': eid}) is None
    for eid in ('hero_targetdummy', 'citadel_breakable_latest', 'testament'):
        assert not is_dev({'id': eid}), eid


# ---- templates --------------------------------------------------------------------------------------------------

def test_a_templates_change_shows_only_where_no_heir_shows_it():
    from builders.game_pages import _heir_sigs, template_rows
    shown = ch(path='m_flAttackShrineMaxRange', old_s='', new_s='11.43m', op='add')
    alone = ch(path='m_flBulletSpeed', old_s='457.2m/s', new_s='152.4m/s')
    by_ent = {'npc_units.vdata:trooper_base': [(ROW, [shown, alone])],
              'npc_units.vdata:trooper_normal': [(ROW, [dict(shown)])]}
    cat = {'npc_units.vdata:trooper_base': {'id': 'trooper_base', 'template': True},
           'npc_units.vdata:trooper_normal': {'id': 'trooper_normal'}}
    rows = template_rows('npc_units.vdata:trooper_base', by_ent['npc_units.vdata:trooper_base'], _heir_sigs(by_ent, cat))
    assert rows == [(ROW, [alone])]


# ---- a system's page ---------------------------------------------------------------------------------------------

def _game_by_ent():
    from builders.game_systems import ALL_PREFIX, CONVAR_PREFIX
    urn = ch(path='m_flBounty', label='Bounty', old_s='1000', new_s='800', dir='nerf', pct=-20.0,
             key='misc.vdata:citadel_idol_cashin:m_flBounty')
    spread = ch(path='m_flPrimaryDropChance', label='Primary Drop Chance', old_s='25', new_s='0', dir='down',
                shared_n=3, shared_what='map objects', key='misc.vdata:a:m_flPrimaryDropChance')
    level = ch(path='m_mapLevelInfo.10.m_unRequiredGold', label='Level 10: souls needed', old_s='5000', new_s='5200',
               dir='nerf', status='described', shared_n=61, shared_what='heroes', shared_every=True)
    warn = {'key': 'convars:citadel_koth_warning_time:citadel_koth_warning_time', 'path': 'citadel_koth_warning_time',
            'op': 'change', 'cat': 'balance', 'label': 'citadel_koth_warning_time', 'old_s': '25', 'new_s': '20',
            'dir': 'down', 'pct': -20.0, 'status': 'documented'}
    return {
        'misc.vdata:citadel_idol_cashin': [(ROW, [urn])],
        'misc.vdata:citadel_breakable_item_container': [(ROW, [spread])],
        'misc.vdata:citadel_breakable_prop_drop_powerups': [(ROW, [dict(spread)])],
        ALL_PREFIX + 'heroes.vdata': [(ROW, [level])],
        CONVAR_PREFIX + 'citadel_koth_warning_time': [(ROW, [warn])],
        'heroes.vdata:hero_haze': [(ROW, [ch()])],
    }


def test_a_system_page_is_a_history_of_its_entries():
    from builders.game_pages import collect, system_page
    by_ent = _game_by_ent()
    entries, hist = collect(by_ent, {})
    assert 'heroes' not in str(entries.get('urn')) and set(entries) == {'urn', 'breakables', 'progression'}
    urn = system_page('urn', entries['urn'], hist, {})
    text = re.sub(r'<[^>]+>', ' ', urn)
    assert 'Soul Urn delivery' in text and 'Bounty' in text and 'citadel_koth_warning_time' in text
    assert 'Console variables' in text and 'href="../game/index.html">Game</a>' in urn
    # one edit spread over two breakables is ONE group naming both
    page = system_page('breakables', entries['breakables'], hist, {})
    crates = re.sub(r'<[^>]+>', ' ', page[page.index('id="history"'):])
    assert crates.count('Primary Drop Chance') == 1 and 'Breakable (powerups) · Crate' in crates
    # a rule for every hero is the part's own row, with how many it touches
    prog = system_page('progression', entries['progression'], hist, {})
    assert 'Level curve' in prog and 'all 61 heroes' in prog and 'shr-all' not in prog


def test_an_entrys_numbers_today_are_the_newest_values_of_its_history():
    """Review 2026-10-05: a system page had no "now" block. A field's newest value in the history is its value today
    (the history holds every move); a field removed since, a switch or a name, and work before release are no number
    of it; the newest move first."""
    from builders.game_now import entry_values
    r1 = {'id': '2026-03-01', 'date': '2026-03-01'}
    r2 = {'id': '2026-06-04', 'date': '2026-06-04'}
    hist = [(r2, [ch(label='Bounty', old_s='1000', new_s='800', path='m_flBounty'),
                  ch(label='Radius', op='remove', old_s='3m', new_s='', path='m_flRadius'),
                  ch(label='Enabled', old_s='no', new_s='yes', path='m_bEnabled'),
                  ch(label='Secret', old_s='1', new_s='2', status='unreleased', path='m_flSecret')]),
            (r1, [ch(label='Bounty', old_s='900', new_s='1000', path='m_flBounty'),
                  ch(label='Radius', old_s='2m', new_s='3m', path='m_flRadius'),
                  ch(label='Delay', old_s='5s', new_s='6s', path='m_flDelay')])]
    assert entry_values(hist) == [('Bounty', '800', '2026-06-04'), ('Delay', '6s', '2026-03-01')]
    # a newer move that is no number (a reworked list) leaves no stale number behind
    later = ({'id': '2026-09-01', 'date': '2026-09-01'}, [ch(label='Delay', op='rework', old_s='6s', new_s='A, B')])
    assert [v[0] for v in entry_values(hist + [later])] == ['Bounty']


def test_an_event_reads_its_dates_from_the_games_definition():
    from pipeline.events import parse
    text = ('{ generic_data_type = "CCitadelEventDefinition"\n EVENT_ID_HALLOWEEN_2026 = {\n m_bMustBeOwned = false\n'
            ' m_rtEventStartTimeDev = 1792102156\n m_rtEventStartTime = 1793376000\n m_rtEventEndTime = "none"\n } }')
    assert parse(text) == [{'id': 'EVENT_ID_HALLOWEEN_2026', 'name': 'Halloween 2026', 'start': '2026-10-30 16:00',
                            'test_start': '2026-10-15 22:09', 'end': None, 'must_be_owned': False}]


def test_the_seasonal_events_page_has_the_events_dates(monkeypatch):
    from builders import game_now
    monkeypatch.setattr(game_now, 'load_json', lambda rel: [{
        'id': 'E', 'name': 'Halloween 2026', 'start': '2026-10-30 16:00', 'test_start': None, 'end': None,
        'must_be_owned': False}])
    html = game_now.now_block('events', {}, {}, {})
    assert 'Halloween 2026' in html and '2026-10-30 16:00 UTC' in html and 'not set in the files' in html
    assert 'Halloween 2026' not in game_now.now_block('urn', {}, {}, {})


def test_an_entry_that_never_moved_shows_the_numbers_it_came_with(monkeypatch):
    """Halloween's Candy Cauldron read only "Added to the game files" (owner 2026-11-01): a patch folds a new entry into
    that row, the build record keeps its numbers."""
    from builders import game_now
    key = 'misc.vdata:cauldron'
    row = {'id': '2026-10-30', 'date': '2026-10-30'}
    came = [ch(op='add', cat='balance', label=lbl, old_s='', new_s=v, path=p) for lbl, v, p in (
        ('Buff Duration', '160s', 'm_Buff{x}.m_flDuration'), ('Respawn Time', '40s', 'm_flRespawnTime'),
        ('Model Scale', '1', 'm_flModelScale'), ('Channel Move Speed', '-1', 'm_x'),
        ('Candy Drops citadel_x', '1', 'm_map.citadel_x'))]
    came.append(ch(op='add', cat='mechanic', label='Heavy Melee Only', old_s='', new_s='yes', path='m_b'))
    rec = {'entities': [{'file': 'misc.vdata', 'id': 'cauldron', 'changes': came}]}
    monkeypatch.setattr(game_now.archive, 'patch', lambda pid: {'builds': [{'file': 'b.json.gz'}]})
    monkeypatch.setattr(game_now, '_record', lambda file: rec)
    added = (row, [ch(op='add', path='@add', label='Added to the game files', old_s='', new_s='')])
    assert game_now.added_values(key, [added]) == [('Respawn Time', '40s', '2026-10-30'),
                                                   ('Buff Duration', '160s', '2026-10-30')]
    # one that moved since shows its moves, not the numbers it came with
    moved = ({'id': '2026-11-01', 'date': '2026-11-01'}, [ch(label='Respawn Time', old_s='40s', new_s='30s')])
    assert game_now.added_values(key, [moved, added]) == []
    assert [p[1][0][1] for p in game_now.entry_panels([[(key, 'Cauldron', '')]], {key: [added]}, {})] == ['40s']


def test_entries_with_the_same_numbers_share_one_panel_whenever_they_moved():
    from builders.game_now import entry_panels
    r1, r2 = {'id': '2026-03-01', 'date': '2026-03-01'}, {'id': '2026-06-04', 'date': '2026-06-04'}
    hist = {'misc.vdata:a': [(r1, [ch(label='Respawn Time', old_s='120s', new_s='180s')])],
            'misc.vdata:b': [(r2, [ch(label='Respawn Time', old_s='150s', new_s='180s')])],
            'misc.vdata:c': [(r2, [ch(label='Respawn Time', old_s='150s', new_s='90s')])]}
    got = entry_panels([[('misc.vdata:a', 'Crate', ''), ('misc.vdata:b', 'Barrel', ''),
                         ('misc.vdata:c', 'Vase', '')]], hist, {})
    assert [names for names, _ in got] == [['Crate', 'Barrel'], ['Vase']]


def test_a_system_opens_on_its_values_today(monkeypatch):
    """The system page's "now" block (builders/game_now.py), open above its history like a unit's "Current stats":
    its entries' numbers (entries with the same numbers in one panel) and every console variable it reads with its
    value today in the game's unit and its history on hover."""
    import builders.game_systems as gs
    from builders.game_now import convar_block, now_block
    from builders.game_pages import collect, system_page
    from builders.game_rules import convar_parts, ledger, rules_rows
    monkeypatch.setattr(gs, 'convar_start', lambda: 6395)
    raw = [({'id': '2026-03-10', 'date': '2026-03-10'},
            [cv('citadel_koth_warning_time', op='add', new='25', build=6395),
             cv('citadel_koth_capture_radius', op='add', new='393.7', build=6395),
             cv('citadel_hud_scale', op='add', new='1', build=6395, flags='clientdll')]),
           ({'id': '2026-06-04', 'date': '2026-06-04'}, [cv('citadel_koth_warning_time', old='25', new='20')])]
    cvs = convar_parts(ledger(raw))
    assert set(cvs) == {'urn'} and [n for n, _ in cvs['urn']['rift']] == ['citadel_koth_capture_radius',
                                                                          'citadel_koth_warning_time']
    assert [n for n, _ in rules_rows(raw)['urn']] == [n for n, _ in cvs['urn']['rift']]     # the rules table's rows
    entries, hist = collect(_game_by_ent(), {})
    block = now_block('urn', entries['urn'], hist, {}) + convar_block('urn', cvs['urn'])
    text = re.sub(r'<[^>]+>', ' ', block)
    assert 'Soul Urn delivery' in text and re.search(r'Bounty\s+800', text)
    # (a long name breaks after its underscores: common.wbr_ids)
    assert re.search(r'citadel_koth_capture_radius\s*</code>', block.replace('<wbr>', '')) and '10m' in text and '20s' in text
    # (a step the patch notes left out carries the eye: a sixth element 1, builders/stat_eyes.py)
    assert re.search(r'data-hist=.*?\[6601,"2026-06-04",25,20(?:,null,1)?\]', block)
    page = system_page('urn', entries['urn'], hist, {}, {}, cvs['urn'])
    # the entries' numbers beside the history, the variables a tab of their own (owner 2026-12-23)
    assert page.index('<h2>Now</h2>') < page.index('id="history"') < page.index('id="t-convars"')
    assert 'koth_' in page.replace('<wbr>', '').split('id="t-convars"')[1]
    # an entry removed from the game shows no numbers of today
    gone = now_block('urn', entries['urn'], hist, {'misc.vdata:citadel_idol_cashin': {'alive': False}})
    assert gone == ''
    # twelve breakables with one edit: one panel naming them (the merged label of the history)
    crates = now_block('breakables', entries['breakables'], hist, {})
    assert crates.count('class="stat-panel') == 1 and 'Primary Drop Chance' in crates


def test_the_index_rules_and_matrix_are_the_sections_three_tabs():
    from builders.common import NAV, SECTION_TABS
    from builders.game_pages import collect, index_page
    assert ('game', 'Game', 'game/index.html') in NAV
    assert [t[0] for t in SECTION_TABS['game']] == ['index', 'stats', 'changes']
    entries, hist = collect(_game_by_ent(), {})
    html = index_page(entries, hist)
    assert 'href="urn.html"' in html and 'Urn &amp; Unstable Rift' in html
    # dates are never in the pixel fonts: the card's date sits in its own span
    assert re.search(r'class="d">last 2026-06-04<', html)


def test_the_old_shared_page_points_to_movement_and_combat():
    from builders import shared_page
    html = shared_page.redirect()
    assert 'data-redirect="../game/combat.html"' in html
    # the Heroes index only picks heroes: its button to this page went (owner 2026-12-23)
    assert not hasattr(shared_page, 'index_link')


# ---- the home page and the search ------------------------------------------------------------------------------

def _patch(entities, convars=()):
    return {'id': ROW['id'], 'title': ROW['title'], 'date': ROW['date'], 'entities': entities,
            'extras': {'convars': list(convars)}}


def test_an_update_that_only_changed_the_game_is_in_the_feed(monkeypatch):
    """06-04 (the Soul Urn rework) was skipped: no hero, item or unit icon."""
    from builders import home_page
    import builders.game_systems as gs
    monkeypatch.setattr(gs, 'convar_start', lambda: 6395)
    p = _patch([{'key': 'misc.vdata:citadel_idol_cashin', 'file': 'misc.vdata', 'id': 'citadel_idol_cashin',
                 'kind': 'global', 'name': 'citadel_idol_cashin',
                 'changes': [ch(path='m_flBounty', old_s='1000', new_s='800', key='misc.vdata:citadel_idol_cashin:b')]}],
               [cv('citadel_player_spawn_time_max_ramp_1', old='35', new='38')])
    feed = home_page.update_feed(p)
    assert set(feed) == {'game'} and set(feed['game']) == {'game:urn', 'game:respawn'}
    assert feed['game']['game:urn']['rows'][0][0] == 'Soul Urn delivery'
    html = home_page._chip('game:urn', feed['game']['game:urn'], ROW['id'], {}, k=0)
    assert 'href="game/urn.html#p-2026-06-04"' in html and 'Urn &amp; Unstable Rift' in html


def test_search_finds_the_systems_and_their_named_entries():
    from builders.game_pages import collect, search_rows
    entries, _ = collect(_game_by_ent(), {})
    rows = search_rows(entries)
    assert ['Urn & Unstable Rift', 'game/urn.html', 'Game'] == rows[[r[0] for r in rows].index('Urn & Unstable Rift')][:3]
    assert ['Soul Urn delivery', 'game/urn.html#ab-citadel_idol_cashin', 'Urn & Unstable Rift · Game'] in \
        [r[:3] for r in rows]


def test_search_skips_an_entry_whose_history_shows_nothing():
    """Review 2026-10-05: 22 search links (game/other.html#ab-modifier_pause_unpause …) opened a system page
    filtered to an entry with no row a player reads (only technical ones): the history emptied."""
    from builders.game_pages import collect, search_rows
    by_ent = _game_by_ent()
    by_ent['misc.vdata:citadel_idol_cashin'][0][1][0]['new_s'] = '1000'       # "1000 → 1000": nothing to read
    entries, hist = collect(by_ent, {})
    assert 'game/urn.html#ab-citadel_idol_cashin' in [r[1] for r in search_rows(entries)]
    assert 'game/urn.html#ab-citadel_idol_cashin' not in [r[1] for r in search_rows(entries, hist)]


# ---- the archive's console variables -----------------------------------------------------------------------------

def test_the_archive_lists_every_console_variable_or_says_how_many_more():
    from builders.patches_pages import _extras_parts
    p = {'builds': [{'build': 6711, 'file': '6711_x.json.gz'}],
         'extras': {'convars': [cv('citadel_a', old='1', new='2')], 'convars_total': 3}}
    [(key, label, n, html)] = [x for x in _extras_parts(p, '../') if x[0] == 'console']
    assert n == 3 and '+2 more on the build pages' in html and 'builds/6711.html' in html
    whole = {'builds': [], 'extras': {'convars': [cv('citadel_a', old='1', new='2')], 'convars_total': 1}}
    assert 'more on the build pages' not in [x for x in _extras_parts(whole, '../') if x[0] == 'console'][0][3]


def test_slim_extras_keeps_every_console_variable_noted_first():
    from pipeline.match import slim_extras
    extras = {'loc': [], 'assets': [], 'convars': [cv(f'citadel_{i}', op='add', new='1', build=6711) for i in range(350)]
              + [cv('citadel_noted', old='1', new='2', build=6712, status='documented')]}
    out = slim_extras(extras, {})
    assert len(out['convars']) == out['convars_total'] == 351 and out['convars'][0]['name'] == 'citadel_noted'


# ---- name and description changes --------------------------------------------------------------------------------

CAT = {'abilities.vdata:ability_sleep_dagger': {'file': 'abilities.vdata', 'id': 'ability_sleep_dagger'},
       'abilities.vdata:upgrade_self_bubble': {'file': 'abilities.vdata', 'id': 'upgrade_self_bubble'},
       'heroes.vdata:hero_slork': {'file': 'heroes.vdata', 'id': 'hero_slork'}}


def test_a_localization_key_names_its_entity_and_part():
    from pipeline.entity_texts import key_part
    ids = {e['id']: k for k, e in CAT.items()}
    assert key_part('ability_sleep_dagger', ids) == ('abilities.vdata:ability_sleep_dagger', 'name')
    assert key_part('ability_sleep_dagger_desc', ids) == ('abilities.vdata:ability_sleep_dagger', 'desc')
    assert key_part('ability_sleep_dagger_t2_desc', ids) == ('abilities.vdata:ability_sleep_dagger', 't2')
    assert key_part('Upgrade_Self_Bubble', ids) == ('abilities.vdata:upgrade_self_bubble', 'name')
    assert key_part('hero_slork', ids) == ('heroes.vdata:hero_slork', 'name')
    assert key_part('ability_sleep_dagger_t1', ids) is None              # a tier's label, not its text
    assert key_part('hero_slork_desc', ids) is None and key_part('ability_sleep_dagger_quip', ids) is None


def test_a_windows_text_change_is_its_first_old_and_last_new_words():
    from pipeline.entity_texts import entity_texts
    loc = [{'key': 'upgrade_self_bubble', 'old': 'Shifting Shroud', 'new': 'Veil', 'build': 1},
           {'key': 'upgrade_self_bubble', 'old': 'Veil', 'new': 'Ethereal Shift', 'build': 2},
           {'key': 'ability_sleep_dagger_desc', 'old': 'Throw a <span class="highlight">dagger</span>',
            'new': 'Throw a <span class="x">dagger</span>', 'build': 1},           # markup only: nothing to read
           {'key': 'ability_sleep_dagger_t3_desc', 'old': '', 'new': '+1 Charge', 'build': 1},   # came with nothing
           {'key': 'hero_slork', 'old': 'Slork', 'new': 'Fathom', 'build': 2}]
    got = {(t['ent'], t['part']): t for t in entity_texts(loc, CAT)}
    assert set(got) == {('abilities.vdata:upgrade_self_bubble', 'name'), ('heroes.vdata:hero_slork', 'name')}
    bubble = got[('abilities.vdata:upgrade_self_bubble', 'name')]
    assert (bubble['old'], bubble['new'], bubble['builds']) == ('Shifting Shroud', 'Ethereal Shift', [1, 2])


def test_a_text_change_carries_the_values_of_the_builds_around_its_window():
    """Review 2026-10-05: ~550 description rows read "[Sleep Duration]". The pipeline keeps, for each side, the values
    the game filled into it: the old text's at the window's start, the new text's at its end — only the tokens the side
    uses, looked up without case; a token neither build knows stays out; the hero's name and key bindings are no
    value; a row without tokens is left as it is."""
    from pipeline.entity_texts import needed, value_tokens, with_values
    key = 'abilities.vdata:ability_sleep_dagger'
    rows = [{'ent': key, 'part': 't2', 'old': '{s:AbilityCooldown}s Cooldown {s:hero_name}',
             'new': '+{s:sleepduration}s Sleep Duration, {s:Gone}', 'builds': [6642]},
            {'ent': key, 'part': 'name', 'old': 'Sleep Dagger', 'new': 'Dream Dagger', 'builds': [6642]}]
    before = {key: {'t2': {'AbilityCooldown': '-4', 'SleepDuration': '0.25', 'hero_name': 'Haze'}}}
    after = {key: {'t2': {'AbilityCooldown': '-3', 'SleepDuration': '0.5'}}}
    assert value_tokens(rows[0]['old']) == ['AbilityCooldown'] and needed(rows) == {key}
    assert value_tokens('Hold [{s:ability_key}] or {s:iv_attack2} for {s:Damage} {s:Damage}') == ['Damage']
    got = with_values(rows, before, after)
    assert got[0]['vals'] == {'old': {'AbilityCooldown': '-4'}, 'new': {'sleepduration': '0.5'}}
    assert got[1] is rows[1] and 'vals' not in rows[0]               # the input rows are not changed
    # a build that is not known (the window starts the tracking): that side has no values
    assert with_values(rows, None, after)[0]['vals'] == {'new': {'sleepduration': '0.5'}}


def test_a_windows_states_are_the_builds_before_and_after_it(monkeypatch):
    from pipeline import match, match_passes, match_window
    from pipeline.patches import Patch
    recs = {'a.json.gz': {'commit': 'c1', 'prev_commit': 'c0'}, 'b.json.gz': {'commit': 'c2', 'prev_commit': 'c1'}}
    monkeypatch.setattr(match_window, 'load_record', lambda f: recs[f])
    p = Patch('2026-07-28', 'x', '2026-07-28', None, [{'file': 'a.json.gz'}, {'file': 'b.json.gz'}])
    assert match.window_states(p) == ('c0', 'c2')

    def never():
        raise AssertionError('no text holds a value: the builds are not read')
    name = {'ent': 'k', 'part': 'name', 'old': 'A', 'new': 'B'}
    assert match.texts_with_values([name], never) == [name]
    # the old side is read at the build before the window, the new side at its last build; only abilities.vdata
    blobs = {'c0': 'b0', 'c2': 'b2'}
    files = {'b0': {'ability_x': {'m_mapAbilityProperties': {'AbilityCooldown': {'m_strValue': '30'}}}},
             'b2': {'ability_x': {'m_mapAbilityProperties': {'AbilityCooldown': {'m_strValue': '28'}}}}}
    monkeypatch.setattr(match.tracker, 'blob_id', lambda commit, path: blobs.get(commit))
    monkeypatch.setattr(match_passes, '_abilities_blob', lambda blob: files[blob])
    monkeypatch.setattr(match.loc, 'tokens', lambda commit: {})
    rows = [{'ent': 'abilities.vdata:ability_x', 'part': 'desc', 'old': 'Every {s:AbilityCooldown}s',
             'new': 'Each {s:AbilityCooldown}s'},
            {'ent': 'heroes.vdata:ability_x', 'part': 'desc', 'old': '{s:AbilityCooldown}', 'new': '{s:X}'}]
    got = match.texts_with_values(rows, lambda: match.window_states(p))
    assert got[0]['vals'] == {'old': {'AbilityCooldown': '30'}, 'new': {'AbilityCooldown': '28'}}
    assert 'vals' not in got[1]
    assert match.text_state(None, {'abilities.vdata:ability_x'}) is None
    # a text whose entity a release in the gap also changed reads its own builds (c0 -> c1), not the window's end:
    # the release's 28 is not this text's (2026-11-15)
    blobs['c1'] = 'b1'
    files['b1'] = {'ability_x': {'m_mapAbilityProperties': {'AbilityCooldown': {'m_strValue': '25'}}}}
    got = match.texts_with_values(rows, lambda: match.window_states(p),
                                  lambda: (lambda row: ('c0', 'c1') if row['ent'].startswith('abilities') else None))
    assert got[0]['vals'] == {'old': {'AbilityCooldown': '30'}, 'new': {'AbilityCooldown': '25'}}
    assert 'vals' not in got[1]


def test_text_changes_are_rows_of_the_entity_never_counted():
    from builders.history_view import history_table
    from builders.text_rows import TEXT_PREFIX
    key = 'abilities.vdata:ability_sleep_dagger'
    by_ent = {key: [(ROW, [ch(key=f'{key}:cd')])],
              TEXT_PREFIX + key: [(ROW, [{'ent': key, 'part': 'name', 'old': 'Sleep Dagger', 'new': 'Dream Dagger'},
                                         {'ent': key, 'part': 't2', 'old': '+2s Sleep Duration',
                                          'new': '-4s Cooldown'}])]}
    html = history_table([('heroes.vdata:hero_x', 'Base stats', None), (key, 'Sleep Dagger', None)], [], by_ent, {}, '../')
    assert 'st-text' in html and 'Dream Dagger' in html and 'T2 description changed' in html
    assert '<del>+2s Sleep Duration</del>' in html and '<ins>-4s Cooldown</ins>' in html
    # the band counts its one change, not the texts
    banner = html[html.index('<summary class="banner'):html.index('</summary>')]
    assert re.findall(r'class="pip [^"]+"[^>]*>.*?(\d+)</span>', banner) == ['1']


def test_a_renamed_hero_says_its_old_names():
    from builders.text_rows import TEXT_PREFIX, former_names
    by_ent = {TEXT_PREFIX + 'heroes.vdata:hero_slork': [(ROW, [{'part': 'name', 'old': 'Slork', 'new': 'Fathom'}])]}
    assert former_names(by_ent, 'heroes.vdata:hero_slork', 'Fathom') == ['Slork']


# ---- on the real data: every gameplay row lands on a page ---------------------------------------------------------

def _regenerated() -> bool:
    from builders.common import load_json
    p = load_json('patches/2026-09-29.json.gz')
    return 'texts' in p.get('extras', {}) and any(e.get('target_keys') for e in p['entities'] if e['id'] == '@shared')


needs_data = pytest.mark.skipif(not _regenerated(), reason='data/patches predates texts / target_keys: regenerate')


@needs_data
def test_every_gameplay_row_lands_on_a_hero_item_unit_or_game_page():
    """Except a template's change one of its heirs shows (the heir's page has it) and work on a hero in development
    whose page waits (behind "Before release"); scenery (classify.decor_entity) and the designers' test objects
    (game_systems.is_dev) are no gameplay."""
    from builders.cards import player_facing
    from builders.common import load_json
    from builders.entities_pages import _history, changed, page_entities, page_keys
    from builders.game_pages import _heir_sigs, collect
    from builders.game_systems import heir_sig, is_decor, is_dev, is_template
    from builders.shared_rows import entities as spread_all, is_every
    ents = {f"{e['file']}:{e['id']}": e for e in load_json('entities.json')['entities']}
    by_ent, _ = _history()
    trow = {r['id']: r for r in load_json('tables/heroes.json')['heroes']}
    pages = page_keys(ents, *page_entities(ents, changed(by_ent), trow))
    entries, hist = collect(by_ent, ents, pages)
    in_game = {k for parts in entries.values() for got in parts.values() for k, _, _ in got}
    sigs = _heir_sigs(by_ent, ents)
    lost = []
    for row in load_json('patches/index.json'):
        p = load_json(f'patches/{row["id"]}.json.gz')
        for e in spread_all(p['entities']):
            info = {**e, **ents.get(e['key'], {})}
            rows = player_facing([c for c in e['changes'] if c['cat'] in ('balance', 'mechanic', 'availability')])
            if not rows or e['key'] in pages or is_decor(info) or is_dev(info):
                continue
            for c in rows:
                if c.get('status') == 'unreleased' or is_every(c):
                    continue                  # a rule for all is its part's own group ('game:…:all')
                sig = heir_sig(e['file'], c)          # game_systems' one rule (its own coming and going: None)
                if is_template(info) and sig in sigs.get((e['file'], row['id']), ()):
                    continue                  # a template's change an heir shows (the heir's page)
                if e['key'] not in in_game:
                    lost.append((row['id'], e['key'], c.get('label')))
    assert not lost, lost[:20]


@needs_data
def test_every_announced_console_variable_is_on_a_game_page():
    """Valve's own numbers ("Respawn Time at 20 minutes increased from 35s to 38s") never only in the archive."""
    from builders.common import load_json
    from builders.game_systems import _hide, convar_place
    missed = []
    for row in load_json('patches/index.json'):
        for x in load_json(f'patches/{row["id"]}.json.gz').get('extras', {}).get('convars', []):
            # (a variable the Game section leaves to the archive by its rule — client only, bots, display — may be
            # what a line announces: the sandbox drills and the Rejuvenator label of 2026-11-26)
            archive_only = 'gamedll' not in str(x.get('flags') or '').split() or _hide().search(x['name'])
            if x.get('status') in ('documented', 'described') and not archive_only and not convar_place(x):
                missed.append((row['id'], x['name']))
    assert not missed, missed


@needs_data
def test_the_soul_urn_rework_of_2026_06_04_is_on_its_page_and_the_feed():
    from builders import home_page
    from builders.common import load_json
    feed = home_page.update_feed(load_json('patches/2026-06-04.json.gz'))
    assert 'game:urn' in feed.get('game', {})


@needs_data
def test_a_game_system_counts_one_edit_once_in_the_matrix_and_on_the_home_icon():
    """Review 2026-10-05: Breakables 2026-09-29 read 138 in the change matrix (one edit over 15 crates counted 15
    times), 52 on its band, 50 on the home icon; the level curve 38 / 34 (a whole level added is one change)."""
    from builders import archive
    from builders.dynamics_page import _collect
    from builders.home_page import update_feed
    cells = _collect()['cells']
    off = []
    for pid in [r['id'] for r in archive.by_date()][-25:]:
        feed = update_feed(archive.patch(pid)).get('game', {})
        for key, per in cells.items():
            if key.startswith('game:') and pid in per and key in feed and sum(per[pid].values()) != feed[key]['n']:
                off.append((key, pid, sum(per[pid].values()), feed[key]['n']))
    assert not off, off


def test_every_zipline_modifier_is_a_combat_rule():
    """2026-10-06: 'modifier_zipline_' followed by '#' matched only an id that ended there, so the Zip Line speed
    bonus (modifier_zipline_speed_player_generator_kill) fell to Other and its note line stayed unmatched."""
    from pipeline import game_map
    assert game_map.place('modifiers.vdata:modifier_zipline_speed_player_generator_kill#') == ('combat', 'rules')


def test_a_ranked_seasons_fields_have_names_and_no_seconds():
    from pipeline.semantics import describe
    d = describe('m_unBaseWinLossPointGrant', {}, 'season_2')
    assert d['label'] == 'Rank Points per Match' and not d.get('unit')
    assert not describe('m_vecIntervals[0].m_unInterval', {}, 'season_2').get('unit')
    assert describe('m_vecRankInfo{1}.m_nBadgeShields', {}, 'season_2')['label'] == 'Badge Shields (rank band 1)'


def test_a_period_and_its_pulses_are_one_plain_row():
    """Build 6698: souls ticks period 3s -> 2s and pulses per period 3 -> 2 read as two income changes (todo
    2026-10-17, done 2026-11-15); a lone period change stays its own row."""
    from builders.game_systems import convar_changes
    flags = 'developmentonly gamedll'
    rows = [{'name': 'citadel_tick_gold_period_duration_s', 'op': 'change', 'old': '3', 'new': '2', 'build': 6698,
             'flags': flags},
            {'name': 'citadel_tick_gold_pulse_per_period', 'op': 'change', 'old': '3', 'new': '2', 'build': 6698,
             'flags': flags}]
    got = convar_changes(rows, None)
    assert len(got) == 1
    assert (got[0]['old_s'], got[0]['new_s'], got[0]['dir']) == ('3 pulses every 3s', '2 pulses every 2s', 'changed')
    alone = convar_changes(rows[:1], None)
    assert len(alone) == 1 and alone[0]['label'] == 'citadel_tick_gold_period_duration_s'


def test_ranked_current_values_list_numbers_that_never_moved(monkeypatch):
    """Season 1's Current values had no "Wins to Play Ranked 60": copied from default_ranked when the file came, it
    never moved, so no history row held it (todo 2026-11-13, done 2026-11-15)."""
    from builders import game_now
    from pipeline.now_entries import entry_rows
    season = {'m_eRankedType': 'k_eCitadelRankedType_Normal', 'm_unMinWins': 60, 'm_vecValidPartySizes': [1, 2],
              '_multibase': ['default_ranked'], 'm_strSeasonLocName': '#Citadel_RankedSeasonName_BetaSeason1',
              'm_unBaseWinLossPointGrant': 300}
    rows = entry_rows('season_1', season, {})
    assert ['Wins to Play Ranked', '60'] in rows and ['Party Sizes', '1, 2'] in rows
    assert not any('Loc' in label or 'Multibase' in label or 'Ranked Type' in label for label, _ in rows)
    monkeypatch.setattr(game_now, '_snapshot', lambda: {'ranked_seasons.vdata:season_1': rows})
    moved = [({'date': '2026-11-05'}, [ch(label='Rank Points per Match', old_s='250', new_s='300', op='change')])]
    got = game_now.snapshot_values('ranked_seasons.vdata:season_1', moved)
    assert ('Wins to Play Ranked', '60', '') in got
    assert game_now.snapshot_values('misc.vdata:x', moved) == []
