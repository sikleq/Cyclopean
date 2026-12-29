"""The temporary "Valve replies" tab (owner 2026-12-20): every post Valve developers wrote on the game's forum, not only
the fixes, and what they wrote in its Discord (owner 2026-12-29, data/discord_posts.json; a day of a channel is one row,
the source's name and link stand under the bar). Date bands, newest first (the day of a thread's newest developer post, as the forum dates it); in a band one
row per thread, the thread on the left and its developers' posts on the right, oldest first, each with its full text,
its fix mark and a link to the post. A sticky bar filters by text, fix mark, developer and board (scripts.js
`dev-posts`). Data: data/dev_posts.json (tools/import_dev_posts.py); without it neither the page nor its tab exists.

To remove the tab: this file, its step in build_site.py, `TEMP_NAV` in common.py, site/css/24-dev-posts.css,
site/js/09-dev-posts.js, tests/test_dev_posts.py, tools/import_dev_posts.py, data/dev_posts.json,
tools/fetch_discord_archive.py, tools/import_discord_posts.py, data/discord_posts.json, tests/test_discord_posts.py and
its docs lines."""
from __future__ import annotations

from collections import Counter
from datetime import datetime

from .common import DATA, esc, load_json, page, write

FILE = 'dev_posts.json'
DISCORD_FILE = 'discord_posts.json'
PAGE = 'forum/valve.html'
FORUM = 'https://forums.playdeadlock.com'
ARCHIVE = 'https://thedeadlockobservatory.com/'
FIX_WORDS = {'fixed': 'Fixed', 'coming': 'Fix coming'}


def has_posts() -> bool:
    return (DATA / FILE).exists()


def from_discord(m: dict) -> dict:
    """A Discord message in a forum post's shape: the "thread" is its channel (or the thread in it) on that day."""
    channel = f'#{m["channel"]}'
    return {'id': int(m['id']), 'thread': f'{m["channel_id"]} {m["date"][:10]}', 'href': m['href'],
            'title': m['topic'] or channel, 'author': m['author'], 'date': m['date'], 'forum': channel,
            'text': m['text'], 'fix': m['fix'], 'discord': True}


def all_posts() -> list[dict]:
    chat = load_json(DISCORD_FILE) if (DATA / DISCORD_FILE).exists() else []
    return load_json(FILE) + [from_discord(m) for m in chat]


def moment(s: str) -> datetime:
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def plural(n: int, one: str, many: str) -> str:
    return f'{n} {one if n == 1 else many}'


def bands(posts: list[dict]) -> list[tuple[str, list[list[dict]]]]:
    """[(day, [thread's posts oldest first, …]), …]: days newest first, a thread under the day of its newest post,
    threads of a day by their newest post, newest first."""
    threads: dict[int | str, list[dict]] = {}
    for p in posts:
        threads.setdefault(p['thread'], []).append(p)
    rows = [sorted(ps, key=lambda p: (moment(p['date']), p['id'])) for ps in threads.values()]
    rows.sort(key=lambda ps: (moment(ps[-1]['date']), ps[-1]['id']), reverse=True)
    out: dict[str, list[list[dict]]] = {}
    for ps in rows:
        out.setdefault(ps[-1]['date'][:10], []).append(ps)
    return sorted(out.items(), reverse=True)


def source(p: dict) -> str:
    return 'discord' if p.get('discord') else 'forum'


def fix_chip(kind: str) -> str:
    return f'<span class="dv-fix {kind}">{FIX_WORDS[kind]}</span>' if kind else ''


def thread_url(ps: list[dict]) -> str:
    """The forum's thread; on Discord the day's first message, where the talk starts."""
    if ps[0].get('discord'):
        return ps[0]['href']
    return FORUM + ps[-1]['href'].rsplit('/post-', 1)[0] + '/'


def reply(p: dict) -> str:
    when = p['date'][:10] + ' ' + p['date'][11:16]
    href, where, word = ((p['href'], 'Discord', 'message') if p.get('discord') else
                         (FORUM + p['href'], 'the forum', 'post'))
    return (f'<div class="dv-reply" data-a="{esc(p["author"])}" data-f="{esc(p["forum"])}" '
            f'data-s="{source(p)}" data-x="{p["fix"]}">'
            f'<div class="dv-head"><span class="who">{esc(p["author"])}</span>{fix_chip(p["fix"])}'
            f'<span class="when">{when}</span>'
            f'<a class="go" href="{esc(href)}" rel="noopener" '
            f'aria-label="{esc(p["author"])}\'s {word} of {when} on {where}">{word} ↗</a></div>'
            f'<p class="dv-text">{esc(p["text"])}</p></div>')


def thread(ps: list[dict]) -> str:
    """The fix mark sits on the post only: the thread's column repeated it (owner 2026-12-20)."""
    last = ps[-1]
    meta = last['forum'] if not last.get('discord') else (
        'Discord' if last['title'] == last['forum'] else f'Discord {last["forum"]}')
    return (f'<section class="dv-row"><div class="dv-t"><a class="tt" href="{esc(thread_url(ps))}" '
            f'rel="noopener">{esc(last["title"] or "(untitled)")}</a>'
            f'<div class="meta">{esc(meta)}</div></div>'
            f'<div class="dv-rs">{"".join(reply(p) for p in ps)}</div></section>')


def band_count(threads: int, posts: int) -> str:
    return f'{plural(threads, "thread", "threads")}, {plural(posts, "post", "posts")}'


def band(day: str, threads: list[list[dict]]) -> str:
    n = sum(map(len, threads))
    return (f'<div class="dv-band" id="d-{day}"><h2 class="banner sub dv-day"><span class="bt"><span class="pdate solo">{day}</span></span>'
            f'<span class="bc dv-n">{band_count(len(threads), n)}</span></h2>'
            f'{"".join(thread(ps) for ps in threads)}</div>')


def boards_html(posts: list[dict]) -> str:
    """The forum's boards and Discord's channels, each under its source, which can be chosen whole."""
    out = []
    both = len({source(p) for p in posts}) > 1
    for src, label in (('forum', 'Forum'), ('discord', 'Discord')):
        places = Counter(p['forum'] for p in posts if source(p) == src)
        options = ''.join(f'<option value="{esc(f)}">{esc(f)} ({n})</option>' for f, n in places.most_common())
        if both:
            options = (f'<optgroup label="{label}"><option value="src:{src}">All of {label} ({places.total()})</option>'
                       f'{options}</optgroup>')
        out.append(options)
    return ''.join(out)


def credit(posts: list[dict]) -> str:
    if not any(p.get('discord') for p in posts):
        return ''
    return (f'<p class="dv-credit">Discord messages from <a href="{ARCHIVE}" rel="noopener">The Deadlock Observatory</a>, '
            f'without chatter</p>')


def toolbar(posts: list[dict]) -> str:
    kinds = Counter(p['fix'] for p in posts)
    seg = ''.join(f'<button class="px-btn" data-dv-fix="{k}" aria-pressed="{"true" if not k else "false"}">'
                  f'{fix_chip(k) or "All"}<span class="count">{len(posts) if not k else kinds[k]}</span></button>'
                  for k in ('', 'fixed', 'coming'))
    authors = Counter(p['author'] for p in posts)
    devs = ''.join(f'<option value="{esc(a)}">{esc(a)} ({n})</option>'
                   for a, n in sorted(authors.items(), key=lambda x: (-x[1], x[0].lower())))
    boards = boards_html(posts)
    threads = len({p['thread'] for p in posts})
    everywhere = 'Forum and Discord' if any(p.get('discord') for p in posts) else 'All boards'
    return (f'<div class="toolbar dv-bar">'
            f'<input type="search" placeholder="Text, thread or developer…" aria-label="Search the posts" data-dv-q>'
            f'<span class="dv-seg" role="group" aria-label="Fix mark">{seg}</span>'
            f'<select data-dv-author aria-label="Developer"><option value="">All developers</option>{devs}</select>'
            f'<select data-dv-forum aria-label="Board"><option value="">{everywhere}</option>{boards}</select>'
            f'<span class="dv-count" aria-live="polite">{plural(len(posts), "post", "posts")} in '
            f'{plural(threads, "thread", "threads")}</span></div>')


def posts_html(posts: list[dict]) -> str:
    return (f'<h1 class="vh">Valve replies</h1>{toolbar(posts)}{credit(posts)}'
            f'<div class="dv-list">{"".join(band(d, ts) for d, ts in bands(posts))}</div>'
            f'<p class="dv-empty" role="status" hidden>No posts match.</p>')


def build_all() -> int:
    if not has_posts():
        return 0
    posts = all_posts()
    write(PAGE, page('Valve replies', posts_html(posts), rel='../', active='valve', wide=True,
                     description='What Valve developers wrote on the Deadlock forum and Discord.'))
    return 1
