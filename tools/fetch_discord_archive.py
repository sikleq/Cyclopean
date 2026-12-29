"""Keep a local copy of the developers' Discord messages that The Deadlock Observatory archives (a fan site).

    python tools/fetch_discord_archive.py

The copy is vendor/discord_devs.json (not in git): the messages as the archive gives them. The first run walks the whole
archive back, one page every few seconds; a later run stops at the first page with nothing new, so a daily check is one
or two requests. tools/import_discord_posts.py makes the site's file from the copy.

A page that fails is asked for again a few times, then the run stops with an error and keeps the pages it has, marked
as unfinished: the next run goes on from there. An empty or malformed answer is an error, never "no messages".
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'vendor' / 'discord_devs.json'
API = 'https://thedeadlockobservatory.com/api/developer-messages'
AGENT = 'Mozilla/5.0 (compatible; Cyclopean fan site)'
PAUSE = 2.0
TRIES = 7
SAVE_EVERY = 5
NEEDED = ('id', 'time', 'name', 'url')


def ask(before: str = '') -> dict:
    query = urllib.parse.urlencode({'q': '', 'developer': '', 'from': '', 'to': '', **({'before': before} if before else {})})
    req = urllib.request.Request(f'{API}?{query}', headers={'User-Agent': AGENT, 'Accept': 'application/json'})
    for n in range(TRIES):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or n == TRIES - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if n == TRIES - 1:
                raise
        time.sleep(15 * (n + 1))
    raise RuntimeError('unreachable')


def page_of(data: dict) -> tuple[list[dict], str]:
    rows = data.get('messages')
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'the archive gave no messages: {str(data)[:200]}')
    for m in rows:
        missing = [k for k in NEEDED if not m.get(k)]
        if missing:
            raise ValueError(f'message {m.get("id")!r} has no {", ".join(missing)}')
    return rows, data.get('next') or ''


def load(path: Path) -> dict:
    if not path.exists():
        return {'resume': '', 'whole': False, 'messages': {}}
    return json.loads(path.read_text(encoding='utf-8'))


def save(path: Path, state: dict) -> None:
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8', newline='\n')
    os.replace(tmp, path)


def walk(state: dict, ask_page, keep, pause: float = PAUSE) -> int:
    """New messages into `state`: from the newest page back until a page brings nothing new, and, while the first walk
    is unfinished, on from the page where it stopped. `keep` saves the state."""
    have = state['messages']
    added = 0

    def go(cursor: str, whole: bool) -> None:
        nonlocal added
        n = 0
        while True:
            rows, after = page_of(ask_page(cursor))
            fresh = [m for m in rows if m['id'] not in have]
            have.update((m['id'], m) for m in rows)
            added += len(fresh)
            n += 1
            if whole:
                state['resume'], state['whole'] = after, not after
            if not after or (not whole and not fresh):
                return
            if n % SAVE_EVERY == 0:
                keep()
            cursor = after
            time.sleep(pause)

    try:
        if have:
            go('', False)
        if not state['whole']:
            go(state['resume'], True)
    finally:
        keep()
    return added


def main() -> int:
    state = load(OUT)
    added = walk(state, ask, lambda: save(OUT, state))
    print(f'{added} new, {len(state["messages"])} messages in the copy')
    return 0


if __name__ == '__main__':
    sys.exit(main())
