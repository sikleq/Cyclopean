"""Tables and matrices of the 2026-10-17 visual review, round 2: whole month labels on the change matrices, tables that
line up with their page, a phone's folded filter bar, one item-tier notation and shop order, the Game rules table on a
phone. Pages are built in the test with the site's generator, CSS and scripts (no dist/ needed); `browser` is
tests/conftest.py's."""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from tests.helpers import open_file as _open_html, site_css, site_js

ROOT = Path(__file__).resolve().parent.parent
CSS = site_css()
JS = site_js()

DESK = {'viewport': {'width': 1440, 'height': 900}}
WIDE = {'viewport': {'width': 1920, 'height': 1080}}
PHONE = {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True, 'device_scale_factor': 2}


def _open(browser, tmp_path: Path, body: str, ctx_args: dict):
    from builders.common import page
    return _open_html(browser, tmp_path, page('X', body, '../', 'heroes', wide=True), ctx_args)


def _left(pg, sel: str) -> float:
    return pg.evaluate(f"document.querySelector({sel!r}).getBoundingClientRect().left")


# ---------- 1. a month's label is whole, short or out of sight — never cut ----------

# months of 1-6 patches (a one-patch month cannot hold "2025-07"), 62 patches: wider than a 1440 window
_PER_MONTH = (3, 1, 2, 4, 1, 5, 2, 1, 6, 3, 2, 1, 4, 5, 2, 3, 1, 6, 4, 2, 4)


def _dates() -> list[str]:
    out, d = [], date(2024, 11, 1)
    for n in _PER_MONTH:
        out += [(d + timedelta(days=3 + 4 * i)).isoformat() for i in range(n)]
        d = (d + timedelta(days=32)).replace(day=1)
    return out


def _matrix(n_rows: int = 6, kind: str = 'hero') -> str:
    """A change matrix as dynamics_page.matrix_html lays it out (its own head; empty cells): the cutoff splits a
    month, so its newer part is a `cont` header; 54 newer patches, wider than a 1440 window."""
    from builders.dynamics_page import _head
    dates = _dates()
    rows = [{'id': d, 'date': d, 'title': ''} for d in dates]
    cutoff = dates[7][:8] + '10'                                      # inside a month: two old patches, two new
    n_new = sum(d >= cutoff for d in dates)
    cells = ''.join(f'<td{" class=old" if d < cutoff else ""}></td>' for d in dates)
    body = ''.join(f'<tr data-cat="w"><td class="name"><a href="#">Row {i}</a></td>{cells}</tr>' for i in range(n_rows))
    return (f'<div class="table-fade"><div class="table-scroll"><table class="dyn" id="dyn-{kind}" '
            f'style="--n-all:{len(dates)};--n-new:{n_new}">{_head(rows, cutoff, "Hero")}<tbody>{body}</tbody></table>'
            f'</div></div>')


_SWEEP = """async (step) => {
  const sc = document.querySelector('.table-scroll'), name = document.querySelector('thead tr.cats th.name');
  const frames = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const max = sc.scrollWidth - sc.clientWidth, cut = [], states = {};
  for (let x = 0; ; x = Math.min(x + step, max)) {
    sc.scrollLeft = x;
    await frames();
    const L = name.getBoundingClientRect().right, box = sc.getBoundingClientRect();
    const R = box.left + sc.clientLeft + sc.clientWidth;
    for (const th of document.querySelectorAll('thead tr.cats th.dm')) {
      const cs = getComputedStyle(th);
      if (cs.display === 'none' || cs.color === 'rgba(0, 0, 0, 0)') continue;     // hidden, or the split month's part
      const t = th.getBoundingClientRect(), s = th.querySelector('.ml');
      if (t.right <= L + 0.5 || t.left >= R - 0.5) continue;                      // out of sight
      const c = s.classList, st = c.contains('none') ? 'none' : c.contains('sl') || c.contains('sr') ||
        th.classList.contains('one') ? 'short' : 'full';
      states[st] = (states[st] || 0) + 1;
      if (getComputedStyle(s).visibility === 'hidden') continue;
      // what shows: the label (a one-patch month's is short), or the short one at an end of the transparent long one
      const box = s.getBoundingClientRect();
      let left = box.left, right = box.right;
      if (c.contains('sl')) right = left + parseFloat(getComputedStyle(s, '::before').width);
      if (c.contains('sr')) left = right - parseFloat(getComputedStyle(s, '::after').width);
      if (right - left < 8 || left < L - 0.5 || right > R + 0.5 || left < t.left - 0.5 || right > t.right + 0.5)
        cut.push([x, th.textContent, st, Math.round(left), Math.round(right), Math.round(L), Math.round(R)]);
    }
    if (x >= max) break;
  }
  return {cut, states, max};
}"""


@pytest.mark.parametrize('ctx_args', [DESK, PHONE], ids=['desk', 'phone'])
@pytest.mark.parametrize('show_old', [False, True])
def test_no_month_label_is_ever_cut_at_any_scroll_position(browser, tmp_path, ctx_args, show_old):
    """Hero / Item / Unit / Game changes: the first month read "025-12" — its label, centred over the whole month,
    sat half under the sticky names (review 2026-10-17). The label is sticky in its header and dyn-months makes it
    short ("Dec") or hides it when even that has no room: swept every 9px, Older patches off and on."""
    ctx, pg, errors = _open(browser, tmp_path, _matrix(), ctx_args)
    try:
        if show_old:
            pg.evaluate("document.getElementById('dyn-hero').classList.add('show-old')")
        got = pg.evaluate(_SWEEP, 9)
        assert got['max'] > 300 and not got['cut'], got['cut'][:5]
        assert got['states'].get('full') and got['states'].get('short')     # one-patch months read "Dec"
        assert not errors
    finally:
        ctx.close()


@pytest.mark.parametrize('show_old', [False, True])
def test_no_month_label_is_cut_with_a_wide_fallback_face(browser, tmp_path, show_old):
    """A face wider than the site's (CI's Linux DejaVu; any visitor before the fonts load) drew "2025-01" wider than
    its 2-column month: the short label sat at that overflow's end, inside the next month (2026-10-17). Verdana stands
    in for it here (on Linux it falls back to DejaVu: the same wide case)."""
    from builders.common import page
    ctx, pg, errors = _open_html(browser, tmp_path, page('X', _matrix(), '../', 'heroes', wide=True), DESK)
    try:
        pg.add_style_tag(content=':root { --font-ui: Verdana, "DejaVu Sans", sans-serif; }')
        pg.evaluate("document.fonts.ready")
        pg.evaluate("window.dispatchEvent(new Event('resize'))")
        if show_old:
            pg.evaluate("document.getElementById('dyn-hero').classList.add('show-old')")
        else:   # the face changed after the first measure: measure again, as the fonts' arrival does
            pg.evaluate("document.getElementById('dyn-hero').classList.add('show-old')")
            pg.evaluate("document.getElementById('dyn-hero').classList.remove('show-old')")
        got = pg.evaluate(_SWEEP, 9)
        assert not got['cut'], got['cut'][:5]
        assert not errors
    finally:
        ctx.close()


def test_a_label_shortens_only_when_its_month_has_no_room(browser, tmp_path):
    """Whole wherever it fits: at the newest end every month in sight whose header holds its whole label reads
    "2026-03" (the room is measured, not assumed: CI's Linux fonts draw "2025-09" wider than a 2-column month)."""
    ctx, pg, errors = _open(browser, tmp_path, _matrix(), DESK)
    try:
        pg.wait_for_timeout(100)
        got = pg.evaluate("""() => {
          const sc = document.querySelector('.table-scroll'), L = document.querySelector('thead tr.cats th.name')
            .getBoundingClientRect().right, R = sc.getBoundingClientRect().right;
          return [...document.querySelectorAll('thead tr.cats th.dm:not(.one)')].filter(th => {
            const t = th.getBoundingClientRect(), cs = getComputedStyle(th);
            const room = th.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
            return cs.display !== 'none' && t.left >= L && t.right <= R - 22
              && room >= th.querySelector('.ml').getBoundingClientRect().width + 1;
          }).map(th => [th.textContent, th.querySelector('.ml').className]);
        }""")
        assert len(got) >= 4 and all(cls == 'ml' for _, cls in got), got
        assert not errors
    finally:
        ctx.close()


def test_month_label_carries_its_short_form():
    from builders.dynamics_page import month_label
    # month and day first, the year only where it starts (owner 2026-10-21, question 9)
    assert month_label('2025-12') == '<span class="ml" data-s="12">12</span>'
    assert month_label('2026-01', True) == '<span class="ml" data-s="01">2026 · 01</span>'
    assert 'data-s="05"' in month_label('2026-05')
    # sticky in its header (the compositor moves it); scripts.js only switches its state, never its place: a label moved
    # from a script re-laid the matrix out every frame of a sideways scroll. A vertical scroll returns at once
    block = JS[JS.index("safe('dyn-months'"):JS.index("safe('table-fit'")]
    assert 'sl === lastSl) return;' in block and '.style.' not in block and 'var EDGE = 4, FADE = 22;' in block
    assert ('th.dm > .ml { display: inline-block; max-width: 100%; position: sticky;\n'
            '  left: calc(var(--dyn-name) + 4px); right: 22px;' in CSS)
    from builders.dynamics_page import _head
    head = _head([{'id': d, 'date': d, 'title': ''} for d in ('2026-01-05', '2026-02-03', '2026-02-09')], '', 'Hero')
    assert '<th class="dm one" colspan="1"><span class="ml" data-s="01">2026 · 01</span></th>' in head
    assert '<th class="dm" colspan="2"><span class="ml" data-s="02">02</span></th>' in head
    # a new year: the gold divider on its first month and first day
    head = _head([{'id': d, 'date': d, 'title': ''} for d in ('2025-12-05', '2026-01-03')], '', 'Hero')
    assert '<th class="dm one yr" colspan="1"><span class="ml" data-s="01">2026 · 01</span></th>' in head
    assert '<th class="dd yr">' in head


def test_a_vertical_scroll_leaves_the_month_labels_alone(browser, tmp_path):
    """A label's place and state change with the sideways scroll only: scrolling down writes nothing."""
    ctx, pg, errors = _open(browser, tmp_path, _matrix(60), DESK)
    try:
        pg.wait_for_timeout(100)
        writes = pg.evaluate("""async () => {
          const sc = document.querySelector('.table-scroll'), frames = () => new Promise(r =>
            requestAnimationFrame(() => requestAnimationFrame(r)));
          sc.scrollLeft = 200; await frames();
          let n = 0;
          const mo = new MutationObserver(l => { n += l.length; });
          document.querySelectorAll('.ml').forEach(s => mo.observe(s, {attributes: true}));
          for (let y = 0; y < 1500; y += 100) { sc.scrollTop = y; await frames(); }
          const down = n;
          sc.scrollLeft = 20; await frames();
          return [down, n - down];
        }""")
        assert writes[0] == 0 and writes[1] > 0, writes
        assert not errors
    finally:
        ctx.close()


# ---------- 2. tables line up with their page ----------

def _units_like() -> str:
    from builders.tables_pages import _toolbar, render_table

    def table(groups: dict[str, int]) -> str:
        cols = [{'key': f'{g}{i}', 'label': f'{g} stat {i}', 'group': g, 'pol': 1, 'digits': 0}
                for g, n in groups.items() for i in range(n)]
        rows = [{'id': f'r{j}', 'name': f'Row {j}', 'history': {}, 'values': {c['key']: j for c in cols}}
                for j in range(3)]
        return render_table(cols, rows, lambda r: f'<td class="name" data-col="name">{r["name"]}</td>', 'Unit')
    band = '<div class="banner sub tbl-sec building"><span class="bt">{}</span><span class="bc">3</span></div>'
    return ('<h1>Unit Stats</h1>' + _toolbar('Unit…') + band.format('Buildings') + table({'Vitality': 9, 'Attack': 7})
            + band.format('Troopers') + table({'Vitality': 3}) + band.format('Neutral') + table({'Attack': 2}))


def test_unit_stats_tables_start_at_their_bands_left_edge(browser, tmp_path):
    """Unit Stats: four tables of four widths, centred under full-width bands, had four left edges (review
    2026-10-17): every table starts where its band, the bar and the title do."""
    ctx, pg, errors = _open(browser, tmp_path, _units_like(), WIDE)
    try:
        lefts = pg.evaluate("[...document.querySelectorAll('main h1, main > .toolbar, .tbl-sec, .table-fade')]"
                            ".map(e => Math.round(e.getBoundingClientRect().left))")
        # each box hugs its table, or the room it has when the table is wider (the fonts decide which: CI's Linux
        # fonts made the 16-column table wider than the page, 2026-10-17)
        boxes = pg.evaluate("[...document.querySelectorAll('.table-fade')].map(e => { const p = getComputedStyle("
                            "e.parentNode); return [e.getBoundingClientRect().width, e.querySelector('table')"
                            ".getBoundingClientRect().width, e.parentNode.clientWidth - parseFloat(p.paddingLeft)"
                            " - parseFloat(p.paddingRight)]; })")
        assert len(set(lefts)) == 1, lefts
        # every table spans the page (owner 2026-10-21, question 8)
        for box, table, room in boxes:
            assert abs(box - room) < 1 and table >= box - 8, (box, table, room)
        assert not errors
    finally:
        ctx.close()


def test_a_matrix_starts_under_its_bar(browser, tmp_path):
    """At 1920 a matrix narrower than the page sat 23px right of its bar and title."""
    from builders.dynamics_page import toolbar
    ctx, pg, errors = _open(browser, tmp_path, '<h1>Hero changes</h1>' + toolbar('hero', 0, '') + _matrix(), WIDE)
    try:
        assert _left(pg, '.table-fade') == _left(pg, 'main > .toolbar') == _left(pg, 'main h1')
        assert not errors
    finally:
        ctx.close()
    assert '.table-fade.center' not in CSS and "classList.add('center')" not in JS


def _rules_html(monkeypatch) -> str:
    import builders.game_systems as gs
    from builders.game_rules import rules_page
    from test_game_section import cv
    raw = [({'id': '2026-03-10', 'date': '2026-03-10'},
            [cv('citadel_player_spawn_time_max_ramp_1', op='add', new='30', build=6395),
             cv('citadel_bounty_aoe_radius_non_troopers_non_hero', op='add', new='1378', build=6395)]),
           ({'id': '2026-06-30', 'date': '2026-06-30'}, [cv('citadel_player_spawn_time_max_ramp_1', old='30', new='35')]),
           ({'id': '2026-09-20', 'date': '2026-09-20'},
            [cv('citadel_player_spawn_time_min', op='add', new='5', build=6700)])]
    monkeypatch.setattr(gs, 'convar_start', lambda: 6395)
    return rules_page(raw)


def test_game_rules_starts_under_its_title(browser, tmp_path, monkeypatch):
    """Game rules centred its 776px table and search under a title and tabs at the left (review 2026-10-17)."""
    ctx, pg, errors = _open_html(browser, tmp_path, _rules_html(monkeypatch), DESK)
    try:
        tabs = _left(pg, 'main .sec-tabs')        # the title is for screen readers only (owner 2026-10-21, q4)
        assert _left(pg, '.rules-col > .toolbar') == _left(pg, 'table.game-rules') == tabs
        assert not errors
    finally:
        ctx.close()


# ---------- 3. a phone folds a table's filters ----------

def _items_bar_page() -> str:
    from builders.tables_pages import _toolbar, item_filter_chips
    rows = ''.join(f'<tr data-cat="w" data-tier="1" data-kind="passive"><td class="name" data-col="name">Item {i}</td>'
                   f'<td data-col="cost" data-sort="800">800</td></tr>' for i in range(40))
    table = ('<div class="table-fade"><div class="table-scroll"><table class="stats" id="items-table"><thead>'
             '<tr class="cats"><th class="name"></th><th class="cat">Shop</th></tr><tr class="cols">'
             '<th class="name" data-col="name">Item</th><th data-col="cost">Cost</th></tr></thead>'
             f'<tbody>{rows}</tbody></table></div></div>')
    return '<h1>Item Stats</h1>' + _toolbar('Item…', extra='<span class="sep"></span>' + item_filter_chips(),
                                            heat_on=True) + table


def test_a_phone_folds_the_filters_behind_one_button(browser, tmp_path):
    """Hero changes' bar took ~440px of an 844px phone, Item Stats' ~400px, before the first row (review
    2026-10-17): on a phone all but the search folds into "Filters", which counts what is on; folded, the options
    keep their state; the summary opens with the keyboard."""
    ctx, pg, errors = _open(browser, tmp_path, _items_bar_page(), PHONE)
    try:
        pg.wait_for_timeout(50)
        assert pg.evaluate("getComputedStyle(document.querySelector('.tb-opts')).display") == 'none'
        bar = pg.evaluate("document.querySelector('main > .toolbar').getBoundingClientRect().height")
        assert bar < 80                                                    # the search and the button: one row
        summary = pg.locator('.tb-fold > summary')
        assert summary.inner_text().strip() == 'Filters'
        summary.tap()
        assert pg.evaluate("getComputedStyle(document.querySelector('.tb-opts')).display") == 'flex'
        pg.tap('button[data-f="cat"][data-v="w"]')
        pg.tap('label.switch:has(input[data-stat-cols]) .track')
        pg.wait_for_timeout(50)
        summary.tap()
        assert pg.evaluate("getComputedStyle(document.querySelector('.tb-opts')).display") == 'none'
        assert re.sub(r'\s+', ' ', summary.inner_text()).strip() == 'Filters (2 active)'
        assert pg.get_attribute('button[data-f="cat"][data-v="w"]', 'aria-pressed') == 'true'
        assert pg.evaluate("document.querySelector('input[data-stat-cols]').checked")
        # the heatmap is on by default: turning it off is no filter, turning the columns off again leaves one
        summary.focus()
        pg.keyboard.press('Enter')
        assert pg.evaluate("document.querySelector('.tb-fold').open")
        pg.tap('label.switch:has(input[data-stat-cols]) .track')
        pg.tap('label.switch:has(input[data-heatmap]) .track')
        pg.wait_for_timeout(50)
        assert '(1 active)' in summary.inner_text()
        assert pg.evaluate('document.documentElement.scrollWidth') <= 390
        assert not errors
    finally:
        ctx.close()


def test_a_desktop_bar_has_no_fold(browser, tmp_path):
    """A wider screen keeps the bar as it was: no "Filters" button, the switches beside the search."""
    ctx, pg, errors = _open(browser, tmp_path, _items_bar_page(), DESK)
    try:
        assert pg.evaluate("getComputedStyle(document.querySelector('.tb-fold')).display") == 'none'
        assert pg.evaluate("getComputedStyle(document.querySelector('.tb-opts')).display") == 'contents'
        search, heat = (pg.evaluate(f"document.querySelector({s!r}).getBoundingClientRect().top")
                        for s in ('.toolbar input[type=search]', 'label.switch:has(input[data-heatmap])'))
        assert abs(search - heat) < 12
        assert not errors
    finally:
        ctx.close()


def test_every_table_and_matrix_bar_folds():
    from builders.dynamics_page import toolbar
    from builders.tables_pages import _toolbar
    for bar in (_toolbar('Hero…', details=True), toolbar('hero', 1, 'Pre-release', ('Brawler',)), toolbar('item', 3, 'Removed')):
        head, opts = bar.split('<div class="tb-opts">')
        assert '<input type="search"' in head and '<summary class="px-btn">Filters <span class="tb-n"></span>' in head
        assert 'type="checkbox"' in opts and 'type="checkbox"' not in head
    assert ':has(' not in CSS.split('.tb-fold { display: none; }')[1].split('/* ----------')[0]


def test_a_matrix_row_filter_looks_pressed(browser, tmp_path):
    """Item changes' Weapon / Tier 2 and Hero changes' roles filtered the rows but looked like the rest (aria-pressed
    alone): a chosen one is `.on`, like the part buttons and Item Stats' chips."""
    from builders.dynamics_page import toolbar
    ctx, pg, errors = _open(browser, tmp_path, toolbar('item', 0, '') + _matrix(2, 'item'), DESK)
    try:
        btn = 'button[data-rowf="cat"][data-v="s"]'
        pg.click(btn)
        assert 'on' in pg.get_attribute(btn, 'class').split()
        pg.click('button[data-rowf="cat"][data-v="w"]')
        assert 'on' not in pg.get_attribute(btn, 'class').split()
        pg.click('button[data-rowf="cat"][data-v="w"]')
        assert not pg.evaluate("document.querySelectorAll('.dyn-rows .on').length")
        assert not errors
    finally:
        ctx.close()


# ---------- 4. one tier notation, the game's shop order ----------

def test_item_tiers_read_tier_1_and_categories_follow_the_shop():
    """Tier read "TIER 4" on a chip, "Tier I" on Item Stats, "I" on Item changes; Item changes ran Weapon / Vitality /
    Spirit, Item Stats and the game's shop Weapon / Spirit / Vitality (review 2026-10-17)."""
    from builders.dynamics_page import ITEM_SLOTS, toolbar
    from builders.tables_pages import ITEM_SECTIONS, item_filter_chips
    chips = item_filter_chips()
    assert [f'>Tier {n}</button>' in chips for n in (1, 2, 3, 4)] == [True] * 4 and 'Tier I' not in chips
    bar = toolbar('item', 0, '')
    assert re.findall(r'data-rowf="tier" data-v="\d" aria-pressed="false">([^<]+)<', bar) == [
        'Tier 1', 'Tier 2', 'Tier 3', 'Tier 4', 'Tier 5']
    assert re.findall(r'data-rowf="cat" data-v="(\w)"', bar) == ['w', 's', 'v']
    assert [lbl for _, _, lbl in ITEM_SLOTS] == [slot for slot, _, _ in ITEM_SECTIONS] == ['Weapon', 'Spirit', 'Vitality']
    # the Stats header is a plain "Always on" (it read "Always on ▸ columns")
    assert 'columns"; color: var(--patina)' not in CSS and 'th.sumc::after' not in CSS


# ---------- 5. Game rules on a phone ----------

def test_game_rules_names_break_at_underscores_and_the_counts_ride_under_the_date(browser, tmp_path, monkeypatch):
    """A phone broke "citadel_bounty_a / oe_deny_radius" mid-word, and Changes and Last change — mostly dashes —
    took 45% of the width (review 2026-10-17)."""
    html = _rules_html(monkeypatch)
    assert '<code>citadel_<wbr>player_<wbr>spawn_<wbr>time_<wbr>max_<wbr>ramp_<wbr>1</code>' in html
    ctx, pg, errors = _open_html(browser, tmp_path, html, PHONE)
    try:
        got = pg.evaluate("""() => {
          const shown = el => getComputedStyle(el).display !== 'none';
          // a piece between two break chances never wraps inside itself
          const split = [...document.querySelectorAll('td.nm code')].flatMap(c => [...c.childNodes])
            .filter(n => n.nodeType === 3).filter(n => {
              const r = document.createRange(); r.selectNodeContents(n); return r.getClientRects().length > 1; })
            .map(n => n.textContent);
          return {split, cn: [...document.querySelectorAll('table.game-rules .cn')].some(shown),
                  under: [...document.querySelectorAll('td.lc .lc-n')].filter(shown).map(e => e.textContent),
                  heads: [...document.querySelectorAll('table.game-rules thead th')].filter(shown).map(e => e.textContent),
                  wide: document.documentElement.scrollWidth};
        }""")
        assert not got['split'] and not got['cn'] and got['wide'] <= 390
        assert got['heads'] == ['Console variable', 'Now', 'Last change']
        assert sorted(got['under']) == ['1 change', 'NEW']
        assert not errors
    finally:
        ctx.close()
    ctx, pg, errors = _open_html(browser, tmp_path, html, DESK)
    try:
        assert pg.evaluate("[...document.querySelectorAll('table.game-rules thead th')].map(e => e.textContent)") == [
            'Console variable', 'Now', 'Changes', 'Last change']
        assert not pg.evaluate("[...document.querySelectorAll('.lc-n')].some(e => getComputedStyle(e).display !== 'none')")
        assert not errors
    finally:
        ctx.close()


# ---------- 6. Hero Stats: header cards, two-line headers, growth beside a value (owner 2026-12-23) ----------

_TIP = "() => { const t = document.querySelector('.tip'); return t.classList.contains('on') ? t.innerText : null; }"


def _hero_stats(browser, tmp_path, ctx_args):
    from builders.tables_pages import heroes_table
    ctx, pg, errors = _open_html(browser, tmp_path, heroes_table(), ctx_args)
    pg.wait_for_timeout(100)
    return ctx, pg, errors


def test_a_details_column_is_narrow_and_its_header_two_lines_at_most(browser, tmp_path):
    """"With Details on, a great many columns with long names come out": 74 columns, the widest 234px."""
    ctx, pg, errors = _hero_stats(browser, tmp_path, WIDE)
    try:
        pg.click('text=Details')
        got = pg.evaluate("""() => [...document.querySelectorAll('tr.cols th.g-details')].map(t => [t.innerText,
          t.getBoundingClientRect().width, t.getBoundingClientRect().height])""")
        assert len(got) > 60 and not [g for g in got if g[1] > 86 or g[2] > 40]      # 80 here, room for CI's wider font
        assert not errors
    finally:
        ctx.close()


def test_header_names_are_centred_and_details_moves_no_row(browser, tmp_path):
    """Owner 2026-12-23: the sort arrow pushed the last line left; "Details" made the head two lines and the rows jumped;
    the header's card lay on the group's row."""
    ctx, pg, errors = _hero_stats(browser, tmp_path, WIDE)
    top = "() => document.querySelector('#hero-stats tbody tr').getBoundingClientRect().top"
    try:
        before = pg.evaluate(top)
        pg.click('text=Details')
        assert pg.evaluate(top) == before
        off = pg.evaluate("""() => [...document.querySelectorAll('tr.cols th[aria-sort]')].flatMap(t => {
          const c = t.getBoundingClientRect(), r = document.createRange(); r.selectNodeContents(t);
          const box = r.getBoundingClientRect(), mid = (c.top + c.bottom) / 2;
          return [...[...r.getClientRects()].filter(l => l.width).map(l => Math.abs((l.left + l.right) / 2 - (c.left + c.right) / 2)),
                  Math.abs((box.top + box.bottom) / 2 - mid)]; })""")
        assert len(off) > 200 and max(off) <= 1.5, max(off)
        pg.evaluate("document.querySelector('th[data-col=windup]').scrollIntoView({inline: 'center', block: 'center'})")
        pg.hover('th[data-col="windup"]')
        gap = pg.evaluate("""() => document.querySelector('#hero-stats tr.cats th').getBoundingClientRect().top
          - document.querySelector('.tip.card.on').getBoundingClientRect().bottom""")
        assert 6 <= gap <= 10 and not errors
    finally:
        ctx.close()


def test_a_header_card_by_mouse_and_keyboard_beside_the_sort(browser, tmp_path):
    ctx, pg, errors = _hero_stats(browser, tmp_path, DESK)
    try:
        th = 'th[data-col="hp_regen"]'
        pg.locator(th).scroll_into_view_if_needed()
        pg.hover(th)
        lines = [x for x in pg.evaluate(_TIP).split('\n') if x]
        assert lines[:2] == ['HP Regen (/s)', 'EBaseHealthRegen'] and 'one point of Spirit Power' in lines[2]
        assert pg.get_attribute(th, 'aria-describedby') == 'tip'
        pg.click(th)
        assert pg.get_attribute(th, 'aria-sort') == 'descending' and pg.evaluate(_TIP)       # sorted, the card still up
        pg.mouse.move(2, 2)
        assert pg.evaluate(_TIP) is None and pg.get_attribute(th, 'aria-describedby') is None
        pg.evaluate("document.querySelector('th[data-col=\"move\"]').focus()")
        assert 'EMaxMoveSpeed' in pg.evaluate(_TIP)
        pg.keyboard.press('Enter')
        assert pg.get_attribute('th[data-col="move"]', 'aria-sort') == 'descending'
        pg.keyboard.press('Escape')
        assert pg.evaluate(_TIP) is None and not errors
    finally:
        ctx.close()


def test_a_header_card_on_a_phone_opens_with_the_tap_that_sorts(browser, tmp_path):
    ctx, pg, errors = _hero_stats(browser, tmp_path, PHONE)
    try:
        pg.tap('th[data-col="dps"]')
        assert 'm_flBulletDamage' in pg.evaluate(_TIP) and pg.get_attribute('th[data-col="dps"]', 'aria-sort') == 'descending'
        box = pg.evaluate("(() => { const r = document.querySelector('.tip').getBoundingClientRect(); return [r.left, r.right]; })()")
        assert box[0] >= 0 and box[1] <= 390
        # a cell in sight clear of the sticky names: scrolled to its place a far one stood against them, and with the CI's
        # wider font the finger took the hero's link beside it
        pg.tap('td[data-col="dps_max"]')
        assert pg.evaluate(_TIP) is None and not errors
    finally:
        ctx.close()


def test_growth_is_raised_after_the_number_and_the_row_keeps_its_height(browser, tmp_path):
    """Owner 2026-12-23: "write the Spirit multipliers as a power is usually written"."""
    ctx, pg, errors = _hero_stats(browser, tmp_path, WIDE)
    try:
        got = pg.evaluate("""() => { const h = [...document.querySelectorAll('table.stats tbody tr')].map(r => r.offsetHeight);
          const out = [...document.querySelectorAll('td .grow')].filter(g => g.getClientRects().length).map(g => {
            const td = g.closest('td'), t = document.createRange(); t.selectNode(td.firstChild);
            const n = t.getBoundingClientRect(), r = g.getBoundingClientRect(), c = td.getBoundingClientRect();
            return [r.left >= n.right, r.top + r.height / 2 < n.top + n.height / 2, r.right <= c.right, r.top >= c.top]; });
          return [Math.max(...h) - Math.min(...h), out]; }""")
        assert got[0] <= 1 and len(got[1]) >= 12 and all(all(g) for g in got[1]), got
        # and it costs its column little (Bullet: 52px without it, 78 with "×0.022")
        assert pg.evaluate("document.querySelector('th[data-col=bullet_dmg]').getBoundingClientRect().width") <= 70
        assert not errors
    finally:
        ctx.close()


def test_growth_stays_beside_the_number_at_any_boons_and_has_its_history(browser, tmp_path):
    ctx, pg, errors = _hero_stats(browser, tmp_path, WIDE)
    try:
        cell = 'tr[data-search="grey talon"] td[data-col="bullet_dmg"]'
        pg.fill('input[data-boons]', '35')
        pg.wait_for_timeout(100)
        assert pg.locator(cell + ' .grow').inner_text() == '.08'          # the Boons box rewrote the whole cell
        cell = 'tr[data-search="venator"] td[data-col="spirit_resist"]'      # the value never moved, its growth did
        pg.locator(cell).scroll_into_view_if_needed()
        pg.wait_for_timeout(100)
        pg.hover(cell)
        tip = pg.locator('.hist-tip.on').inner_text()
        assert 'Added by one Spirit Power' in tip and '0.12178' in tip and 'Overall' not in tip
        assert not errors
    finally:
        ctx.close()
