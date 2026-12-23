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
    return hero_page.hero_page(h, cards, row, cols, ents, by_ent, {}, peers=[('abrams.html', 'Abrams'), ('haze.html', 'Haze')])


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
        # the head's eye and a filter, from Stats
        pg.click('[data-tab="t-stats"]')
        pg.click('.hh-n .eye-link')
        pg.wait_for_timeout(80)
        assert _open_tab(pg) == 't-history t-history' and pg.get_attribute('.hf-hidden', 'aria-pressed') == 'true'
        pg.click('[data-tab="t-stats"]')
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
    head = html.split('class="hh-n"')[1].split('</div>')[0]
    assert re.findall(r'class="pip (\w+)">(\d+)<', head) == [('buff', '35'), ('nerf', '10')] and '>6</a>' in head
    bar = html.split('class="hist-bar rail"')[1].split('</aside>')[0]
    assert re.findall(r'data-f-tag="(\w+)".*?class="n">(\d*)<', bar) == [('buff', '35'), ('nerf', '10')]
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


def test_a_number_now_says_what_it_was_under_the_patchs_date(html):
    now = html.split('class="ep-now')[1].split('</aside>')[0]
    assert '<span>Health</span><b>695</b><small>670 before 2026-01-04</small>' in now       # the build came a day later
    assert 'DPS' not in now                                    # no gun of its own in the row: a borrowed gun's number


def test_the_picker_never_names_another_hero(html):
    from builders.hero_page import hero_picker
    assert '<option value="haze.html" selected>Haze</option>' in html
    dev = hero_picker('Druid', 'druid.html', [('abrams.html', 'Abrams')])
    assert re.findall(r'<option value="(\S+)"( selected)?>', dev) == [('druid.html', ' selected'), ('abrams.html', '')]


def test_a_narrow_screen_keeps_the_numbers_in_stats_and_the_filter_in_history(browser, tmp_path, html):
    ctx, pg, errors = open_page(browser, tmp_path, html, 390, 844, True)
    try:
        shown = "() => ['.ep-now', '.ep-filter'].map(s => document.querySelector(s).getClientRects().length > 0)"
        assert pg.evaluate(shown) == [False, True]
        pg.click('[data-tab="t-stats"]')
        assert pg.evaluate(shown) == [True, False] and not errors
    finally:
        ctx.close()
