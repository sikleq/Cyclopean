"""The look lives in shared names (site/css/01-tokens-*.css), as in the owner's other sites (2026-12-23): one edit there
changes it everywhere. Colours have their guard in test_builders.py, font sizes in test_vis_type.py; here: spacing, border
widths, weights, rings, shadows, and that every name used exists."""
from __future__ import annotations

import re

import pytest

from builders.common import ROOT, site_parts

TOKENS = [p for p in site_parts('styles.css') if p.name.startswith('01-tokens-')]
RULES = [p for p in site_parts('styles.css') if not p.name.startswith('01-tokens-')]
DECL = re.compile(r'(?<![-\w])([a-z-]+)\s*:\s*([^;{}]+)')
PX = r'(?<![\w.-])-?(\d+)px\b'
# a step more is a decision, not a habit: use a neighbour, or raise this with the reason
MAX_SPACING_STEPS = 24


def _plain(css: str) -> str:
    return re.sub(r'/\*.*?\*/', '', css, flags=re.S)


def by_hand(css: str) -> list[str]:
    """Declarations that write a measure the tokens have a name for."""
    out = []
    for prop, value in DECL.findall(_plain(css)):
        if prop.startswith(('padding', 'margin')) or prop in ('gap', 'row-gap', 'column-gap'):
            bad = any(1 <= int(n) <= 39 for n in re.findall(PX, value))
        elif re.match(r'(border(-(top|right|bottom|left))?(-width)?|outline(-width)?)$', prop):
            bad = any(1 <= int(n) <= 3 for n in re.findall(PX, value))
        elif prop == 'box-shadow':
            bad = bool(re.search(r'(?<![\w-])0 0 0 [12]px |(?<![\w-])0 (2px 6px|6px 14px|8px 18px|10px 24px) (?=var|color)', value))
        elif prop in ('font', 'font-weight'):
            bad = bool(re.match(r'[1-9]00\b', value))
        else:
            bad = False
        if bad:
            out.append(f'{prop}: {value.strip()}')
    return out


@pytest.mark.parametrize('part', RULES, ids=lambda p: p.name)
def test_measures_are_named(part):
    assert by_hand(part.read_text(encoding='utf-8')) == []


def test_the_guard_sees_a_hand_written_measure():
    css = ('.a { padding: 4px var(--sp-6); margin: -8px 0; gap: 40px; border: 1px solid red; border-left: 7px solid; font: 600 var(--fs-sm)/1 x; '
           'box-shadow: inset 0 0 0 2px var(--line); } /* padding: 9px */ .b { padding: 0 var(--sp-4); font-weight: var(--fw-bold); }')
    assert [d.split(':')[0] for d in by_hand(css)] == ['padding', 'margin', 'border', 'font', 'box-shadow']


def test_every_name_used_is_declared():
    """A misspelt var() is silently nothing. Names a page sets itself (--hero, --st, --n-all) are declared in a builder,
    a script or on the element's own rule."""
    css = ''.join(_plain(p.read_text(encoding='utf-8')) for p in TOKENS + RULES)
    code = ''.join(p.read_text(encoding='utf-8') for p in [*(ROOT / 'builders').glob('*.py'), *site_parts('scripts.js'), *site_parts('map.js')])
    declared = set(re.findall(r'(?<![\w-])(--[\w-]+)\s*:', css + code)) | set(re.findall(r"setProperty\('(--[\w-]+)'", code))
    assert set(re.findall(r'var\((--[\w-]+)\)', css)) - declared == set()


def test_a_name_is_declared_once_and_spacing_names_say_their_step():
    text = ''.join(_plain(p.read_text(encoding='utf-8')) for p in TOKENS)
    names = re.findall(r'(?<![\w-])(--[\w-]+)\s*:', text)
    assert len(names) == len(set(names))
    steps = re.findall(r'--sp-(\d+):\s*(\d+)px', text)
    assert all(a == b for a, b in steps) and len(steps) <= MAX_SPACING_STEPS


def test_no_coloured_stripe_at_a_left_edge():
    """Owner 2026-12-28: "I do not like this element, it is all over the site, it is an AI's handwriting": a bar of 3px or more in a
    colour at the left of a header, a tile or a row. The colour is in the words, the number or the icon beside it."""
    import re
    from tests.helpers import site_css
    css = re.sub(r'/\*.*?\*/', '', site_css(), flags=re.S)
    bad = re.findall(r'inset (?:[3-9]|1\d)px 0 0 [^,;}]+', css)
    bad += [m for m in re.findall(r'border-(?:left|inline-start): *(?:[3-9]|1\d)px [^;}]+', css) if 'transparent' not in m]
    bad += re.findall(r'left: 0;[^}]*?width: [3-6]px;[^}]*background[^}]*', css)
    assert not bad, bad
