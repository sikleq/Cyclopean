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
    for field in ('.boons input', '.dv-bar select', '.build-pick', '.sec-jump'):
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
