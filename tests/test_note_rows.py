"""Valve's words on an entity's own page (builders/note_rows.py), found missing against deadlock.wiki on 2026-12-29."""
from builders.history_view import history_table
from builders.note_rows import about, mention, short_names, subject_key, told_by_rows
from tests.helpers import ch

ROW = {'id': 'p1', 'date': '2026-03-06', 'title': '03-06-2026 Update', 'url': 'u'}
FLIGHT = 'abilities.vdata:citadel_ability_hornet_leap'


def _line(text, status='described', changes=(), subject='Vindicta'):
    return {'text': text, 'status': status, 'subject': subject, 'changes': list(changes)}


def _hero(lines, rows):
    keys = [('heroes.vdata:h', 'Vindicta', None), (FLIGHT, 'Flight', None)]
    return history_table(keys, ['Vindicta'], {FLIGHT: [(ROW, rows)]}, {'vindicta': [(ROW, ln) for ln in lines]}, '../')


def test_a_line_in_words_stands_beside_the_field_it_was_tied_to():
    """Vindicta 2026-03-06 read "Interrupted by" and nowhere that Flight allows a parry."""
    states = ch(label='Air Drag', path='s', key=FLIGHT + ':s', old_s='1', new_s='2', status='described')
    html = _hero([_line('Vindicta: Flight now allows parry to be used', changes=[FLIGHT + ':s'])], [states])
    assert 'Now allows parry to be used' in html and 'Air Drag' in html
    assert html.count('data-ab="citadel_ability_hornet_leap"') == 1        # in Flight's own group


def test_a_line_whose_numbers_are_the_rows_is_not_said_twice():
    cd = ch(label='Cooldown', path='c', key=FLIGHT + ':c', old_s='28s', new_s='32s', status='described')
    assert 'raised' not in _hero([_line('Vindicta: Flight cooldown raised from 28s to 32s', changes=[FLIGHT + ':c'])], [cd])
    other = ch(label='Bounces', path='b', key='heroes.vdata:h:b', old_s='1', new_s='2', status='described')
    words = _line('Vindicta: Flight now pulls from a 2 deck stack', changes=[FLIGHT + ':c'])
    assert 'deck stack' in _hero([words], [cd, other])           # the 2 is another row's
    share = [{'old_s': '0.65', 'new_s': '0.75'}]
    assert told_by_rows('Seven: Incoming crit resistance reduced from -35% to -25%', share)
    assert told_by_rows('Ivy: Stone Form T2 changed from "+68 Damage" to "-25s Cooldown"', [])
    # the notes say +120, the files 108: the page gives both
    assert not told_by_rows('Bebop: Hyperbeam T2 increased from +90 to +120', [{'old_s': '90', 'new_s': '108'}])


def test_the_notes_doorman_is_the_doorman():
    assert subject_key('Doorman') == 'the doorman' and subject_key('Haze') == 'haze'
    assert short_names(['The Doorman']) == ['The Doorman', 'Doorman']
    keys = [('heroes.vdata:hero_doorman', 'The Doorman', None)]
    line = _line('Doorman: Fixed a bug that could allow you to bring the Urn through a doorway', 'fix', subject='Doorman')
    html = history_table(keys, ['The Doorman'], {}, {subject_key('Doorman'): [(ROW, line)]}, '../')
    assert 'Fixed a bug that could allow you' in html and 'Doorman: Fixed' not in html


def test_whom_a_line_without_a_name_is_about():
    assert about('Parrying a trooper now stuns the trooper') == ['Trooper']
    assert about('Shrines are now invulnerable until one pair of Base Guardians are destroyed') == ['Shrine']
    assert about('Guardians, Base Guardians and Shrines now have 10% Bullet Resistance') == ['Base Guardian', 'Guardian', 'Shrine']
    assert about('Medic Trooper heal increased from 12% missing hp to 13%') == ['Medic Trooper']
    assert about('Fixed Guardian trying to shoot people unsuccessfully behind cover') == ['Guardian']
    # the map, and a boss only named on the way
    assert about('Added intermediate cover in front of Amber Orange Guardian') == []
    assert about('Players can no longer Parry troopers') == []


def test_a_line_about_a_boss_stands_on_its_page_once():
    walker = 'npc_units.vdata:npc_boss_tier2'
    bounty = _line('Walker bounty reduced from 4000 to 3500', 'documented', ['generic_data.vdata:m_ObjectiveParams:m_nTier2GoldKill'], None)
    stomp = _line('Walker stomp radius reduced from 9m to 6m', 'documented', [walker + ':r'], None)
    dodge = _line('Walker stomp can no longer be dodged with double jump', changes=[walker + ':h'], subject=None)
    asks = {mention('Walker'): [(ROW, bounty), (ROW, stomp), (ROW, dodge)]}
    html = history_table([(walker, 'Walker', None)], ['Walker'], {}, asks, '../', line_names=False)
    assert 'an no longer be dodged' in html                      # in words: the row beside it says a height only
    assert '4000' in html and 'tomp radius' not in html          # the second one's row is the page's own
    # the Game page of the bounties has their rows already
    game = history_table([('game:souls', 'Souls', None)], ['Walker'], {}, asks, '../', line_names=False)
    assert '4000' not in game
