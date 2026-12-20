"""Write data/dev_posts.json: every post Valve developers wrote on the game's forum (owner 2026-12-20, a temporary tab).

The posts come from a separate, private reading of the forum (a daily check of each developer's recent posts plus an older
copy of Bug Reports); it runs by hand and its files are not public. Its reader module is passed by path and gives the
posts (`all_posts()`) and the fix mark read from a developer's own words (`fix_kind(text)`: 'fixed', 'coming' or '').
The mark is computed here again with that same function, so a change of its rules reaches the site on the next import.
The site keeps what a developer wrote and where (a link to the post); no player's words: the reader strips quotes.

    python tools/import_dev_posts.py <path to the reader's forum_devs.py>
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'dev_posts.json'
FIX_KINDS = ('fixed', 'coming', '')
FIELDS = ('id', 'thread', 'href', 'title', 'author', 'date', 'forum', 'text', 'fix')


def load_reader(path: Path):
    spec = importlib.util.spec_from_file_location('forum_devs_reader', path)
    if spec is None or spec.loader is None:
        raise SystemExit(f'not a Python module: {path}')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ('all_posts', 'fix_kind'):
        if not callable(getattr(mod, name, None)):
            raise SystemExit(f'{path.name} has no {name}()')
    return mod


def one(p: dict, fix_kind) -> dict:
    """A post in the site's shape; a post without its id, link, author, date or text is an error of the input."""
    for key in ('post_id', 'thread_id', 'href', 'author', 'date'):
        if not p.get(key):
            raise ValueError(f'post {p.get("post_id")!r} has no {key}')
    if not str(p['href']).startswith('/threads/'):
        raise ValueError(f'post {p["post_id"]}: link {p["href"]!r} is not a forum thread')
    datetime.fromisoformat(str(p['date']).replace('Z', '+00:00'))          # raises on a date it cannot read
    text = ' '.join(str(p.get('text') or '').split())
    if not text:
        raise ValueError(f'post {p["post_id"]} has no text')
    fix = fix_kind(text)
    if fix not in FIX_KINDS:
        raise ValueError(f'post {p["post_id"]}: unknown fix mark {fix!r}')
    return {'id': int(p['post_id']), 'thread': int(p['thread_id']), 'href': p['href'],
            'title': ' '.join(str(p.get('thread_title') or '').split()), 'author': str(p['author']),
            'date': str(p['date']), 'forum': str(p.get('forum') or ''), 'text': text, 'fix': fix}


def moment(s: str) -> datetime:
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def collect(posts: list[dict], fix_kind) -> list[dict]:
    """Newest first, one entry per post id."""
    seen = {}
    for p in posts:
        row = one(p, fix_kind)
        seen[row['id']] = row
    if not seen:
        raise SystemExit('no developer posts: the reader returned nothing')
    return sorted(seen.values(), key=lambda r: (moment(r['date']), r['id']), reverse=True)


def write_all(path: Path, text: str) -> None:
    """All-or-nothing: the site build reads this file."""
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8', newline='\n')
    os.replace(tmp, path)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    reader = load_reader(Path(sys.argv[1]))
    rows = collect(reader.all_posts(), reader.fix_kind)
    write_all(OUT, json.dumps(rows, ensure_ascii=False, indent=0) + '\n')
    marks = {k: sum(r['fix'] == k for r in rows) for k in ('fixed', 'coming')}
    print(f'{len(rows)} posts by {len({r["author"] for r in rows})} developers, '
          f'{marks["fixed"]} fixed, {marks["coming"]} fix coming')
    return 0


if __name__ == '__main__':
    sys.exit(main())
