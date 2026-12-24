"""The site's sentences and the facts they stand on (builders/mechanics.py). None of these tests reads whether a fact holds
today: a base that went stale takes sentences off the site, it must not stop the site from being built."""
import json

import pytest

from builders import mechanics
from builders.stat_heads import HEADS, described
from tools import import_mechanics

A, B = 'a' * 12, 'b' * 12


@pytest.fixture
def lists(monkeypatch):
    """Sets (the base's facts, the prints accepted here) for one test."""
    def put(listed, seen):
        mechanics.holds.cache_clear()
        monkeypatch.setattr(mechanics, '_lists', lambda: (listed, seen))
    yield put
    mechanics.holds.cache_clear()


def test_a_sentence_goes_when_its_fact_is_stale_rewritten_gone_or_unread(lists, capsys):
    ref = HEADS['falloff_start'].facts
    col = {'key': 'falloff_start', 'label': 'Falloff'}
    for listed, seen, why in (({ref: ['stale', A]}, {ref: A}, 'went stale'), ({ref: ['ok', B]}, {ref: A}, 'was rewritten'),
                              ({}, {ref: A}, 'is not in the base'), ({ref: ['ok', A]}, {}, 'was never checked')):
        lists(listed, seen)
        got = described(col, {})
        assert got['what'] == '' and got['short'] == 'Falloff' and got['field'] is not None
        assert why in capsys.readouterr().out
    lists({ref: ['ok', A]}, {ref: A})
    assert described(col, {})['what'] == HEADS['falloff_start'].what and capsys.readouterr().out == ''


def test_a_value_note_goes_with_its_fact(lists):
    from builders import value_notes
    note = value_notes.load()[('npc_boss_tier2', 'melee')]
    lists({r: ['stale', A] for r in mechanics.refs(note['facts'])}, {r: A for r in mechanics.refs(note['facts'])})
    assert value_notes.note_parts('npc_boss_tier2', 'melee', 300.0) == ('', '')


def test_a_sentence_without_facts_is_never_in_doubt(lists):
    lists({}, {})
    assert mechanics.holds('', 'x')


def test_every_fact_the_site_names_was_read_and_nothing_else_is_kept():
    listed = mechanics.checked_list(json.loads(mechanics.LIST.read_text(encoding='utf-8')))['facts']
    seen = json.loads(mechanics.SEEN.read_text(encoding='utf-8'))['facts']
    assert set(mechanics.used()) == set(seen)
    assert set(seen) <= set(listed)


def test_formulas_name_places_that_exist():
    for where in mechanics.FORMULAS:
        path, name = where.split(' ', 1)
        text = (mechanics.DATA.parent / path).read_text(encoding='utf-8')
        assert path.startswith('builders/') or f'def {name}(' in text


@pytest.mark.parametrize('text', ['weapon_damage', 'weapon_damage 3', 'weapon_damage F3, F4', 'F3'])
def test_a_list_of_facts_with_a_typo_is_an_error(text):
    with pytest.raises(ValueError):
        mechanics.refs(text)


@pytest.mark.parametrize('data', [
    {}, {'build': '1', 'facts': {}}, {'build': '1', 'facts': {'a F1': ['ok', A]}, 'proof': 'F:0x10'},
    {'build': '1', 'facts': {'a F1': ['ok', 'F:0x123456']}}, {'build': '1', 'facts': {'a F1': ['ok', A, 'server.dll']}},
    {'build': '1', 'facts': {'a F1': ['maybe', A]}}])
def test_a_list_that_is_empty_or_says_more_than_names_is_refused(data):
    with pytest.raises(ValueError):
        mechanics.checked_list(data)


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.setattr(mechanics, 'LIST', tmp_path / 'list.json')
    monkeypatch.setattr(mechanics, 'SEEN', tmp_path / 'seen.json')
    monkeypatch.setattr(mechanics, 'used', lambda: {'a F1': ['here']})
    mechanics.SEEN.write_text(json.dumps({'_why': 'w', 'facts': {'a F1': A, 'b F9': A}}), encoding='utf-8')

    def give(*rows):
        src = tmp_path / 'in.json'
        src.write_text(json.dumps({'build': '7', 'facts': dict(rows)}), encoding='utf-8')
        return str(src)
    return give


def test_import_says_what_must_be_read_and_accept_settles_it(files, capsys):
    assert import_mechanics.main([files(('a F1', ['ok', B]))]) == 0
    assert '1 to read again' in capsys.readouterr().out
    assert json.loads(mechanics.SEEN.read_text(encoding='utf-8')) == {'_why': 'w', 'facts': {'a F1': A}}
    assert import_mechanics.main(['--accept', 'a F1']) == 0
    assert json.loads(mechanics.SEEN.read_text(encoding='utf-8'))['facts'] == {'a F1': B}
    assert '0 to read again' in capsys.readouterr().out


def test_a_stale_fact_cannot_be_accepted_and_a_bad_list_changes_nothing(files):
    import_mechanics.main([files(('a F1', ['stale', B]))])
    before = mechanics.LIST.read_text(encoding='utf-8'), mechanics.SEEN.read_text(encoding='utf-8')
    with pytest.raises(SystemExit):
        import_mechanics.main(['--accept', 'a F1'])
    with pytest.raises(ValueError):
        import_mechanics.main([files()])
    assert before == (mechanics.LIST.read_text(encoding='utf-8'), mechanics.SEEN.read_text(encoding='utf-8'))
