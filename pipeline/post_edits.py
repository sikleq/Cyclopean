"""Edits Valve makes to a patch-notes post after it is out (owner 2026-12-24).

Steam says when a post was last edited, never what it said before, so the old text is ours: `news.refresh` hands over
the stored text and the fetched one, and what differs goes to data/notes/edits.json. A post without text (marketing) has
none. The edits of before this file (from 2026-09-30, when the notes came under git) are read from git's history:

    python -m pipeline.post_edits     # rebuild data/notes/edits.json from git, keeping newer entries
"""
from __future__ import annotations

import json
import subprocess
from difflib import SequenceMatcher

from . import jsonio, tracker

OUT = tracker.ROOT / 'data' / 'notes' / 'edits.json'
NOTES = 'data/notes/steam.json'
SAME_LINE = 0.5            # two lines this alike are one line reworded, else one went and one came


def line_changes(old: list[str], new: list[str]) -> list[list[str | None]]:
    """[old line, new line] of every line that differs, in the post's order; None on the side that has none."""
    a, b = [' '.join(x.split()) for x in old], [' '.join(x.split()) for x in new]
    out: list[list[str | None]] = []
    for op, i1, i2, j1, j2 in SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        gone, came = a[i1:i2], b[j1:j2]
        for x in gone:
            best = max(came, key=lambda y: SequenceMatcher(a=x, b=y, autojunk=False).ratio(), default=None)
            if best is not None and SequenceMatcher(a=x, b=best, autojunk=False).ratio() >= SAME_LINE:
                came.remove(best)
                out.append([x, best])
            else:
                out.append([x, None])
        out += [[None, y] for y in came]
    return out


def edits_between(old: dict[str, dict], new: dict[str, dict], seen: str) -> list[dict]:
    """The edits of the posts both hold ({gid: post}); `seen`: the day we found the new text (YYYY-MM-DD)."""
    from .news import bbcode_lines
    out = []
    for gid, post in new.items():
        was, now = (old.get(gid) or {}).get('contents'), post.get('contents')
        if not was or not now or was == now:
            continue
        lines = line_changes(bbcode_lines(was), bbcode_lines(now))
        if lines:
            out.append({'gid': gid, 'url': post['url'], 'title': post['title'], 'seen': seen, 'lines': lines})
    return out


def load() -> list[dict]:
    return jsonio.load(OUT) if OUT.exists() else []


def add(edits: list[dict]) -> None:
    if edits:
        jsonio.dump(OUT, load() + edits, indent=1)


def _git(*args: str) -> str:
    return subprocess.run(['git', '-C', str(tracker.ROOT), *args], capture_output=True, check=True).stdout.decode('utf-8')


def from_git() -> list[dict]:
    """Every edit between two committed versions of the stored posts, oldest first."""
    revs = [ln.split() for ln in _git('log', '--reverse', '--format=%H %cs', '--', NOTES).splitlines()]
    if not revs:
        raise RuntimeError(f'no history of {NOTES}: a shallow clone?')
    out, last = [], {}
    for sha, day in revs:
        posts = {it['gid']: it for it in json.loads(_git('show', f'{sha}:{NOTES}'))}
        out += edits_between(last, posts, day)
        last = {**last, **posts}
    return out


if __name__ == '__main__':
    found = from_git()
    have = {json.dumps(e['lines']) for e in found}
    jsonio.dump(OUT, found + [e for e in load() if json.dumps(e['lines']) not in have], indent=1)
    print(f'{len(load())} edits -> {OUT.name}')
