"""A hero's Stats tab (builders/hero_stats.py, the mockup the owner approved on 2026-12-27): a row of squares a stat, today's
number first; a square's colour is the change that brought its number. Browser tests: `browser` (conftest.py)."""
from html import unescape
import json
import re

import pytest

from builders import archive, hero_stats
from builders.hero_stats import stats_tab, updates_of
from tests.helpers import open_inline

PATCHES = {b: {'id': pid, 'date': d} for b, pid, d in (
    (10, 'p-a', '2025-01-10'), (11, 'p-a', '2025-01-10'), (20, 'p-b', '2025-02-20'), (30, 'p-c', '2025-03-30'))}


@pytest.fixture
def patches(monkeypatch):
    monkeypatch.setattr(archive, 'patch_of_build', lambda: PATCHES)


def _said(steps, digits=0, pol=1):
    ups, first = updates_of(steps, digits, pol)
    return [(u.pid, u.old, u.new, u.side, u.hidden) for u in ups], first


def test_the_builds_of_a_patch_are_one_change(patches):
    steps = [[10, '2025-01-10', 500, 550, 'buff'], [11, '2025-01-12', 550, 520, 'nerf', 1], [20, '2025-02-20', 520, 510, 'nerf']]
    assert _said(steps) == ([('p-a', 500, 520, 'buff', True), ('p-b', 520, 510, 'nerf', False)], 500)
    # there and back within a patch, and a step the column's rounding hides, are no change
    assert _said([[10, '', 500, 550], [11, '', 550, 500]])[0] == [] == _said([[10, '', 122.925, 122.9251]], 1)[0]


def test_a_first_value_is_no_change_and_a_gap_counts_from_before_it(patches):
    assert _said([[10, '', None, 2.0, 'changed']]) == ([], 2.0)
    assert _said([[10, '', 5, None, 'changed'], [20, '', None, 1, 'changed']]) == ([('p-b', 5, 1, 'nerf', False)], 5)


def test_the_side_is_the_historys_own_then_the_columns(patches):
    assert _said([[10, '', 2.0, 2.5, 'nerf']], 1)[0][0][3] == 'nerf'          # a dash that takes longer
    assert _said([[10, '', 2.0, 2.5]], 1, -1)[0][0][3] == 'nerf' and _said([[10, '', 2.0, 2.5]], 1, 1)[0][0][3] == 'buff'
    assert _said([[10, '', 2.0, 2.5]], 1, 0)[0][0][3] == 'changed' == _said([[10, '', 2.0, 2.5, 'changed']], 1)[0][0][3]
    assert _said([[10, '', '7%', '9%', 'buff']], 1)[0] == [('p-a', 7.0, 9.0, 'buff', False)]


def _tab(bands=frozenset({'p-a', 'p-b'})):
    cols = [{'key': k, 'label': lbl, 'group': 'Vitality', 'digits': d, 'pol': p} for k, lbl, d, p in (
        ('hp', 'Health', 0, 1), ('hp_lvl', '+HP / boon', 2, 1), ('stamina', 'Stamina', 0, 1), ('reload', 'Reload (s)', 2, -1),
        ('move', 'Move Speed (m/s)', 2, 1), ('dps', 'DPS', 1, 1))]
    row = {'values': {'hp': 695, 'hp_lvl': 47, 'stamina': 3, 'move': 6.3, 'reload': 2.5, 'dps': 50}, 'spirit_scaled': [], 'history': {
        'hp': [[10, '', 600, 670, 'buff', 1], [20, '', 670, 690, 'buff'], [30, '', 690, 695, 'buff']],
        'hp_lvl': [[20, '', 26, 47, 'buff']]},
        'grow': {'move': {'now': None, 'history': [[10, '', None, 0.04, 'changed'], [20, '', 0.04, 0.02, 'nerf'], [30, '', 0.02, None, 'changed']]}}}
    return stats_tab(row, cols, set(bands), 'Haze')


def test_a_row_reads_from_today_back(patches):
    html = _tab()
    rows = {re.search(r'hst-n">([^<]*)', r).group(1): r for r in html.split('<div class="hst-r')[2:]}
    texts = {k: re.findall(r'class="hst-u[^>]*>([^<]*)', r) for k, r in rows.items()}
    assert texts['Health'] == ['695', '690', '670', '600'] and texts['per boon'] == ['+47', '26'] and texts['Stamina'] == ['3']
    assert re.findall(r'class="hst-u ([^"]*)"', rows['Health']) == ['buff', 'buff', 'buff', 'first']
    # the site's own history card (owner 2026-12-28: "not written as everywhere"): today's number has the whole way, an older
    # one its own change, by the patch's date, with the eye of a hidden one
    cards = [json.loads(unescape(c)) for c in re.findall(r"data-hist='([^']*)'", rows['Health'])]
    assert cards[0] == [[0, '2025-01-10', 600, 670, 'buff', 1], [0, '2025-02-20', 670, 690, 'buff'], [0, '2025-03-30', 690, 695, 'buff']]
    assert cards[1:] == [[cards[0][1]], [cards[0][0]]] and 'data-title="Haze, Health"' in rows['Health'] and 'data-odir="buff"' in rows['Health']
    assert 'class="hst-u first">3<' in rows['Stamina']                       # never changed: the first number is today's
    assert re.findall(r'<span class="(\w+)">', html.split('hst-key')[1].split('</div>')[0]) == ['buff', 'nerf', 'first']
    # a patch the page has no band of is no link
    assert rows['Health'].count('<a class="hst-u') == 2 and 'href="#p-p-c"' not in html and 'href="#p-p-a"' in rows['Health']
    # what Spirit Power added once: a dash today, its numbers before
    gone = html.split('Move speed per Spirit Power</span>')[1].split('hst-r')[0]
    assert '—' in gone and re.findall(r'class="hst-u (?:nerf|first)[^>]*>([^<]*)', gone) == ['0.02', '0.04']
    assert 'DPS' not in html and 'Reload' not in html                        # no gun of its own in the row


def test_every_class_of_the_tab_has_its_rule():
    """The heading's class was misspelt once: a plain row with "Before" squeezed into the first cell (2026-12-28)."""
    from builders.common import site_text
    css = site_text('styles.css')
    used = {c for names in re.findall(r'class="([^"]*hst[^"]*)"', _tab()) for c in names.split()} - {'still'}
    assert 'hst-h' in used and not [c for c in used if f'.{c}' not in css]


def test_no_table_row_is_no_tab():
    assert stats_tab(None, [], set()) == ''


def test_no_stat_of_the_hero_is_left_out():
    """Every main column of Hero Stats is on the tab, or is named here with its reason (owner 2026-12-23)."""
    from builders.stat_heads import DETAIL_GROUPS
    from builders.tables_pages import hero_columns, heroes_data
    t = heroes_data()
    now, more = ({k for _, stats in groups for key, _, _, per in stats for k in (key, per) if k} for groups in (hero_stats.NOW, hero_stats.MORE))
    elsewhere = {'spirit_ls_eff': '100 but for Rat King, as the bullet one beside it'}
    main = {c['key'] for c in hero_columns(t) if c['group'] not in DETAIL_GROUPS}
    assert main - now - more - set(elsewhere) == set() and not now & more
    html = {h['name']: stats_tab(h, t['columns'], set()) for h in t['heroes']}
    tile = lambda label, v: f'<span>{label}</span><b>{v}</b>'  # noqa: E731
    # the resist Spirit Power gives Venator, the heavy melee's gain per boon worked out of the light one's
    assert re.search(r'Bullet resist</span><b>[^/]*<span class="u">%</span><span class="grow">\.122</span></b>', html['Venator'])
    assert tile('Heavy per boon', '+3.67') in html['Victor'] and 'Bullet resist' not in html['Victor']
    assert 'Fire rate' in html['Warden'] and 'Fire rate' not in html['Victor']
    # the alt fire has a group of its own; its still numbers say whose they are
    assert '<h3>Alt fire</h3>' in html['Yamato'] and 'Alt fire, pellets' not in html['Yamato'] and 'Alt fire' not in html['Venator']
    assert tile('Alt fire, ammo per shot', '3') in html['Yamato']
    assert not [n for n, h in html.items() if re.search(r'(citadel|hero|ability)_\w', re.sub(r'<[^>]+>', ' ', h))]


@pytest.mark.parametrize('width', [1600, 1180, 390])
def test_every_number_stays_in_its_cell(browser, width):
    from builders.tables_pages import heroes_data
    t = heroes_data()
    ctx, pg, errors = open_inline(browser, '', width, 900)
    try:
        for h in t['heroes']:
            pg.evaluate("h => { document.querySelector('main').innerHTML = '<div class=\"ep hero no-now\" data-open=\"t-stats\"><div class=\"ep-body\"><section class=\"tab-panel on\" id=\"t-stats\">' + h + '</section></div></div>';"
                        " document.querySelector('.hst details').open = true; }", stats_tab(h, t['columns'], set()))
            got = pg.evaluate("""() => ({ side: document.documentElement.scrollWidth - innerWidth,
              out: [...document.querySelectorAll('.hst-u, .hst-rest > div')].filter(e => e.scrollWidth > e.offsetWidth + 1).map(e => e.textContent),
              now: new Set([...document.querySelectorAll('.hst-w')].map(e => Math.round(e.getBoundingClientRect().left))).size,
              line: getComputedStyle(document.querySelectorAll('.hst-r')[1]).borderTopWidth })""")
            assert got['side'] <= 0 and got['out'] == [] and got['now'] == 1 and got['line'] == '1px', (h['name'], got)
        assert not errors
    finally:
        ctx.close()
