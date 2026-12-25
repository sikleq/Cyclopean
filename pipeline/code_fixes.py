"""Bug fixes Valve shipped in the game code with no line in the patch notes (owner 2026-12-20: Siphon Bullets'
hidden stacks after a Rejuvenator revive, fixed in 6915 and in no note). They come from data/overrides/code_fixes.json,
each with its proof; a patch gets them as hidden rows of their entity, like an entity that came or went
(match.entity_events), with the days since players first reported the bug when a report is known."""
from __future__ import annotations

import json
from datetime import date

from . import tracker

OVERRIDE = tracker.ROOT / 'data' / 'overrides' / 'code_fixes.json'
PATH = '@fix'
_FIELDS = ('entity', 'build', 'label', 'proof')      # `reported` too when a report of the bug is known


def load(path=OVERRIDE) -> dict[str, list[dict]]:
    """{patch id: [fix]}; a fix without one of its fields is an error, not a row that quietly drops."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding='utf-8'))
    out = {}
    for pid, fixes in raw.items():
        if pid.startswith('_'):
            continue
        for f in fixes:
            missing = [k for k in _FIELDS if not f.get(k)]
            if missing:
                raise ValueError(f'{path.name} {pid}: a fix lacks {", ".join(missing)}: {f}')
        out[pid] = fixes
    return out


def days_between(reported: str, shipped: str) -> int:
    return (date.fromisoformat(shipped[:10]) - date.fromisoformat(reported[:10])).days


def fix_events(patch_id: str, patch_date: str, cat: dict[str, dict], fixes: dict | None = None,
               status: str = 'hidden') -> list[dict]:
    """The patch's code fixes as entity events (match.build_patch puts them on their entity and counts them).
    `status`: hidden, or unannounced in a window with no notes at all (The Broker Arrives, 6938 to 6960)."""
    out = []
    for n, f in enumerate((load() if fixes is None else fixes).get(patch_id, ())):
        e = cat.get(f['entity'])
        if e is None:
            raise ValueError(f'code_fixes {patch_id}: {f["entity"]} is not in the catalog')
        file, eid = f['entity'].split(':', 1)
        out.append({'file': file, 'id': eid, 'kind': e.get('kind'), 'owner': e.get('owner'),
                    'name': e.get('name') or eid, 'change': {
                        'key': f'{f["entity"]}:{PATH}:{n}', 'file': file, 'id': eid, 'path': PATH, 'op': 'change',
                        'cat': 'mechanic', 'label': f['label'], 'old': None, 'new': None, 'old_s': '', 'new_s': '',
                        'dir': 'changed', 'pct': None, 'grad': 5, 'status': status, 'builds': [int(f['build'])],
                        'shared': False,
                        **({'reported_days': days_between(f['reported'], patch_date)} if f.get('reported') else {})}})
    return out
