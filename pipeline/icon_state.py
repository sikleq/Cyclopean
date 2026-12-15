"""Which game build the pictures in `icons/` come from, and whether they are allowed to lag behind the data.

The pictures are cut from the game installed on the maintainer's PC (tools/extract_icons.py), the data comes from the
tracker on GitHub. When Valve ships a hero before Steam has updated that PC, the data knows the hero and the pictures
do not yet: CI went red for hours (Nurse Harrow, 2026-10-21). `icons/build.json` records the build the pictures were
cut from, so a check can tell "art not here yet" (pictures older than the data, for a few days) from "art lost"
(pictures as new as the data, or lagging for longer than GRACE_DAYS)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'icons' / 'build.json'
GRACE_DAYS = 3


def write(build: int, today: date | None = None, path: Path = STATE) -> None:
    """Record that the pictures were cut from the installed game's `build` (called by extract_icons)."""
    body = {'build': int(build), 'date': (today or date.today()).isoformat()}
    path.write_text(json.dumps(body, indent=1) + '\n', encoding='utf-8', newline='\n')


def lagging(data_build: int, data_day: str, path: Path = STATE) -> bool:
    """True while missing art is expected: the pictures come from an older build than the data, and the data's
    day is at most GRACE_DAYS after the day the pictures were cut. No record = strict (never excuse)."""
    if not path.exists():
        return False
    state = json.loads(path.read_text(encoding='utf-8'))
    if int(state['build']) >= int(data_build):
        return False
    gap = date.fromisoformat(data_day[:10]) - date.fromisoformat(state['date'])
    return gap.days <= GRACE_DAYS


def data_position() -> tuple[int, str]:
    """(build, day) of the committed data: the newest build entities.json was made from and its date."""
    ents = json.loads((ROOT / 'data' / 'entities.json').read_text(encoding='utf-8'))
    heroes = json.loads((ROOT / 'data' / 'tables' / 'heroes.json').read_text(encoding='utf-8'))
    return int(ents['build']), str(heroes['date'])
