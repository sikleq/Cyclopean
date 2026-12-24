"""Icons beside values the game does not take as the files have them (builders/value_notes.py)."""
import json

import pytest

from builders import value_notes
from builders.common import load_json
from builders.pixel_icons import INFO_ART, note_mask
from tests.helpers import site_css


@pytest.fixture(autouse=True)
def _facts_hold(monkeypatch):
    """These tests are about the notes; what a stale fact does is tests/test_mechanics.py."""
    monkeypatch.setattr(value_notes.mechanics, 'holds', lambda *_a: True)


def test_a_noted_value_keeps_the_files_number_and_gets_an_icon():
    from builders.tables_pages import render_table
    col = {'key': 'range', 'label': 'Range (m)', 'group': 'Attack', 'pol': 0, 'digits': 1}
    row = {'id': 'npc_boss_tier1', 'name': 'Guardian', 'values': {'range': 50.8}, 'history': {}}
    html = render_table([col], [row], lambda r: '<td></td>', 'Unit')
    assert 'data-sort="50.8"' in html and '>50.8<span class="val-note info"' in html and '25.4 m' in html


def test_an_unused_value_is_dimmed():
    assert value_notes.note_parts('npc_boss_tier2', 'melee', 300.0)[0] == 'unread'
    cls, html = value_notes.note_parts('convar', 'citadel_trooper_siege_instant_gold_ratio', '0.5')
    assert cls == 'unread' and 'val-note off' in html


def test_a_moved_number_drops_the_icon_and_warns(capsys):
    assert value_notes.note_parts('npc_boss_tier1', 'range', 40.0) == ('', '')
    assert 'npc_boss_tier1 range is 40.0' in capsys.readouterr().out


def test_a_note_without_its_proof_is_an_error(tmp_path):
    p = tmp_path / 'n.json'
    p.write_text(json.dumps({'notes': [{'of': ['x'], 'key': 'k', 'value': 1, 'mark': 'info', 'text': 't'}]}), 'utf-8')
    with pytest.raises(ValueError, match='proof'):
        value_notes.load(p)


def test_every_noted_unit_and_column_exists():
    t = load_json('tables/units.json')
    units, cols = {u['id'] for u in t['units']}, {c['key'] for c in t['columns']}
    for owner, key in value_notes.load():
        assert owner == value_notes.CONVAR or (owner in units and key in cols), (owner, key)


def test_the_icons_in_the_stylesheet_are_the_drawn_ones():
    assert len(INFO_ART) == 10 and all(len(r) == 10 for r in INFO_ART)
    for mark in value_notes.MARKS:
        assert f'.val-note.{mark} {{ --vn: {note_mask(mark)}; }}' in site_css()
