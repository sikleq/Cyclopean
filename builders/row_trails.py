"""A History row's number with its whole way: "695 → 720" under the pointer lists every step the field ever made, in the hover
table the site's other numbers have (scripts.js `hist-tip`; owner 2026-12-24).

A row carries only the number of its field (`data-f`), the steps of each field are listed once per page in one JSON blob
(`script.trail-data`). The steps are the page's own rows (`row_rules.player_facing`), so the table never says what the
history below it does not."""
from __future__ import annotations

import json
import re

from .value_steps import Steps, _parts, overall

_MARK = re.compile(r' data-f="\d+"')


class Trails:
    """The fields of one page that moved more than once, numbered as its rows name them."""

    def __init__(self):
        self.ids: dict[str, int] = {}

    def of(self, moves: list[tuple[dict, list[dict]]], name: str) -> 'Trail':
        """The trail of one entity: `moves` = its [(patch row, player-facing changes)]."""
        return Trail(self, Steps(moves), name)

    def number(self, field: list) -> int:
        return self.ids.setdefault(json.dumps(field, ensure_ascii=False, separators=(',', ':')), len(self.ids))

    def blob(self) -> str:
        """[[title, steps, unit, overall direction]] by number; '' when no field of the page moved twice."""
        if not self.ids:
            return ''
        text = f'[{",".join(self.ids)}]'.replace('<', '\\u003c')
        return f'<script type="application/json" class="trail-data">{text}</script>'


class Trail:
    def __init__(self, page: Trails, steps: Steps, name: str):
        self.page, self.steps, self.name = page, steps, name

    def attr(self, c: dict) -> str:
        """` data-f="12"` of a row that is one of its field's two or more steps, else ''. Steps in two units have no common
        scale: no table rather than a wrong one."""
        path = str(c.get('path') or '')
        steps = self.steps.by_path.get(path, [])
        units = self.steps.units.get(path, set())
        if len(steps) < 2 or len(units) > 1:
            return ''
        old, new = _parts(c.get('old_s')), _parts(c.get('new_s'))
        if not any(s[2] == (old and old[0]) and s[3] == (new and new[0]) for s in steps):
            return ''                       # a folded or a merged row says another pair than the field's own
        n = self.page.number([f'{self.name}, {c.get("label")}', steps, next(iter(units), ''), overall(steps)])
        return f' data-f="{n}"'


def bare(rows: str) -> str:
    """Rows without their numbers, to tell whether two members' rows read the same."""
    return _MARK.sub('', rows)
