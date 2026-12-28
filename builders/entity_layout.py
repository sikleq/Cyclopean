"""The three columns every entity page has (site/css/25-entity-layout.css): what it is now | its head with the curve, the
tabs, the open tab | the filter. An item's, a unit's and a Game system's; a hero has no left column since 2026-12-27, its numbers are a tab (owner: "variant
A"): their values stood in a wide box, two thirds of it empty, and the history began at the foot of the screen."""
from __future__ import annotations

from .common import esc


def page_tabs(panels: list[tuple[str, str, str]], numbers: bool = False) -> str:
    """History | Abilities (scripts.js tabs): the first with something in it is open; one alone needs no row. `numbers`: a
    screen with no room for the "Now" column gets one more tab, Stats, which shows that column (styles.css .narrow); a row
    that would hold History alone on a wide screen is there on a narrow one only (`.lone`)."""
    got = [p for p in panels if p[2]]
    lone = len(got) == 1
    if numbers:
        got.insert(1, ('t-stats', 'Stats', ''))
    row = ''.join(f'<button class="ep-tab{" on" if i == 0 else ""}{" narrow" if numbers and k == "t-stats" else ""}" data-tab="{k}" '
                  f'aria-pressed="{"false" if i else "true"}">{esc(lbl)}</button>' for i, (k, lbl, _) in enumerate(got))
    return ((f'<div class="ep-tabs{" lone" if lone else ""}">{row}</div>' if len(got) > 1 else '') + '<div class="ep-body">' + ''.join(
        f'<section class="tab-panel{" on" if i == 0 else ""}" id="{k}">{html}</section>'
        for i, (k, _, html) in enumerate(got)) + '</div>')


def columns(now: str, head: str, told: dict, panels: list[tuple[str, str, str]], cls: str = '') -> str:
    """The page's columns. `now`: `now_aside` or '' ; `told`: history_table's facts (its filter, `rail=True`)."""
    bar = told.get('bar') or ''
    side = f'<aside class="ep-filter ep-side" aria-label="Filter">{bar}</aside>' if bar else ''
    classes = ' '.join(c for c in ('ep', cls, '' if now else 'no-now', '' if side else 'no-filter') if c)
    return f'<div class="{classes}" data-open="t-history">{now}{head}{side}{page_tabs(panels, numbers=bool(now))}</div>'


def now_aside(body: str, last: list | tuple | None = None) -> str:
    """An item's, unit's or system's values today (now_values groups, a tier table) as the left column. `last`: (build,
    date) of the last build that had a removed entity: its values are of that build, and the column says so."""
    if not body:
        return ''
    title = 'Last values' if last else 'Now'
    note = f'<p class="now-note">Build {esc(last[0])}, {esc(last[1])}</p>' if last else ''
    return f'<aside class="ep-now ep-side"><div class="now-main"><h2>{title}</h2>{note}{body}</div></aside>'


def facts_line(facts: list[str]) -> str:
    """What an entity is, on its name's line: words with thin lines between (`.facts`; owner 2026-12-23), a REMOVED badge first."""
    return f'<div class="facts">{"".join(facts)}</div>' if facts else ''


def entry_head(pic: str, name: str, facts: list[str], seen: str, told: dict) -> str:
    """The head of a page that is no hero's: the icon, the name with its facts on one line,
    "First seen", the curve."""
    from .history_view import head_strip
    return f'<div class="hero-head">{pic}<div class="hh-id"><h1>{esc(name)}</h1>{facts_line(facts)}</div>{seen}{head_strip(told)}</div>'
