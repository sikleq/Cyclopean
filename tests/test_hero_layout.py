"""A hero's page in three columns (redesign of 2026-12-23): the numbers now, the head with its curve and the tabs, the
filter. Every way into the history opens its tab; the head's and the filter's counts are the history's own rows; the
curve is drawn from the patches on screen. Pages are built inside the test (`browser`: conftest.py)."""
import re

import pytest

from tests.helpers import box, make_ch, open_page

ch = make_ch(status='documented')
HERO, ABIL = 'heroes.vdata:hero_haze', 'abilities.vdata:ability_dagger'
N_PATCHES = 30


@pytest.fixture
def html(monkeypatch):
    """Haze with one ability and 30 patches: a buff each, every third one a nerf, every fifth out of the notes."""
    from builders import archive, hero_page
    monkeypatch.setattr('builders.trail.trail_html',
                        lambda *a, **k: '<span class="trail"><a class="sq t-buff" href="#p-p17" data-ab="ability_dagger"></a></span>')
    monkeypatch.setattr('builders.trail.last_counts', lambda key: None)
    monkeypatch.setattr(hero_page, 'cosmetics', lambda: {'heroes': {}})
    monkeypatch.setattr(archive, 'patch_dates', lambda: {77: '2026-01-04'})
    cols = [{'key': k, 'label': lbl, 'group': 'Vitality', 'digits': 0, 'pol': 1} for k, lbl in (('hp', 'Health'), ('dps', 'DPS'))]
    row = {'values': {'hp': 695, 'dps': 50}, 'history': {'hp': [[77, '2026-01-05', 670, 695]]}, 'spirit_scaled': []}
    cards = {'a': {'id': 'ability_dagger', 'owner': 'hero_haze', 'slot': 'Signature_1', 'kind': 'ability', 'name': 'Sleep Dagger',
                   'desc': 'Throw a dagger.'}}
    ents = {'ability_dagger': {**cards['a'], 'file': 'abilities.vdata'}}
    by_ent = {HERO: [], ABIL: []}
    for i in range(1, N_PATCHES + 1):
        r = {'id': f'p{i:02}', 'date': f'{2024 + (i - 1) // 12}-{(i - 1) % 12 + 1:02}-01', 'title': 'Update'}
        side = 'nerf' if i % 3 == 0 else 'buff'
        by_ent[HERO].append((r, [ch(key=f'{HERO}:hp{i}', label='Max Health', pct=20.0 if side == 'buff' else -20.0, dir=side,
                                    status='hidden' if i % 5 == 0 else 'documented')]))
        if i % 2:
            by_ent[ABIL].append((r, [ch(key=f'{ABIL}:cd{i}', id='ability_dagger', file='abilities.vdata', label='Cooldown', pct=20.0, dir='buff')]))
    h = {'id': 'hero_haze', 'file': 'heroes.vdata', 'name': 'Haze', 'alive': True, 'state': 'EHeroDevState_Release',
         'first': [1, '2024-06-06']}
    return hero_page.hero_page(h, cards, row, cols, ents, by_ent, {})


def _open_tab(pg) -> str:
    return pg.evaluate("() => document.querySelector('.tab-panel.on').id + ' ' + document.querySelector('.ep').dataset.open")


def test_every_way_into_the_history_opens_its_tab(browser, tmp_path, html):
    ctx, pg, errors = open_page(browser, tmp_path, html, 1600, 900)
    try:
        assert _open_tab(pg) == 't-history t-history'
        nav = 64
        # an ability's trail square: its band, just under the site bar
        pg.click('[data-tab="t-abilities"]')
        assert _open_tab(pg) == 't-abilities t-abilities'
        pg.click('.ability-card .trail a')
        assert _open_tab(pg) == 't-history t-history'
        top = pg.evaluate("() => document.querySelector('#p-p17 .hgroup.flash').getBoundingClientRect().top")
        assert nav <= top < nav + 80, top
        # its "History" link, and the same link again after the tab was changed by hand
        for _ in range(2):
            pg.click('[data-tab="t-abilities"]')
            pg.click('.ability-card .ac-hist')
            pg.wait_for_timeout(50)
            assert _open_tab(pg) == 't-history t-history'
            assert pg.get_attribute('.hist-bar [data-f-tag="nerf"]', 'aria-pressed') == 'false'
            assert pg.locator('.hgroup[data-ab="hero_haze"]:not(.f-out)').count() == 0
        # the eye and a tag of the filter, from another tab
        pg.click('[data-tab="t-abilities"]')
        pg.click('.hf-hidden')
        pg.wait_for_timeout(80)
        assert _open_tab(pg) == 't-history t-history' and pg.get_attribute('.hf-hidden', 'aria-pressed') == 'true'
        pg.click('[data-tab="t-abilities"]')
        pg.click('.rl[data-f-tag="nerf"]')
        pg.wait_for_timeout(50)
        assert _open_tab(pg) == 't-history t-history' and pg.get_attribute('.rl[data-f-tag="nerf"]', 'aria-pressed') == 'true'
        assert not errors
    finally:
        ctx.close()


def test_the_filter_column_is_no_bar_over_the_history(browser, tmp_path, html):
    """A sticky toolbar's height is kept free above a band a link opens; the column's ~500px would leave half a screen."""
    ctx, pg, errors = open_page(browser, tmp_path, html, 1600, 900)
    try:
        got = pg.evaluate("() => ['--hist-bar-h', '--stick-h'].map(n => document.documentElement.style.getPropertyValue(n))")
        assert all(v in ('', '0px') for v in got), got
        now, head, side = box(pg, '.ep-now'), box(pg, '.hero-head'), box(pg, '.ep-filter')
        assert now['r'] < head['l'] and head['r'] < side['l'] and abs(now['t'] - side['t']) < 1
        assert box(pg, '#history .pblock')['t'] < 600 and not errors                 # the history is on the first screen
        pg.evaluate('() => window.scrollTo(0, 2000)')
        assert box(pg, '.ep-filter')['t'] == box(pg, '.ep-now')['t'] == 78           # both follow, under the site bar
    finally:
        ctx.close()


def test_the_counts_are_the_historys_rows(html):
    hist = html.split('id="history"')[1]
    rows = {t: len(re.findall(rf'class="tag {t}"', hist)) for t in ('buff', 'nerf')}
    assert rows == {'buff': 35, 'nerf': 10}
    # no counters in the head (owner 2026-12-23): the name and role, the date at the right, the curve
    head = html.split('class="hero-head"')[1].split('head-strip')[0]
    assert 'pip' not in head and 'eye-link' not in head and '</div><div class="meta">First seen 2024-06-06</div>' in head
    bar = html.split('class="hist-bar rail"')[1].split('</aside>')[0]
    assert re.findall(r'data-f-tag="(\w+)" data-n="(\d+)"', bar) == [('buff', '35'), ('nerf', '10')]
    assert 'class="toolbar' not in html


@pytest.mark.parametrize('width', [1600, 1280, 390])
def test_the_curve_adds_up_the_patches_on_screen(browser, tmp_path, html, width):
    """The tiles that do not fit are hidden; the line starts from 0 with the first one shown, not with a hidden one."""
    from builders.patch_strip import CURVE_MAX
    ctx, pg, errors = open_page(browser, tmp_path, html, width, 900, width < 600)
    try:
        assert pg.locator('.ps-tile').count() == CURVE_MAX
        tiles = pg.evaluate("""() => [...document.querySelectorAll('.ps-tile:not(.ps-out)')].map(t =>
          [parseFloat(t.dataset.s), parseFloat(t.style.getPropertyValue('--y'))])""")
        assert len(tiles) >= (7 if width == 390 else 12)
        total, sums = 0.0, []
        for s, _ in tiles:
            total += s
            sums.append(total)
        lo, hi = min(0, *sums), max(0, *sums)
        ys = [y for _, y in tiles]
        span = max(ys) - min(ys)
        top = min(ys) if hi in sums else None
        assert top is not None and span > 30
        px = (ys[0] - top) / (hi - sums[0]) if hi != sums[0] else 0
        assert all(abs(y - (top + (hi - s) * px)) < 1 for y, s in zip(ys, sums)), (tiles, lo)
        line, zero = pg.evaluate("() => ['.l', '.z'].map(c => document.querySelector('.crv ' + c).getAttribute('d'))")
        assert line.count('L') == len(tiles) - 1
        assert abs(float(zero.split(' ')[1].split('H')[0]) - (top + hi * px)) < 1
        assert pg.evaluate('() => document.documentElement.scrollWidth') <= width and not errors
    finally:
        ctx.close()


def test_the_numbers_now_keep_their_history_in_the_card(html):
    """Owner 2026-12-23: twelve stats with a date under each read as "not all of it" and took the whole screen."""
    now = html.split('class="ep-now')[1].split('</aside>')[0]
    assert re.search(r'<span>Health</span><b class="has-hist[^>]* data-hist=[^>]*670[^>]*>695</b>', now) and '<small>' not in now
    assert 'DPS' not in now                                    # no gun of its own in the row: a borrowed gun's number


def test_no_hero_picker_ends_the_sections_row(html):
    """Owner 2026-12-23: "take this button out"."""
    assert '<select' not in html.split('class="ep')[0] and 'Haze</span>' in html


def test_the_numbers_now_are_a_table(browser, tmp_path):
    """Owner 2026-12-23: "not enough table lines, one solid text": a line under every row, one between the columns, the columns
    in one place on every row, an empty cell a dash, no name in two lines."""
    from builders.hero_page import now_column
    from builders.tables_pages import heroes_data
    from tests.helpers import open_inline
    t = heroes_data()
    ctx, pg, errors = open_inline(browser, '', 1600, 900)
    try:
        # a name in one line is a promise of our font only: CI has a wider one, two lines there
        pg.evaluate("document.querySelector('main').innerHTML = '<span style=\"font: 13px var(--font-ui)\">Shots per second</span>'")
        tall = 30 if pg.evaluate("document.querySelector('main span').offsetWidth") <= 104 else 48
        for h in t['heroes']:
            pg.evaluate("h => { document.querySelector('main').innerHTML = '<div class=\"ep\">' + h + '</div>'; }",
                        now_column(h, t['columns'], h['name']))
            got = pg.evaluate("""() => [...document.querySelectorAll('.nw')].map(r => { const b = r.querySelector('b'), c = getComputedStyle(b);
              return [r.innerText, Math.round(b.getBoundingClientRect().left), getComputedStyle(r).borderTopWidth, c.borderLeftWidth, c.textAlign, r.offsetHeight,
                [...r.children].every(x => x.innerText.trim() && x.scrollWidth <= x.clientWidth + SPILL)]; })""".replace('SPILL', '1' if tall == 30 else '12'))
            assert {g[1] for g in got} == {got[0][1]} and {tuple(g[2:5]) for g in got} == {('1px', '1px', 'center')}, h['name']
            assert not [g for g in got if not g[6]] and max(g[5] for g in got) <= tall, (h['name'], [g for g in got if not g[6] or g[5] > tall])
        assert not errors
    finally:
        ctx.close()


def test_the_eye_is_a_cell_beside_the_tags(browser, tmp_path, html):
    """Owner 2026-12-23: the hidden changes button must not take the whole line."""
    ctx, pg, errors = open_page(browser, tmp_path, html, 1600, 900)
    try:
        eye, tag, rail = box(pg, '.hf-hidden'), box(pg, '.rl'), box(pg, '.hist-bar.rail')
        assert abs(eye['w'] - tag['w']) < 1 and eye['w'] < rail['w'] / 2 and eye['h'] == tag['h'] and not errors
    finally:
        ctx.close()


def test_a_narrow_screen_keeps_the_numbers_in_stats_and_the_filter_in_history(browser, tmp_path, html):
    ctx, pg, errors = open_page(browser, tmp_path, html, 390, 844, True)
    try:
        shown = "() => ['.ep-now', '.ep-filter'].map(s => document.querySelector(s).getClientRects().length > 0)"
        assert pg.evaluate(shown) == [False, True]
        pg.click('[data-tab="t-stats"]')
        assert pg.evaluate(shown) == [True, False] and not errors
        # a wide screen has the column beside every tab, and no Stats tab (owner 2026-12-23)
        pg.set_viewport_size({'width': 1600, 'height': 900})
        pg.wait_for_function("document.querySelector('.ep').dataset.open === 't-history'")
        assert pg.evaluate(shown) == [True, True] and not pg.is_visible('[data-tab="t-stats"]') and not errors
    finally:
        ctx.close()


def test_the_numbers_now_leave_no_stat_of_the_hero_out():
    """Every main column of Hero Stats is in the column, or is named here with its reason (owner 2026-12-23)."""
    from builders.hero_page import MORE, NOW, now_column
    from builders.stat_heads import DETAIL_GROUPS
    from builders.tables_pages import hero_columns, heroes_data
    t = heroes_data()
    now, more = ({k for _, stats in groups for key, _, _, per in stats for k in (key, per) if k} for groups in (NOW, MORE))
    elsewhere = {'spirit_ls_eff': '100 but for Rat King, as the bullet one beside it'}
    main = {c['key'] for c in hero_columns(t) if c['group'] not in DETAIL_GROUPS}
    assert main - now - more - set(elsewhere) == set() and not now & more           # all of it, none twice (no Stats tab)
    both = now_column(t['heroes'][0], t['columns'], 'X')
    assert both.count('<h2>') == 2 and 'Max bullet dmg' in both.split('now-more')[1] and 'Reload</span>' not in both.split('now-more')[1]
    html = {h['name']: now_column(h, t['columns'], h['name']) for h in t['heroes']}
    # the resist Spirit Power gives Venator, the light melee's gain per boon and the heavy one's worked out of it
    assert re.search(r'Bullet resist</span><b[^>]*>.*?<span class="grow">\.122</span></b>', html['Venator'])
    assert re.search(r'Light</span><b.*?</b><i[^>]*>\+1.58</i>.*?Heavy</span><b.*?</b><i>\+3.67</i>', html['Victor'])
    # the alt fire has a panel of its own, with its history
    alt = html['Yamato'].split('<h3>Alt fire</h3>')[1].split('</section>')[0]
    assert re.search(r'Ammo per shot</span><b[^>]*>3</b>', alt) and 'Pellets' not in alt and 'Alt fire' not in html['Venator']
    assert 'Bullet resist' not in html['Victor'] and 'Fire rate' in html['Warden'] and 'Fire rate' not in html['Victor']


def test_the_filters_numbers_follow_each_other(browser, tmp_path, html):
    """Owner 2026-12-23: a tag said its number for the whole page whatever part was chosen. Now what it would find (kept in data-n, not printed); Clear and
    Esc let every filter go."""
    ctx, pg, errors = open_page(browser, tmp_path, html, 1600, 900)
    n = "() => [...document.querySelectorAll('.rl')].map(b => [b.dataset.fTag, +b.dataset.n, b.classList.contains('n0')])"
    try:
        built = pg.evaluate(n)
        assert built == [['buff', 35, False], ['nerf', 10, False]] and not pg.is_visible('.hf-clear')
        def after(what):      # the filter runs right after the click (setTimeout 0)
            what()
            pg.wait_for_timeout(50)
        after(lambda: pg.click('[data-f-area="stats"]'))
        assert pg.evaluate(n) == [['buff', 20, False], ['nerf', 10, False]] and pg.is_visible('.hf-clear')
        after(lambda: pg.click('.hf-hidden'))
        got = pg.evaluate(n)
        assert sum(x[1] for x in got) == 6 == int(pg.inner_text('.hf-hidden .n'))
        after(lambda: pg.click('[data-f-tag="nerf"]'))
        assert pg.evaluate(n) == got and int(pg.inner_text('.hf-hidden .n')) == got[1][1]      # its own choice moves no tag's number
        after(lambda: pg.keyboard.press('Escape'))
        assert pg.evaluate(n) == built and not pg.is_visible('.hf-clear')
        after(lambda: pg.click('[data-f-area="abil"]'))
        assert pg.evaluate(n)[1] == ['nerf', 0, True]                                          # none there: faded, still in place
        after(lambda: pg.click('.hf-clear'))
        assert pg.evaluate(n) == built and pg.locator('.pblock.f-out').count() == 0 and not errors
    finally:
        ctx.close()


def test_the_role_stands_on_the_names_baseline(browser):
    """Owner 2026-12-23: the role under the name "stands crooked", and so it did by the name's middle. Whatever comes first."""
    from tests.helpers import open_inline
    # the mark stands in a line of text: a flex item of its own would sit by the middle
    base = """() => { const at = e => { const w = document.createElement('span'), i = document.createElement('i');
        i.style.cssText = 'display:inline-block;width:0;height:0'; w.append(...e.childNodes, i); e.append(w); return i.getBoundingClientRect().bottom; };
      return [at(document.querySelector('h1')), at(document.querySelector('.facts .t'))]; }"""
    for first in ('', '<span class="tag del">REMOVED</span>', '<span class="cat v">Vitality</span>'):
        ctx, pg, errors = open_inline(browser, '<div class="ep"><div class="hero-head"><i class="portrait"></i><div class="hh-id"><h1>Baba</h1>'
                                      f'<div class="facts">{first}<span class="t">Mystic</span><span>Was Bookworm</span></div></div></div></div>', 1600, 900)
        try:
            name, role = box(pg, 'h1'), box(pg, '.facts .t')
            a, b = pg.evaluate(base)
            assert role['l'] > name['r'] and abs(a - b) <= 1.5 and not errors, (first, a, b)
            assert pg.locator('.facts span').last.evaluate('e => getComputedStyle(e).borderLeftWidth') == '1px'      # a line between
        finally:
            ctx.close()


@pytest.mark.parametrize('width', [1600, 390])
def test_the_curves_tiles_are_high_enough_for_their_stripes(browser, tmp_path, html, width):
    """Owner 2026-12-23: at 30px the coloured layers were barely visible. The tiles take the row's spare width, and no patch
    leaves the row for it."""
    ctx, pg, errors = open_page(browser, tmp_path, html, width, 900, width < 600)
    try:
        tiles = pg.evaluate("""() => [...document.querySelectorAll('.ps-tile:not(.ps-out)')].map(t =>
          { const b = t.getBoundingClientRect(); return [b.width, b.height, b.left, b.right]; })""")
        strip = box(pg, '.patch-strip')
        assert all(h == 48 and 30 <= w <= 60 for w, h, *_ in tiles), tiles[:3]
        assert len(tiles) == min(26, int((strip['r'] - strip['l'] - 12 + 6) // 36))          # as many as at 30px
        assert tiles[0][2] >= strip['l'] and tiles[-1][3] <= strip['r'] and not errors
    finally:
        ctx.close()


@pytest.mark.parametrize('width', [1600, 390])
def test_every_patch_under_the_curve_has_its_day_and_the_scale_its_lines(browser, tmp_path, html, width):
    """Owner 2026-12-23: "more divisions, there are too few": three month labels under twelve tiles, no grid."""
    ctx, pg, errors = open_page(browser, tmp_path, html, width, 900, width < 600)
    try:
        got = pg.evaluate("""() => [...document.querySelectorAll('.ps-tile:not(.ps-out)')].map(t => {
          const s = getComputedStyle(t, '::after'), r = t.getBoundingClientRect();
          return [t.dataset.d, t.dataset.m || t.dataset.f, parseFloat(s.width), r.width, r.bottom + parseFloat(s.marginTop) + parseFloat(s.height)]; })""")
        strip = box(pg, '.patch-strip')
        assert all(d and 1 <= int(d) <= 31 for d, *_ in got) and max(b for *_, b in got) <= strip['b'] + 1, got[:3]
        assert got[0][1]                                                                    # the first on screen names its month
        assert all(w <= tile + 6 for _, _, w, tile, _ in got)                                   # neighbours never touch
        grid = pg.evaluate("() => document.querySelector('.crv .g').getAttribute('d')")
        assert grid.count('V') == len(got) and 1 <= grid.count('H') <= 6 and not errors
    finally:
        ctx.close()
