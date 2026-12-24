"""Take the mechanics base's list of facts into data/mechanics.json (builders/mechanics.py says what it is for).

    python tools/import_mechanics.py <list.json>                         take the list, say what the site loses by it
    python tools/import_mechanics.py --accept "weapon_damage F3" ...     the words here were read against these facts

Accept a fact only after reading it: from then on its sentences are shown until it changes again.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from builders import mechanics  # noqa: E402


def write(path: Path, text: str) -> None:
    """All or nothing: the site is built from these files."""
    part = path.with_suffix('.part')
    part.write_text(text, encoding='utf-8', newline='\n')
    os.replace(part, path)


def one_per_line(data: dict) -> str:
    """One fact a line, so a diff shows which facts moved."""
    rows = ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, separators=(",", ":"))}' for k, v in sorted(data['facts'].items()))
    head = ''.join(f'{json.dumps(k)}:{json.dumps(v, ensure_ascii=False)},\n' for k, v in data.items() if k != 'facts')
    return f'{{{head}"facts":{{\n{rows}\n}}}}\n'


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('list', nargs='?', type=Path)
    ap.add_argument('--accept', nargs='+', default=[], metavar='FACT')
    a = ap.parse_args(argv)
    if not a.list and not a.accept:
        ap.error('a list or --accept')
    if a.list:
        write(mechanics.LIST, one_per_line(mechanics.checked_list(json.loads(a.list.read_text(encoding='utf-8')))))
    data = json.loads(mechanics.LIST.read_text(encoding='utf-8'))
    listed, used = data['facts'], mechanics.used()
    seen = json.loads(mechanics.SEEN.read_text(encoding='utf-8'))
    for ref in a.accept:
        if ref not in used or listed.get(ref, [''])[0] != mechanics.OK:
            raise SystemExit(f'{ref}: the site does not use it, or it does not hold in the base; nothing accepted')
    prints = {**seen['facts'], **{ref: listed[ref][1] for ref in a.accept}}
    kept = {r: p for r, p in prints.items() if r in used}
    if kept != seen['facts']:
        write(mechanics.SEEN, one_per_line({**seen, 'facts': kept}))
    lost = {r: why for r in used if (why := mechanics.why_not(r, listed, kept))}
    print(f'build {data["build"]}: {len(listed)} facts, the site stands on {len(used)}, {len(lost)} to read again')
    for ref, why in sorted(lost.items()):
        print(f'  {ref} {why}: {", ".join(used[ref])}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
