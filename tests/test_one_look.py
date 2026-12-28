"""One look for one kind of element (2026-12-23): one focus ring, one panel frame, one field, one band, one section
strip on entity pages, inner scrollbars hidden until hover."""
from __future__ import annotations

import re

from builders.common import ROOT, site_parts


def _css() -> str:
    text = ''.join(p.read_text(encoding='utf-8') for p in site_parts('styles.css'))
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def _rules(css: str) -> list[tuple[str, str]]:
    return [(s.strip(), b) for s, b in re.findall(r'([^{}]+)\{([^{}]*)\}', css)]


def test_keyboard_focus_has_one_ring():
    rings = [s for s, b in _rules(_css())
             if ':focus-visible' in s and ':hover' not in s and re.search(r'(?<![-\w])outline\s*:\s*var', b)
             and '.track' not in s]
    assert rings == [':focus-visible']


def test_a_panel_has_the_square_edge_and_no_offset():
    body = next(b for s, b in _rules(_css()) if s == '.px-frame')
    assert 'border: var(--bw-2) solid var(--frame)' in body and 'margin' not in body and 'box-shadow' not in body


def test_fields_look_alike():
    rule = next(s for s, b in _rules(_css()) if 'var(--hole)' in b and '.toolbar input[type=search]' in s)
    for field in ('.boons input', '.dv-bar select', '.build-pick'):
        assert field in rule


def test_inner_scrollbars_wait_for_the_pointer():
    css = _css()
    assert '.table-scroll, .cal-year, .ep-side { scrollbar-width: thin; scrollbar-color: transparent transparent; }' in css
    assert '.table-scroll:hover, .cal-year:hover, .ep-side:hover' in css


def test_entity_pages_carry_the_section_strip_not_a_breadcrumb():
    src = (ROOT / 'builders' / 'entities_pages.py').read_text(encoding='utf-8')
    src += (ROOT / 'builders' / 'game_pages.py').read_text(encoding='utf-8')
    assert 'class="crumbs"' not in src and src.count('here=') >= 3


def test_no_second_title_above_a_strip_or_a_toolbar():
    for name in ('patches_pages', 'calendar_page', 'errata_page', 'dev_posts_page'):
        src = (ROOT / 'builders' / f'{name}.py').read_text(encoding='utf-8')
        for title in ('Patches', 'Calendar', 'Notes vs files', 'Valve replies'):
            assert f'<h1>{title}</h1>' not in src


def test_every_control_of_a_bar_is_one_height_and_one_type_size(browser):
    """Owner 2026-12-23: "bring all the buttons to one look; the search field is too big and its letters too"."""
    from builders.common import EYE_MARK
    from builders.dynamics_page import toolbar
    from builders.history_view import toolbar as hist
    from builders.render import TAG_ORDER, clear_button
    from builders.tables_pages import _toolbar, item_filter_chips
    from tests.helpers import open_inline
    facts = {'tags': set(TAG_ORDER), 'tally': {}, 'hidden': 3, 'dev': 2, 'every': 1, 'areas': {'stats', 'abil'}, 'abs': {'abilities.vdata:a', 'abilities.vdata:b'}}
    keys = [('heroes.vdata:h', 'Hero', None), ('abilities.vdata:a', 'A', None), ('abilities.vdata:b', 'B', None)]
    bars = [toolbar('hero', 2, 'Pre-release', ('Brawler',), dict.fromkeys(TAG_ORDER, 1)), toolbar('item', 2, 'Removed', totals={'buff': 0}),
            _toolbar('Hero…', details=True), _toolbar('Item…', extra=item_filter_chips(), heat_on=True),
            *(hist(facts, keys, {'heroes.vdata:h': 'stats'}, set(), False, '../', rail=r) for r in (False, True))]
    html = ''.join(bars).replace(clear_button(), clear_button().replace(' hidden', ''))
    ctx, pg, errors = open_inline(browser, html, 1600, 900)
    try:
        got = pg.evaluate("""() => [...document.querySelectorAll('main .px-btn, main .switch, main input[type=search], main .hf-ab')]
          .filter(e => e.getClientRects().length && !e.closest('.rail')).map(e => [e.className || e.type, e.getBoundingClientRect().height, getComputedStyle(e).fontSize])""")
        # the column beside a history is a list, no bar (owner 2026-12-28): its lines are of one height among themselves
        rail = pg.evaluate("() => [...document.querySelectorAll('.rail .hf-tags .px-btn, .rail .hf-areas .px-btn')].map(e => [e.getBoundingClientRect().height, getComputedStyle(e).fontSize].join())")
        assert len(rail) == 9 and set(rail) == {'26,13px'}
        assert len(got) > 40 and {g[1] for g in got} == {28}, [g for g in got if g[1] != 28]
        assert not [g for g in got if g[0] in ('px-btn', 'switch', 'search') and g[2] != '13px']
        # a tag's button is in the tag's own colour and the buttons' letters; pressed = filled with it (owner 2026-12-23)
        look = "(s) => { const b = document.querySelector(s), t = b.querySelector('.tag'); return [getComputedStyle(b).backgroundColor, getComputedStyle(t).fontSize, getComputedStyle(t, '::before').backgroundColor]; }"
        buff, nerf = pg.evaluate(look, '.rl.t-buff'), pg.evaluate(look, '.rl.t-nerf')
        assert buff[0] != nerf[0] and buff[1] == nerf[1] == '13px' and buff[2] == 'rgb(134, 201, 95)'
        pg.evaluate("document.querySelector('.rl.t-buff').setAttribute('aria-pressed', 'true')")
        assert pg.evaluate(look, '.rl.t-buff')[0] == 'rgb(134, 201, 95)'
        # a tag has no number printed; a switch shows its state without a knob
        assert pg.evaluate("[...document.querySelectorAll('.rl')].every(b => !/[0-9]/.test(b.innerText) && b.dataset.n !== undefined)")
        look = "(i) => getComputedStyle(document.querySelectorAll('.switch .track')[i]).backgroundColor"
        off = pg.evaluate(look, 0)
        pg.evaluate("document.querySelector('.switch input').click()")      # the bars are sticky: here one lies over another
        assert pg.evaluate(look, 0) != off and not errors
    finally:
        ctx.close()


def test_what_the_notes_left_out_is_a_hidden_change_everywhere():
    """Owner 2026-12-23: "not in patch notes" -> "hidden change" on the whole site."""
    import re
    from builders.common import HIDDEN_ONE, HIDDEN_WORDS, STATUS_MARK, hidden_count
    from tests.helpers import ROOT, site_js
    assert (HIDDEN_WORDS, HIDDEN_ONE) == ('Hidden changes', 'Hidden change') and STATUS_MARK['hidden'][1].startswith('Hidden change')
    assert hidden_count(1) == '1 hidden change' and hidden_count(12) == '12 hidden changes'
    code = '\n'.join(re.sub(r'(?m)#.*$|//.*$', '', p.read_text(encoding='utf-8')) for p in (ROOT / 'builders').glob('*.py')) + site_js()
    assert not re.findall(r"[^\n]*[Nn]ot in patch notes[^\n]*", code)


def test_a_button_with_a_long_title_takes_a_second_line_on_a_phone(browser):
    """2026-12-23: buttons of one height do not wrap, and the link to the update before stood out of a phone's screen."""
    from builders import archive
    from builders.patches_pages import patch_page
    from tests.helpers import open_inline
    rows = archive.index()
    i = max(range(1, len(rows) - 1), key=lambda k: len(rows[k - 1]['title']))
    html = patch_page(archive.patch(rows[i]['id']), rows[i - 1], rows[i + 1])
    links = html[html.rindex('<a class="px-btn long"', 0, html.rindex('<a class="px-btn long"')):].split('</div>')[0]
    ctx, pg, errors = open_inline(browser, f'<div class="flex">{links}</div>', 390, 844, touch=True)
    try:
        assert pg.locator('.px-btn.long').count() == 2 and pg.evaluate('document.documentElement.scrollWidth <= innerWidth') and not errors
    finally:
        ctx.close()
