"""Write data/discord_posts.json: what Valve developers wrote in the game's Discord (owner 2026-12-29, Valve replies tab).

The messages come from the local copy of The Deadlock Observatory's archive (tools/fetch_discord_archive.py), which the
page credits; every message keeps its link to Discord. Chatter stays out (`says_something`): a message is kept when it is
about the game in a word or a number, or is long enough to stand without the question it answers. The fix mark is read by
the same function as the forum's (`fix_kind` of the reader module passed by path, see tools/import_dev_posts.py).

    python tools/import_discord_posts.py <path to the reader module>
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_dev_posts import FIX_KINDS, load_reader, write_all  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COPY = ROOT / 'vendor' / 'discord_devs.json'
OUT = ROOT / 'data' / 'discord_posts.json'
FIELDS = ('id', 'channel', 'channel_id', 'topic', 'href', 'author', 'date', 'text', 'fix')
LINK = re.compile(r'https://discord\.com/channels/\d+/(\d+)/\d+')     # the channel's number: old messages lack the field
VALVE_TIME = ZoneInfo('America/Los_Angeles')            # the forum dates its posts in this zone too
SHOW_NEW = 30
LONG = 8                                                # words: such a message reads without the question before it

MARKUP = re.compile(r'<(a?):(\w+):\d+>|<[@#][!&]?\d+>|@everyone|@here')
STAMP = re.compile(r',?\s*<t:(\d+)(?::[a-zA-Z])?>')     # Discord shows it as a time in the reader's zone
URL = re.compile(r'https?://\S+')
SURELY = re.compile(r'\b10+%')
GAME = re.compile(
    r'\b(fix(e[sd]|ing)?|bugs?|crash\w*|exploits?|hotfix\w*|patch\w*|updat\w+|builds?|client|servers?|release[sd]?|ship\w*'
    r'|nerf\w*|buff\w*|balanc\w+|tooltips?|intended|intentional|settings?|convars?|repro\w*|match(es|making)?|mmr|ranked?'
    r'|queue|hero(es)?|items?|abilit\w+|souls?|urn|lanes?|troopers?|guardians?|walkers?|patron|shrines?|mid-?boss|rejuv\w*'
    r'|jungle|camps?|zipline|parry|melee|stamina|cooldowns?|spirit|damage|dps|lifesteal|bullets?|weapons?|maps?|ui|hud'
    r'|shop|brawl|replays?|steam|fps|performance|animations?|models?|sounds?|voice)\b|\d', re.I)


def times(text: str) -> str:
    """Discord's time marks as dates in UTC; the same moment again ("in 3 hours" after the date) is left out."""
    seen: set[str] = set()

    def date(m: re.Match) -> str:
        if m[1] in seen:
            return ''
        seen.add(m[1])
        before = m[0][:m[0].index('<')]
        return before + datetime.fromtimestamp(int(m[1]), timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    return STAMP.sub(date, text)


def plain(text: str) -> str:
    """The words of a message: no Discord markup, custom emoji as their names' absence, spaces collapsed."""
    return ' '.join(MARKUP.sub(' ', times(text or '')).split())


def says_something(text: str) -> bool:
    """A bare link says nothing here (the update it opens has its own page), nor does "100%" for "surely"."""
    said = SURELY.sub(' ', URL.sub(' ', text))
    words = re.findall(r"[^\W\d_][\w'’]*", said)
    return len(words) >= LONG or (len(words) >= 2 and bool(GAME.search(said)))


def one(m: dict, fix_kind) -> dict | None:
    """A message in the site's shape, None for chatter; one without an id, author, time or Discord link is an error."""
    for key in ('id', 'name', 'time', 'url', 'channel'):
        if not m.get(key):
            raise ValueError(f'message {m.get("id")!r} has no {key}')
    link = LINK.fullmatch(str(m['url']))
    if not link:
        raise ValueError(f'message {m["id"]}: {m["url"]!r} is not a Discord link')
    text = plain(m.get('text') or '')
    if not says_something(text):
        return None
    fix = fix_kind(text)
    if fix not in FIX_KINDS:
        raise ValueError(f'message {m["id"]}: unknown fix mark {fix!r}')
    at = datetime.fromtimestamp(m['time'] / 1000, timezone.utc).astimezone(VALVE_TIME)
    return {'id': str(m['id']), 'channel': str(m['channel']), 'channel_id': link[1],
            'topic': plain(m.get('thread') or '').replace('*', ''), 'href': m['url'], 'author': str(m['name']),
            'date': at.strftime('%Y-%m-%dT%H:%M:%S%z'), 'text': text, 'fix': fix}


def collect(messages: list[dict], fix_kind) -> list[dict]:
    rows = {r['id']: r for r in (one(m, fix_kind) for m in messages) if r}
    if not rows:
        raise SystemExit('no Discord messages to show: the copy is empty or all of it is chatter')
    return sorted(rows.values(), key=lambda r: int(r['id']), reverse=True)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    if not COPY.exists():
        raise SystemExit('no local copy: run tools/fetch_discord_archive.py first')
    state = json.loads(COPY.read_text(encoding='utf-8'))
    if not state['whole']:
        raise SystemExit('the local copy is unfinished: run tools/fetch_discord_archive.py again')
    messages = list(state['messages'].values())
    rows = collect(messages, load_reader(Path(sys.argv[1])).fix_kind)
    known = {r['id'] for r in json.loads(OUT.read_text(encoding='utf-8'))} if OUT.exists() else set()
    write_all(OUT, json.dumps(rows, ensure_ascii=False, indent=0) + '\n')
    print(f'{len(rows)} of {len(messages)} messages by {len({r["author"] for r in rows})} developers')
    new = [r for r in rows if r['id'] not in known]
    print(f'{len(new)} new')
    for r in new[:SHOW_NEW]:
        print(f'{r["date"][:16]} {r["author"]}: {r["text"]} {r["href"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
