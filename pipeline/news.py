"""Official patch notes from the Steam News API (appid 1422450).

Steam announcements carry the full patch text as BBCode and start on
2024-10-24. Earlier notes (Aug–Oct 2024) exist only on the Deadlock forum and
are imported separately into data/notes/forum/*.txt.

    python -m pipeline.news     # refresh data/notes/steam.json
"""
from __future__ import annotations

import html
import json
import re
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import post_edits, tracker

APPID = 1422450
API = ('https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/'
       f'?appid={APPID}&count=500&maxlength=0&feeds=steam_community_announcements&format=json')
OUT = tracker.ROOT / 'data' / 'notes' / 'steam.json'
FORUM_DIR = tracker.ROOT / 'data' / 'notes' / 'forum'


def fetch() -> list[dict]:
    req = urllib.request.Request(API, headers={'User-Agent': 'cyclopean-site-builder'})
    with urllib.request.urlopen(req, timeout=60) as r:
        items = json.load(r)['appnews']['newsitems']
    keep = ('gid', 'title', 'url', 'date', 'contents', 'feedname')
    return [{k: it.get(k) for k in keep} for it in items]


_CHANGE_LINE = re.compile(
    r'(\bfrom\b.+\bto\b|increas|decreas|reduc|lower|raise|fixed|no longer|\bnow\b|added|removed|'
    r'changed|improved|adjusted|updated|reworked|->|→)', re.I)


def is_changelog_text(lines: list[str]) -> bool:
    """A changelog lists changes; hero reveals / event posts are prose."""
    return sum(1 for ln in lines if _CHANGE_LINE.search(ln)) >= 5


# "11-10-2024 Update", "Minor Update - 11-30-2026", "Street Brawl Hotfix - 12-19-2026", an author's follow-up
_DATED_UPDATE = re.compile(r'\b\d{2}-\d{2}-\d{4}\s+(Update|Patch|Hotfix)\b|'
                           r'\b(Update|Patch|Hotfix)\s*[-:–]?\s*\d{2}-\d{2}-\d{4}|· follow-up ', re.I)


def is_changelog_post(title: str, lines: list[str]) -> bool:
    """A changelog: five change lines, or one under a dated "MM-DD-YYYY Update" title or in an author follow-up. ONE rule
    for the text we keep (`refresh`) and the windows that open (patches.is_patch_notes): short ones read as announcements
    lost 20 forum posts (~210 changes called hidden, audit 2026-10-01), and "Minor Update - 11-30-2026" (three lines)
    lost its text here before the second rule saw it (found against deadlock.wiki, 2026-12-29)."""
    return is_changelog_text(lines) or (bool(_DATED_UPDATE.search(title)) and any(_CHANGE_LINE.search(ln) for ln in lines))


def refresh() -> list[dict]:
    items = fetch()
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else []
    by_gid = {it['gid']: it for it in old}
    by_gid.update({it['gid']: it for it in items})   # Steam only returns recent ones
    for it in by_gid.values():
        # marketing posts (hero reveals, events) keep title + link only
        if it.get('contents') and not is_changelog_post(it.get('title') or '', bbcode_lines(it['contents'])):
            it['contents'] = ''
    # Valve rewords a post without saying so: what it said before is only here (pipeline/post_edits.py)
    post_edits.add(post_edits.edits_between({it['gid']: it for it in old}, by_gid, datetime.now(timezone.utc).strftime('%Y-%m-%d')))
    merged = sorted(by_gid.values(), key=lambda it: it['date'])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    return merged


# ---- BBCode -> structured lines ------------------------------------------

@dataclass
class Section:
    title: str
    lines: list[str] = field(default_factory=list)


@dataclass
class Notes:
    title: str
    date: str          # YYYY-MM-DD (publication, UTC)
    url: str
    source: str        # steam | forum | steam-title (a post that came without text)
    sections: list[Section]

    def all_lines(self):
        for s in self.sections:
            for ln in s.lines:
                yield s.title, ln


_TAG_RE = re.compile(r'\[/?(?:\*|b|i|u|p|h\d|list|olist|url[^\]]*|img[^\]]*|previewyoutube[^\]]*|hr|strike|spoiler|quote[^\]]*|code|table|tr|td|th)\]', re.I)
_IMAGE_LINE = re.compile(r'^\{STEAM_CLAN(_LOC)?_IMAGE\}\S*$|^https?://\S+\.(jpe?g|png|gif|webp)$', re.I)
_SECTION_RE = re.compile(r'^\[\s*(.+?)\s*\]$')
# other section heads posts use: "General Changes ==", "== Gameplay ==", an all-caps line ("RANKED
# CHANGES") — they were read as notes lines (audit 2026-10-01)
_HEADING_RE = re.compile(r'^=*\s*([A-Za-z][^=]{1,60}?)\s*=+\s*$|^([A-Z][A-Z &/\-]{3,40})$')


def bbcode_lines(text: str) -> list[str]:
    t = text.replace('\\[', '\x00').replace('\\]', '\x01')
    t = re.sub(r'\[\*\]', '\n', t)
    t = re.sub(r'\[/p\]|\[br\]|\[/h\d\]|\[/list\]|\[/olist\]', '\n', t, flags=re.I)
    t = _TAG_RE.sub('', t)
    t = html.unescape(t).replace('\x00', '[').replace('\x01', ']')
    # '{STEAM_CLAN_IMAGE}/…/x.jpg' is an inline picture left after the [img] tag is stripped; a line of dashes is a
    # rule: Steam's feed writes [hr] as "------" since 2026-11-05 (two "-----" lines on the Ranked post)
    return [ln.strip() for ln in t.splitlines() if ln.strip() and not _IMAGE_LINE.match(ln.strip())
            and not _RULE_LINE.match(ln.strip())]


_RULE_LINE = re.compile(r'^[-_=*]{3,}$')


def parse_lines(lines: list[str]) -> list[Section]:
    sections = [Section('General')]
    for ln in lines:
        if _IMAGE_LINE.match(ln.strip()):
            continue
        m = _SECTION_RE.match(ln) or _HEADING_RE.match(ln.strip())
        if m:
            sections.append(Section(next(g for g in m.groups() if g).strip().title()
                                    if not _SECTION_RE.match(ln) else m.group(1).strip()))
            continue
        ln = re.sub(r'^[-•*]\s*', '', ln)
        if sections[-1].lines and not re.match(r'^[A-Z0-9"\'(]', ln) and not sections[-1].lines[-1].endswith(('.', ')')):
            # wrapped continuation of the previous bullet
            sections[-1].lines[-1] += ' ' + ln
        else:
            sections[-1].lines.append(ln)
    return [s for s in sections if s.lines]


_TITLE_DATE = re.compile(r'(\d{2})-(\d{2})-(\d{4})')


def title_date(title: str) -> str | None:
    """'Minor Update - 06-11-2026' -> '2026-06-11' (the US patch day, not the UTC post time)."""
    m = _TITLE_DATE.search(title)
    return f'{m.group(3)}-{m.group(1)}-{m.group(2)}' if m else None


_DATED_PATCH = re.compile(r'^(\d{2})-(\d{2})-(\d{4})\s+Patch:?\s*$', re.I)


def dated_chunks(lines: list[str], first: str) -> list[tuple[str, list[str]]]:
    """A post cut where a later patch starts: "[ Follow-up 2025-11-23 ]" (forum author follow-ups)
    or "03-10-2026 Patch:" (Valve appends later patches to an old post: 03-06-2026 carries the
    03-07, 03-10 and 03-21 patches — ~300 lines were matched against 03-06's builds). Chunks of one
    date join: 2025-11-21 had two "Follow-up 2025-11-23" blocks and the second was dropped (audit
    2026-10-01)."""
    chunks: dict[str, list[str]] = {first: []}
    cur = first
    for ln in lines:
        s = ln.strip()
        m = _FOLLOW_UP.match(s)
        d = _DATED_PATCH.match(s)
        if m or d:
            cur = m.group(1) if m else f'{d.group(3)}-{d.group(1)}-{d.group(2)}'
            chunks.setdefault(cur, [])
            continue
        chunks[cur].append(ln)
    return list(chunks.items())


TITLE_ONLY = 'steam-title'


def steam_notes() -> list[Notes]:
    items = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else []
    out = []
    for it in items:
        date = title_date(it['title']) or datetime.fromtimestamp(it['date'], timezone.utc).strftime('%Y-%m-%d')
        if not (it.get('contents') or '').strip():
            # an external post comes without text ("Listen up, Crumbums! Your King is here.", Rat King's
            # release, 2026-10-02): a title only — it names an unannounced build of its day, nothing more
            # (it opens no window, and it is no "own post" that would drop a follow-up of that date)
            out.append(Notes(it['title'], date, it['url'], TITLE_ONLY, parse_lines([])))
            continue
        for i, (d, chunk) in enumerate(dated_chunks(bbcode_lines(it['contents']), date)):
            if not chunk:
                continue
            title = it['title'] if i == 0 else f'{it["title"]} · follow-up {d}'
            url = it['url'] if i == 0 else f'{it["url"]}#follow-up-{d}'
            out.append(Notes(title, d, url, 'steam', parse_lines(chunk)))
    return out


NOT_CHANGELOGS = {'changelog feedback process'}
_SERVICE_LINE = re.compile(r'^(@@|Source: Steam News|Source: Official update page|View attachment)', re.I)


def forum_notes() -> list[Notes]:
    """Imported forum threads: data/notes/forum/<YYYY-MM-DD>[-n].txt, line 1 = title, line 2 = url.
    Threads whose first post only linked to Steam carry the Steam text after a
    'Source: Steam News …' line; author follow-ups follow '[ Follow-up <date> ]'."""
    out = []
    for p in sorted(FORUM_DIR.glob('*.txt')):
        raw = p.read_text(encoding='utf-8').splitlines()
        title, url, body = raw[0], raw[1], raw[2:]
        if title.strip().lower() in NOT_CHANGELOGS:
            continue
        lines = [ln for ln in body if ln.strip() and not _SERVICE_LINE.match(ln.strip())]
        # author follow-ups shipped in later builds: each becomes its own notes
        chunks = dated_chunks(lines, p.stem[:10])
        for i, (date, chunk) in enumerate(chunks):
            if not chunk:
                continue
            if i == 0:
                out.append(Notes(title, date, url, 'forum', parse_lines(chunk)))
            else:
                out.append(Notes(f'{title} · follow-up {date}', date, f'{url}#follow-up-{date}', 'forum',
                                 parse_lines(chunk)))
    return out


_FOLLOW_UP = re.compile(r'^\[\s*Follow-up\s+(\d{4}-\d{2}-\d{2})\s*\]$', re.I)


def _once(n: Notes) -> Notes:
    """A post whose text stands in it twice, whole, once (2026-03-10: 79 lines read as 158, every counter doubled; so did
    2026-03-07)."""
    for s in n.sections:
        half, odd = divmod(len(s.lines), 2)
        if half >= 2 and not odd and s.lines[:half] == s.lines[half:]:
            s.lines = s.lines[:half]
    return n


def all_notes() -> list[Notes]:
    notes = sorted(forum_notes() + steam_notes(), key=lambda n: n.date)
    # a patch Valve also posted on its own (03-21-2026) is that post, not the copy appended to an old one
    own_posts = {n.date for n in notes if ' · follow-up ' not in n.title and n.source != TITLE_ONLY}
    seen = set()
    result = []
    for n in notes:
        key = (n.date, n.title.lower())
        if key in seen or (' · follow-up ' in n.title and n.date in own_posts):
            continue
        seen.add(key)
        result.append(_once(n))
    return result


if __name__ == '__main__':
    items = refresh()
    print(f'{len(items)} announcements -> {OUT}')
