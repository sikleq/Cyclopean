"""The history of a card's number under the pointer (builders/value_steps.py; owner 2026-12-24)."""
import json
import re

from builders.value_steps import Steps, _parts, tier_html


def _change(path, label, old, new, d='buff', status='documented', build=10):
    return {'path': path, 'label': label, 'old_s': old, 'new_s': new, 'dir': d, 'status': status, 'builds': [build], 'op': 'change'}


COOL = 'm_mapAbilityProperties.AbilityCooldown.m_strValue'
MOVES = [({'id': 'b', 'date': '2026-02-01'}, [_change(COOL, 'Cooldown', '22s', '20s', status='hidden', build=20)]),
         ({'id': 'a', 'date': '2026-01-01'}, [_change(COOL, 'Cooldown', '25s', '22s'),
                                              _change('m_vec[1].x', 'T2: Slow Duration', '+1s', '+1.25s')])]


def _hist(attrs: str) -> list:
    return json.loads(re.search(r"data-hist='([^']*)'", attrs).group(1).replace('&quot;', '"'))


def test_a_number_shows_its_steps_oldest_first_with_the_eye():
    attrs = Steps(MOVES).prop('AbilityCooldown', 'Riposte · Cooldown')
    assert _hist(attrs) == [[10, '2026-01-01', 25.0, 22.0, 'buff', 0], [20, '2026-02-01', 22.0, 20.0, 'buff', 1]]
    assert 'data-unit="s"' in attrs and 'data-title="Riposte · Cooldown"' in attrs
    assert Steps(MOVES).prop('Damage', 'x') == '' == Steps(None).prop('Damage', 'x')


def test_steps_in_two_units_make_no_table():
    moves = [({'date': '2026-01-01'}, [_change(COOL, 'Cooldown', '20%', '0.3')])]
    assert Steps(moves).prop('AbilityCooldown', 'x') == ''


def test_a_tiers_moved_number_opens_and_the_text_stays():
    bonuses = [{'label': 'Damage', 'value': '+100'}, {'label': 'Slow Duration', 'value': '+1.25s'}]
    html = tier_html('+100 Damage\n+1.25s <Debuff>', 2, bonuses, Steps(MOVES), 'Riposte')
    assert re.sub(r'<[^>]+>', '', html) == '+100 Damage\n+1.25s &lt;Debuff&gt;'
    assert re.findall(r'<b [^>]*>([^<]*)</b>', html) == ['+1.25s']


def test_every_cards_number_is_where_its_history_ends():
    """The audit of 2026-12-24 as a guard: a card's value today = the last step of its field, 1758 numbers. A lost change, a
    wrong old value or a field tied to another breaks it."""
    from builders.common import load_json
    from builders.entities_pages import _history
    by_ent, _ = _history()
    alive = {e['id'] for e in load_json('entities.json')['entities'] if e.get('alive')}
    n, wrong = 0, []
    for aid, c in load_json('abilities.json')['abilities'].items():
        steps = Steps(by_ent.get(f'abilities.vdata:{aid}')) if aid in alive else None
        rows = c.get('header', []) + c.get('important', []) + c.get('basic', []) + [r for s in c.get('sections', []) for r in s.get('props', [])]
        for r in rows if steps else ():
            last, now = steps.last(r.get('prop') or ''), _parts(r['value'].split(' ')[0])
            if last is None or now is None:
                continue
            n += 1
            if abs(abs(now[0]) - abs(last)) > max(.006 * abs(now[0]), .0051):
                wrong.append((aid, r['prop'], r['value'], last))
    assert n > 1700 and wrong == []


def test_a_row_without_an_icon_of_its_own_takes_its_kinds():
    from builders.hero_page import kind_icon
    row = lambda label, **k: kind_icon({'label': label, 'css': None, **k})          # noqa: E731
    assert row('Invulnerability Duration') == 'duration' and row('Movement Slow') == 'slow' and row('Slow Duration') == 'duration'
    assert row('Bonus Damage') == 'damage' and row('Bonus Damage', scale=1.5) == 'tech_damage'
    assert row('Max Lunges') is None and kind_icon({'label': 'Damage', 'css': 'bullet_damage'}) == 'bullet_damage'
