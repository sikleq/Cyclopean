"""What each number of an ability's or item's card was before: the steps of its field in the History tab's own rows, for the
hover table every other number of the site has (scripts.js `hist-tip`; owner 2026-12-24: "hover the values of the Abilities
tab and see how they changed too").

A card's value is a property (`m_mapAbilityProperties.<prop>.m_strValue`), what Spirit adds to it is that property's scale, a
tier's bonus is found by the row's label ("T2: Slow Duration"). Steps come from the patches, so they agree with the history
below; a hidden step carries the eye."""
from __future__ import annotations

import re

from .common import esc, json_attr
from .render import not_in_notes

DIGITS = 4
_NUMBER = re.compile(r'^([-−+]?[\d,]*\.?\d+)\s*([a-z%/]*)$')
_SCALE = '.m_subclassScaleFunction.m_flStatScale'


def _parts(text) -> tuple[float, str] | None:
    """("-1.25s") -> (-1.25, 's'); None for a dash or words."""
    m = _NUMBER.match(str(text or '').strip())
    return (float(m.group(1).replace('−', '-').replace(',', '')), m.group(2)) if m else None


def overall(steps: list[list]) -> str:
    """The side of a field's whole way, from a step that has one: a cooldown that fell is a buff, so 30 → 27 → 29 is one."""
    if not steps or steps[0][2] is None or steps[-1][3] is None:
        return 'changed'
    up = next(((s[3] > s[2]) == (s[4] == 'buff') for s in steps
               if s[4] != 'changed' and None not in (s[2], s[3]) and s[2] != s[3]), None)
    first, last = steps[0][2], steps[-1][3]
    if up is None or first == last:
        return 'changed'
    return 'buff' if (last > first) == up else 'nerf'


class Steps:
    """The steps of one entity's fields: `moves` = its [(patch row, changes)] (entities_pages._history), oldest first."""

    def __init__(self, moves: list[tuple[dict, list[dict]]] | None):
        self.by_path: dict[str, list[list]] = {}
        self.by_label: dict[str, list[list]] = {}
        self.units: dict[str, set[str]] = {}
        for row, changes in sorted(moves or [], key=lambda m: m[0]['date']):
            for c in changes:
                path, label = str(c.get('path') or ''), str(c.get('label') or '')
                for key, into in ((path, self.by_path), (label, self.by_label)):
                    step = self._step(row, c, key)
                    if step and key:
                        into.setdefault(key, []).append(step)

    def _step(self, row: dict, c: dict, key: str) -> list | None:
        old, new = _parts(c.get('old_s')), _parts(c.get('new_s'))
        if not old and not new or (old and new and old == new):
            return None
        self.units.setdefault(key, set()).update(p[1] for p in (old, new) if p and p[0])
        side = c.get('dir') if c.get('dir') in ('buff', 'nerf') else 'changed'
        builds = c.get('builds') or [None]
        return [builds[-1], row['date'][:10], old[0] if old else None, new[0] if new else None, side, int(not_in_notes(c))]

    def attrs(self, key: str, title: str, grow: str = '', by_label: bool = False) -> str:
        """The value's attributes for the hover table, '' when it never moved. Steps in two units ("20%" then "0.2") have no
        common scale: no table rather than a wrong one."""
        steps = (self.by_label if by_label else self.by_path).get(key, [])
        units = self.units.get(key, set())
        if len(units) > 1:
            steps = []
        more = self.by_path.get(grow, []) if grow else []
        if not steps and not more:
            return ''
        unit = next(iter(units), '')
        return (json_attr('data-hist', steps) + (json_attr('data-grow', more) if more else '')
                + f' data-title="{esc(title)}" data-digits="{DIGITS}" data-odir="{overall(steps)}"' + (f' data-unit="{esc(unit)}"' if unit else ''))

    def prop(self, prop: str, title: str) -> str:
        base = f'm_mapAbilityProperties.{prop}'
        return self.attrs(f'{base}.m_strValue', title, f'{base}{_SCALE}')

    def tier(self, tier: int, label: str, title: str) -> str:
        return self.attrs(f'T{tier}: {label}', title, by_label=True)

    def last(self, prop: str) -> float | None:
        """The value the last step left, to be compared with the card's (tests)."""
        got = self.by_path.get(f'm_mapAbilityProperties.{prop}.m_strValue')
        return got[-1][3] if got and len(self.units.get(f'm_mapAbilityProperties.{prop}.m_strValue', ())) < 2 else None


def tier_html(text: str, tier: int, bonuses: list[dict], steps: Steps | None, name: str) -> str:
    """A tier's words with each number that ever moved open to the pointer: "+100 Damage" → the 100. A number is found by the
    bonus's value; one the text writes in another way stays plain."""
    if not steps:
        return esc(text)
    spans: list[tuple[int, int, str]] = []
    for b in bonuses:
        at = steps.tier(tier, b['label'], f'{name}, T{tier} {b["label"]}')
        num = _parts(b.get('value'))
        if not at or not num:
            continue
        shown = re.escape(f'{abs(num[0]):g}')
        m = next((m for m in re.finditer(rf'[-−+]?(?<![\d.]){shown}(?![\d.]\d|\d)(?:{re.escape(num[1])})?', text)
                  if not any(a < m.end() and m.start() < b_ for a, b_, _ in spans)), None)
        if m:
            spans.append((m.start(), m.end(), at))
    out, i = '', 0
    for a, z, at in sorted(spans):
        out += f'{esc(text[i:a])}<b class="has-hist" tabindex="0"{at}>{esc(text[a:z])}</b>'
        i = z
    return out + esc(text[i:])
