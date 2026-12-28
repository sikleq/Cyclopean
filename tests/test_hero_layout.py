"""A hero's page (redesign of 2026-12-23; the numbers are a tab since 2026-12-27, test_hero_stats.py): the head with its
curve and the tabs, the filter. Every way into the history opens its tab; the head's and the filter's counts are the history's own rows; the
curve is drawn from the patches on screen. Pages are built inside the test (`browser`: conftest.py)."""
import os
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
    monkeypatch.setattr(archive, 'patch_of_build', lambda: {77: {'id': 'p17', 'date': '2025-05-01'}})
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
        head, side = box(pg, '.hero-head'), box(pg, '.ep-filter')
        # the history in the middle of the window, the filter at its right edge, as in Sloppy (owner 2026-12-28)
        page = box(pg, '.ep')
        assert abs((head['l'] - page['l']) - (page['r'] - head['r'])) < 2 and head['w'] > 1000 and side['l'] > head['r'] and side['r'] == page['r']
        assert abs(head['t'] - side['t']) < 1 and not pg.locator('.ep-now').count()
        assert box(pg, '#history .pblock')['t'] < 600 and not errors                 # the history is on the first screen
        pg.evaluate('() => window.scrollTo(0, 2000)')
        assert box(pg, '.ep-filter')['t'] == 78                                      # it follows, under the site bar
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


def test_no_hero_picker_ends_the_sections_row(html):
    """Owner 2026-12-23: "take this button out"."""
    assert '<select' not in html.split('class="ep')[0] and 'Haze</span>' in html


def test_the_filter_is_a_list(browser, tmp_path, html):
    """Owner 2026-12-28: the tags' panel as Sloppy's: a box in the tag's colour and its word, a line each, the eye too; chosen,
    the box is filled. "Before release" and "For all heroes" stand side by side."""
    more = '<span class="hf-more"><button class="px-btn hf-dev">Before release</button><button class="px-btn hf-every">For all heroes</button></span>'
    html = html.replace('<button class="px-btn hf-clear"', more + '<button class="px-btn hf-clear"', 1)
    ctx, pg, errors = open_page(browser, tmp_path, html, 1600, 900)
    try:
        rows = [box(pg, s) for s in ('.rl.t-buff', '.rl.t-nerf', '.hf-hidden', '[data-f-area="stats"]', '[data-f-area="abil"]')]
        assert len({r['l'] for r in rows}) == 1 and [r['t'] for r in rows] == sorted({r['t'] for r in rows})
        fill = "() => getComputedStyle(document.querySelector('.rl.t-buff'), '::before').backgroundColor"
        assert pg.evaluate(fill) == 'rgba(0, 0, 0, 0)' and pg.inner_text('.hf-hidden') == 'Hidden changes'      # no number
        pg.click('.rl.t-buff')
        assert pg.evaluate(fill) != 'rgba(0, 0, 0, 0)'
        dev, every, rail = box(pg, '.hf-dev'), box(pg, '.hf-every'), box(pg, '.hist-bar.rail')
        assert rail['l'] < dev['l'] and every['r'] <= rail['r'] and not errors
        if not os.environ.get('WIDE_FONT') and not os.environ.get('CI'):         # a promise of our font only
            assert dev['t'] == every['t'] and dev['r'] < every['l']
    finally:
        ctx.close()


@pytest.mark.parametrize('width', [1600, 390])
def test_stats_is_a_tab_on_every_screen(browser, tmp_path, html, width):
    """Owner 2026-12-27: the numbers' changes are easier to see in a tab of their own than in a column at the left. The
    filter is the history's; a square opens its patch there, by a click, by Enter, by a second tap on a touch screen."""
    ctx, pg, errors = open_page(browser, tmp_path, html, width, 900, width < 600)
    try:
        assert pg.evaluate("() => [...document.querySelectorAll('.ep-tab')].map(b => b.textContent)") == ['History', 'Stats', 'Abilities']
        (pg.click if width > 600 else pg.tap)('[data-tab="t-stats"]')          # a phone has no mouse left over the tab
        assert _open_tab(pg) == 't-stats t-stats' and not pg.is_visible('.ep-filter')
        assert pg.inner_text('.hst-r:nth-child(2)').split() == ['Health', '695', '670'] and 'DPS' not in pg.inner_text('.hst')
        pg.hover('.hst-u.buff') if width > 600 else pg.tap('.hst-u.buff')
        assert pg.inner_text('.hist-tip.on').split() == ['Haze,', 'Health', '2025-05-01', '670', '→', '695', '+3.7%'] and _open_tab(pg) == 't-stats t-stats'
        pg.focus('.hst-u.buff')
        pg.wait_for_timeout(350)                       # two taps, not a double tap
        if width < 600:                                # the browser took the card away in between: the second tap is still the second
            pg.keyboard.press('Escape')
            assert not pg.is_visible('.hist-tip.on')
        pg.keyboard.press('Enter') if width > 600 else pg.tap('.hst-u.buff')
        pg.wait_for_function("document.querySelector('.ep').dataset.open === 't-history'")
        assert pg.evaluate("() => document.querySelector('#p-p17').open") and pg.is_visible('.ep-filter') and not pg.is_visible('.hist-tip') and not errors
    finally:
        ctx.close()


def test_the_arrow_reaches_the_top_while_the_page_still_rolls(browser, tmp_path, html):
    """Owner 2026-12-28: "the up arrow does not work while scrolling": the wheel's roll went on after the jump."""
    ctx, pg, errors = open_page(browser, tmp_path, html, 1600, 900)
    try:
        pg.evaluate("() => document.querySelectorAll('.pblock').forEach(b => { b.open = true; })")
        pg.evaluate('() => window.scrollTo(0, 450)')
        pg.wait_for_function("document.querySelector('.back-to-top').classList.contains('on')")       # past 400px
        pg.evaluate("""() => { document.querySelector('.back-to-top').click();
          let n = 0; const roll = setInterval(() => { window.scrollBy(0, 60); if (++n > 12) clearInterval(roll); }, 16); }""")
        pg.wait_for_timeout(700)
        assert pg.evaluate('scrollY') == 0 and not errors
        pg.evaluate('() => window.scrollTo(0, 300)')                                                   # let go afterwards
        pg.wait_for_timeout(100)
        assert pg.evaluate('scrollY') == 300
    finally:
        ctx.close()


@pytest.mark.parametrize('n', [2, 5, 7])
def test_the_ability_icons_fill_the_filters_width(browser, n):
    """Owner 2026-12-28: "the icons stand at the left edge of the block"."""
    from tests.helpers import open_inline
    ic = '<button class="hf-ab"><span class="glyph g-ability"></span></button>'
    ctx, pg, errors = open_inline(browser, f'<div class="ep no-now"><aside class="ep-filter ep-side"><div class="hist-bar rail"><span class="hf-abs">{ic * n}</span></div></aside></div>', 1600, 900)
    try:
        rail, got = box(pg, '.hf-abs'), pg.evaluate("() => [...document.querySelectorAll('.hf-ab')].map(e => { const b = e.getBoundingClientRect(); return [b.left, b.right, b.top, b.width, b.height]; })")
        for top in {g[2] for g in got}:
            line = [g for g in got if g[2] == top]
            assert abs((line[0][0] - rail['l']) - (rail['r'] - line[-1][1])) < 1 and len(line) <= 5
        if n >= 5:
            assert got[0][0] - rail['l'] <= 8
        assert all(abs(g[3] - g[4]) < 1 for g in got) and not errors
    finally:
        ctx.close()


def test_misc_keeps_the_rows_without_a_tag(browser, tmp_path, html):
    """Owner 2026-12-28: "why no filter for text / ui / note?": the seventh filter finds what has none of the six tags."""
    html = re.sub(r'(<button class="px-btn rl t-nerf)', '<button class="px-btn rl t-misc" data-f-tag="misc" data-n="2" aria-pressed="false">Misc</button>' + r'\1', html, count=1)
    text = ('<details class="txt"><summary><div class="erow st-text nov"><span class="tg"><span class="tag note-tag">TEXT</span></span>'
            '<span class="tx">Description changed</span></div></summary><div class="txt-diff"></div></details>'
            '<div class="erow st-untracked nov"><span class="tg"><span class="tag note-tag">UI</span></span><span class="tx">New icon</span></div>')
    at = html.index('<div class="hg-b">') + len('<div class="hg-b">')
    ctx, pg, errors = open_page(browser, tmp_path, html[:at] + text + html[at:], 1600, 900)
    try:
        seen = "() => [...document.querySelectorAll('#history .pblock:not(.f-out) .erow')].filter(e => e.checkVisibility()).map(e => e.querySelector('.tag') ? e.querySelector('.tag').textContent : '')"
        pg.click('.rl.t-misc')
        pg.wait_for_function("document.querySelector('#history').classList.contains('filtering-rows')")
        assert sorted(pg.evaluate(seen)) == ['TEXT', 'UI'] and pg.get_attribute('.rl.t-misc', 'data-n') == '2'
        pg.click('.rl.t-misc')
        pg.click('.rl.t-buff')
        pg.wait_for_function("document.querySelector('#history').classList.contains('filtering-rows') && !document.querySelector('#history').classList.contains('with-texts')")
        assert not pg.evaluate("() => [...document.querySelectorAll('.pblock:not(.f-out) .eye-chip.n0')].some(e => e.checkVisibility())")       # no "eye 0"
        assert 'TEXT' not in pg.evaluate(seen) and set(pg.evaluate(seen)) == {'BUFF'} and not errors
    finally:
        ctx.close()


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
        assert sum(x[1] for x in got) == 6 == int(pg.get_attribute('.hf-hidden', 'data-n'))
        after(lambda: pg.click('[data-f-tag="nerf"]'))
        assert pg.evaluate(n) == got and int(pg.get_attribute('.hf-hidden', 'data-n')) == got[1][1]      # its own choice moves no tag's number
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
        assert len(tiles) == min(26, int((strip['r'] - strip['l'] - 12 + 6) // 42))          # as many as at 36px: "30 Nov" on one line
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
