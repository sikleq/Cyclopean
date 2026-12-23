"""Heroes index: a column per role, as Hero Stats has them (the redesign the owner picked, 2026-12-23; until then one
grid of tall portraits with no role and no counters, his call of 2026-10-01). A tile is the portrait, the name over the
hero's own colour from the game (m_colorUI), a bar of the last year's changes by tag — the sums of the hero's row in
Hero changes (dynamics_page.year_counts). The eye's number and a "Buff vs nerf" switch lasted a day (owner). Under a role: the least, the average
and the most of ten numbers (STATS, YEAR). Inside a role: the game's sort names (The Doorman under D)."""
from __future__ import annotations

from .common import display_name, esc, hero_icon, icon, slug
from .dynamics_page import stripes
from .patch_strip import strip_bar

# the columns' order, fixed: by size it would move whenever a hero is added. A role not listed comes after these
ROLES = ('Mystic', 'Brawler', 'Assassin', 'Marksman', 'Healer')
OTHER = 'Other'                 # a hero the files give no role yet
# a role's table (owner 2026-12-23: three lines were too few), by group: (column of the stats table, its name, digits).
# Only what tells heroes apart: stamina, falloff or light melee are one number for nearly a whole role
STATS = ((('hp', 'Health', 0), ('hp_lvl', 'HP / boon', 0), ('hp_regen', 'Regen', 2)),
         (('dps', 'DPS', 1), ('dps_max', 'Max DPS', 1), ('clip', 'Ammo', 0)),
         (('move', 'Move speed', 1), ('sprint', 'Sprint', 1)))
YEAR = (('buff', 'Buffs, 1 year', 0), ('nerf', 'Nerfs, 1 year', 0))      # dynamics_page.year_counts


def hero_color(c) -> str | None:
    """[r, g, b] or [r, g, b, a] from heroes.vdata m_colorUI -> 'rgb(r g b)'; anything else -> None."""
    if isinstance(c, (list, tuple)) and len(c) >= 3 and all(isinstance(x, (int, float)) for x in c[:3]):
        r, g, b = (max(0, min(255, int(x))) for x in c[:3])
        return f'rgb({r} {g} {b})'
    return None


def role_of(row: dict | None) -> str:
    """"ECitadelHeroType_Mystic" or "Mystic" -> "Mystic"; none -> OTHER."""
    return str((row or {}).get('type') or '').rsplit('_', 1)[-1] or OTHER


def _portrait(hid: str, rel: str) -> str | None:
    return icon(f'heroes/card:{hid}', rel) or icon(f'heroes/vertical:{hid}', rel) or hero_icon(hid, rel)


def hero_card(h: dict, row: dict | None, rel: str, changes: dict[str, int] | None = None) -> str:
    row = row or {}
    name = display_name(h)
    href = slug(h['file'], h['id']).split('/', 1)[1]
    src = _portrait(h['id'], rel)
    img = f'<img src="{esc(src)}" alt="" loading="lazy">' if src else '<span class="noimg"></span>'
    pre = h.get('state') == 'EHeroDevState_PreRelease'
    bar = f'<i class="hg-bar" style="--st: {strip_bar(stripes(changes))}"></i>' if changes else ''
    ribbon = '<span class="hg-rib">Pre-release</span>' if pre else ''
    # the hero's colour comes from the game data, so it rides as a custom property, not a :root token
    # (an exception the owner approved on 2026-10-01)
    color = hero_color(row.get('color'))
    style = f' style="--hero: {color}"' if color else ''
    return (f'<a class="hgcard{" pre" if pre else ""}" href="{esc(href)}"{style} data-search="{esc(name.lower())}">'
            f'<span class="hg-pic">{img}</span>{ribbon}{bar}<span class="hg-nm">{esc(name)}</span></a>')


def _num(value: float, digits: int) -> str:
    s = f'{value:.{digits}f}'
    return s.rstrip('0').rstrip('.') if digits > 1 else s


def _face(value: float, got: list[tuple[float, dict]], digits: int, rel: str) -> str:
    """The number with the face of the hero who has it; none when several share it (Calico alone stood for the four
    assassins of 695 health)."""
    shown = _num(value, digits)
    who = [h for v, h in got if _num(v, digits) == shown]
    src = hero_icon(who[0]['id'], rel) if len(who) == 1 else None
    img = f'<img src="{esc(src)}" alt="{esc(display_name(who[0]))}" loading="lazy">' if src else ''
    return f'<td>{img}<b>{shown}</b></td>'


def _line(label: str, got: list[tuple[float, dict]], digits: int, rel: str, first: bool) -> str:
    values = [v for v, _ in got]
    return (f'<tr{" class=g" if first else ""}><td>{label}</td>{_face(min(values), got, digits, rel)}'
            f'<td><b>{_num(sum(values) / len(values), digits)}</b></td>{_face(max(values), got, digits, rel)}</tr>')


def _role_table(heroes: list[dict], rows: dict, rel: str, changes: dict[str, dict[str, int]] | None = None) -> str:
    """A role's least, average and most of each stat, over released heroes with the value (a stat none of them has is
    left out), and of the last year's buffs and nerfs. The role's name stands over the column, not here again (owner
    2026-12-23)."""
    released = [h for h in heroes if h.get('state') != 'EHeroDevState_PreRelease']
    lines = []
    for group in STATS:
        first = bool(lines)
        for k, label, d in group:
            got = [(v, h) for h in released
                   if (v := ((rows.get(h['id']) or {}).get('values') or {}).get(k)) is not None]
            if got:
                lines.append(_line(label, got, d, rel, first))
                first = False
    if not lines:
        return ''
    if changes:
        for i, (tag, label, d) in enumerate(YEAR):
            lines.append(_line(label, [((changes.get(h['id']) or {}).get(tag, 0), h) for h in released], d, rel, i == 0))
    return ('<table class="hr-stats"><tr><th></th><th>Min</th><th>Avg</th><th>Max</th></tr>' + ''.join(lines)
            + '</table>')


def heroes_grid_html(live: list[dict], other: list[dict], rows: dict, rel: str,
                     changes: dict[str, dict[str, int]] | None = None) -> str:
    """`changes`: {hero id: dynamics_page.year_counts} for the tiles' bars."""
    def key(h: dict) -> str:
        return ((rows.get(h['id']) or {}).get('sort_name') or display_name(h)).lower()

    by_role: dict[str, list[dict]] = {}
    for h in sorted(live, key=key):
        by_role.setdefault(role_of(rows.get(h['id'])), []).append(h)
    order = [r for r in ROLES if r in by_role] + sorted(r for r in by_role if r not in (*ROLES, OTHER))
    out = ['<div class="hroles" id="heroes-grid">']
    for role in order + ([OTHER] if OTHER in by_role else []):
        hs = by_role[role]
        cards = ''.join(hero_card(h, rows.get(h['id']), rel, (changes or {}).get(h['id'])) for h in hs)
        out.append(f'<section class="hrole" data-search-group><h2>{esc(role)}<span class="n">{len(hs)}</span></h2>'
                   f'<div class="hgrid-cards">{cards}</div>{_role_table(hs, rows, rel, changes)}</section>')
    out.append('</div>')
    # pre-release heroes (vote candidates) hide behind a switch; unreleased ones fold away
    if other:
        out.append(f'<details class="fold-group"><summary class="grid-group-title">Unreleased & hero labs '
                   f'<span class="n">{len(other)}</span></summary><div class="hgrid-cards lab">'
                   + ''.join(hero_card(h, rows.get(h['id']), rel) for h in sorted(other, key=key)) + '</div></details>')
    return ''.join(out)


def pre_release_switch(live: list[dict]) -> str:
    n = sum(1 for h in live if h.get('state') == 'EHeroDevState_PreRelease')
    if not n:
        return ''
    return (f'<label class="switch"><input type="checkbox" data-toggle-class="show-pre" data-target="#heroes-grid">'
            f'<span class="track"></span>Pre-release <span class="n">{n}</span></label>')
