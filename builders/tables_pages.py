"""Stats tables (heroes, units & buildings): current value in every cell,
hover a cell with a dot for its full change history."""
from __future__ import annotations

from typing import Callable

from .common import entity_icon, esc, hero_icon, json_attr, load_json, page, pretty_id, section_tabs, write
from .stat_heads import DETAIL_GROUPS, DETAILS, GROUPS, UNUSED
from .value_notes import note_parts


# Hero table layout: the group header gives the context, so column headers stay short ("+/boon" under Vitality, two
# lines at most); the header's card says the full name, the field in the game files and what the number means
# (stat_heads.py, the one table of those words). Niche numbers and the files' own (spread, recoil, zoom...) sit in the
# Details groups, hidden until asked for. The user's sheet's (docs/reference/hero-stats-sheet.md) core columns are all
# here; its derived ones (per-level tables) live on the hero pages.
HERO_LAYOUT = tuple((group, tuple((h.key, h.short) for h in heads)) for group, heads in GROUPS)


def _group_rank(c: dict) -> int:
    """The main groups, the Details ones, the columns nobody fills today, the ones the layout does not know (a stable
    sort: one header per group, the layout's order inside it)."""
    return {UNUSED: 2, DETAILS: 3}.get(c['group'], int(c['group'] in DETAIL_GROUPS))


def laid_out(cols: list[dict], layout) -> list[dict]:
    """Columns in display order with their display group and short header; a column the
    layout does not know yet (new in the data) is never dropped: it goes to Details."""
    by_key = {c['key']: c for c in cols}
    out, seen = [], set()
    for group, entries in layout:
        for key, short in entries:
            if key in by_key:
                out.append({**by_key[key], 'group': group, 'short': short})
                seen.add(key)
    out += [{**c, 'group': DETAILS} for c in cols if c['key'] not in seen]
    return sorted(out, key=_group_rank)


def _fmt(v, digits: int) -> str:
    if v is None:
        return '<span class="dash">—</span>'
    s = f'{v:.{max(digits, 0)}f}'
    if '.' in s:
        s = s.rstrip('0').rstrip('.')
    return s


YES_NO = {1: 'yes', 0: 'no'}


def _shown(v, c: dict) -> str:
    """The cell's text: a number at the column's digits, a flag as the change rows print it ("Can Zoom yes")."""
    return YES_NO.get(v, '') if c.get('kind') == 'flag' and v is not None else _fmt(v, c['digits'])


def as_read(row: dict, cols: list[dict]) -> dict:
    """The row with the flags' steps in words and the shares of 1 as percents, in the values and in their steps, as the
    change rows print the same fields ("Move Speed while Shooting 55% → 70%")."""
    values, hist = dict(row['values']), dict(row['history'])
    for c in cols:
        key, kind = c['key'], c.get('kind')
        if kind == 'share' and values.get(key) is not None:
            values[key] = round(values[key] * 100, 4)
        turn = {'share': lambda v: round(v * 100, 4), 'flag': lambda v: YES_NO.get(v, v)}.get(kind)
        if turn and hist.get(key):
            hist[key] = [[*s[:2], *(v if v is None else turn(v) for v in s[2:4]), *s[4:]] for s in hist[key]]
    return {**row, 'values': values, 'history': hist}


def _same_shown(a, b, digits: int) -> bool:
    """Two values the column prints the same (numbers at its digits; anything else as text)."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return _fmt(a, digits) == _fmt(b, digits)
    return a == b


RECENT_DAYS = 45      # the corner dot marks values changed this recently; older history is on hover only


def _recent_cutoff(as_of: str | None) -> str:
    from datetime import date, timedelta
    if not as_of:
        return '9999'
    return (date.fromisoformat(as_of[:10]) - timedelta(days=RECENT_DAYS)).isoformat()


def non_empty(cols: list[dict], rows: list[dict]) -> list[dict]:
    """Columns with at least one value in these rows (a category's table drops the others)."""
    return [c for c in cols if any(r['values'].get(c['key']) is not None for r in rows)]


def hist_attrs(hist: list | None, digits: int, title: str, cutoff: str,
               odir: str | None = None) -> tuple[list[str], str]:
    """(classes, attributes) of a value with a change history: the hover table's data, a corner notch
    when it changed lately. A step the column's rounding cannot show is not a change to a reader (Max
    DPS 122.925 -> 122.9251 sat in Abrams' history, 2026-10-03). A step may carry its direction as a
    fifth element and `odir` the whole history's (Item Stats: semantics.direction, as on the item's
    page); without them scripts.js judges by the column's polarity."""
    hist = [h for h in hist or [] if not _same_shown(h[2], h[3], digits)]
    if not hist:
        return [], ''
    cls = ['has-hist'] + (['recent'] if str(hist[-1][1])[:10] >= cutoff else [])
    extra = f' data-odir="{esc(odir)}"' if odir else ''
    return cls, json_attr('data-hist', hist) + f' data-title="{esc(title)}"' + extra


def directed(row: dict, paths: dict[str, str], kind: str) -> dict:
    """The row with each step of its histories directed as the entity pages' tags are: semantics.direction
    on the game field the column reads (`paths`), the step's fifth element, and the whole history's as
    `odir`. Item Stats does it in its pipeline; Hero and Unit Stats left it to the tooltip's polarity rule,
    which the tags do not share for every field (a weapon's gravity, a camp's bounty: review 2026-10-05).
    A computed column (DPS, reload) has no field: scripts.js keeps the column's polarity for it."""
    from pipeline.semantics import direction
    history, odir = {}, {}
    for key, steps in (row.get('history') or {}).items():
        path = paths.get(key)
        if not path or not steps:
            history[key] = steps
            continue
        history[key] = [[*h[:4], direction(path, h[2], h[3], kind)[0]] for h in steps]
        first, last = steps[0][2], steps[-1][3]
        if isinstance(first, (int, float)) and isinstance(last, (int, float)):
            odir[key] = direction(path, first, last, kind)[0]
    return {**row, 'history': history, 'odir': odir}


def hero_paths() -> dict[str, str]:
    """Hero Stats column -> the game field it reads (pipeline.hero_table.Col.path)."""
    from pipeline.hero_table import COLUMNS
    return {c.key: c.path for c in COLUMNS if c.path}


MELEE_KEYS = ('light_every', 'melee_angle')     # columns read from the melee ability


def heroes_data() -> dict:
    """data/tables/heroes.json with every history directed and its steps the notes left out marked (stat_eyes), none of
    them up to the hero's arrival, and what Spirit Power adds beside the stat it raises (`with_growth`): the Hero Stats
    table and the hero pages' stat tiles read the same steps."""
    from pipeline.hero_table import COLUMNS, GROWTH
    from .stat_eyes import mark_row
    t = load_json('tables/heroes.json')
    grown = {k: f'm_mapScalingStats.{k.removeprefix(GROWTH)}.flScale' for h in t['heroes'] for k in h.get('values') or {}
             if k.startswith(GROWTH)}
    paths = {**hero_paths(), **grown}
    reads = {**grown, **{c.key: c.reads for c in COLUMNS if c.path}}

    def one(h: dict) -> dict:
        since = (h.get('released') or [None])[0]
        row = mark_row(directed(h, paths, 'hero'), [f'heroes.vdata:{h["id"]}', _weapon_key(h.get('weapon'))], reads, since)
        if h.get('melee'):             # the melee ability's own numbers: its rows answer for them, not the gun's
            own = {k: v for k, v in directed(h, paths, 'hero')['history'].items() if k in MELEE_KEYS}
            marked = mark_row({'history': own}, [_weapon_key(h['melee'])], reads, since)['history']
            row = {**row, 'history': {**row['history'], **marked}}
        alt = h.get('alt')
        if alt:                        # the alt fire's own gun
            row = {**row, 'alt': mark_row(alt, [_weapon_key(alt.get('weapon'))], reads, since)}
        return with_growth(row)
    return {**t, 'heroes': [one(h) for h in t['heroes']]}


# the growth of a stat that is itself a share of 1 (the reload's time scale) reads as a percent: "-0.0065" in a column of
# seconds was not seconds
_SHARES = frozenset({'EReloadSpeed'})


def with_growth(row: dict) -> dict:
    """The row with `grow`: column -> {'now': what one Spirit Power adds to it today or None, 'history': its steps}. A stat
    the hero raises from no starting number reads 0, as on the game's own panel (Venator's resists stood as dashes, owner
    2026-12-23); a hero without the growth keeps the dash: the files give it no such stat."""
    from pipeline.hero_table import COLUMNS, GROWTH
    values, hist = row.get('values') or {}, row.get('history') or {}
    grow, zeros = {}, {}
    for c in COLUMNS:
        key = GROWTH + c.scaling_stat
        if not c.scaling_stat or key not in values:
            continue
        steps = hist.get(key) or []
        if c.scaling_stat == 'ERoundsPerSecond':
            # the panel's own wording of Fire Rate's growth, not a gain beside it (mechanics base, spirit_scaling F54 /
            # F55): no eye where the notes gave Fire Rate's step
            told = {s[0] for s in hist.get(GROWTH + 'EFireRate') or [] if len(s) < 6}
            steps = [s[:5] if s[0] in told else s for s in steps]
        if c.scaling_stat in _SHARES:
            steps = [[*s[:2], *(v if v is None else f'{v * 100:g}%' for v in s[2:4]), *s[4:]] for s in steps]
        grow[c.key] = {'now': values[key], 'history': steps}
        if values[key] is not None and values.get(c.key) is None:
            zeros[c.key] = 0.0
    return {**row, 'values': {**values, **zeros}, 'grow': grow}


def _weapon_key(wid: str | None) -> str:
    return f'abilities.vdata:{wid}' if wid else ''


def unit_paths() -> dict[str, str]:
    """Unit Stats column -> its first candidate field (the fields moved, their names did not change sense)."""
    from pipeline.unit_table import COLUMNS
    return {key: paths[0] for key, _, _, paths, *_ in COLUMNS}


def _head_label(c: dict, rel: str) -> str:
    """The header's text; an item column also shows the game's property icon and its unit
    ("Weapon Damage %", "Cooldown s"), so the cells can stay plain numbers."""
    from .hero_page import prop_icon
    pic = prop_icon(c['css'], rel) if c.get('css') else ''
    unit = f' <span class="u">{esc(c["unit"])}</span>' if c.get('unit') else ''
    # a stat_heads header breaks where its "|" stands: two short lines, never where the browser likes
    return f'{pic}{esc(c.get("short") or c["label"]).replace("|", "<br>")}{unit}'


def _head_card(c: dict) -> str:
    """The header's card (scripts.js tooltip): the full name; a Hero Stats column also its field in the game files and what
    the number means, where it is known."""
    short = c.get('short')
    if c.get('field'):
        what = f' data-what="{esc(c["what"])}"' if c.get('what') else ''
        return f' data-tooltip="{esc(c["label"])}" data-field="{esc(c["field"])}"{what}'
    return f' data-tooltip="{esc(c["label"])}"' if short and short != c['label'] else ''


def _power(v: float) -> str:
    """0.122 -> ".122": the "×0.122" of the game's panel made a Bullet column half as wide again (owner 2026-12-23)."""
    s = f'{v:.3g}'
    return s.replace('0.', '.', 1) if s.startswith(('0.', '-0.')) else s


def _growth(grow: dict | None, title: str, cutoff: str, hcls: list[str], hattrs: str) -> tuple[str, list[str], str]:
    """(html, classes, attributes) of a cell whose stat Spirit Power raises: ".122" raised after the number, as a power is
    written (three significant digits, as on the game's panel), its steps a second list in the cell's own history card."""
    if not grow:
        return '', hcls, hattrs
    now, steps = grow.get('now'), grow.get('history') or []
    html = f'<span class="grow">{_power(now)}</span>' if now is not None else ''
    if steps:
        if not hcls:                                # only the growth moved: the card has the one list
            hcls, hattrs = ['has-hist'], f' data-hist="[]" data-title="{esc(title)}"'
        if str(steps[-1][1])[:10] >= cutoff and 'recent' not in hcls:
            hcls = [*hcls, 'recent']
        hattrs += json_attr('data-grow', steps)
    return html, hcls, hattrs

def render_table(cols: list[dict], rows: list[dict], name_cell: Callable[[dict], str], name_title: str,
                 extra_cls: Callable[[dict, dict], list[str]] | None = None, as_of: str | None = None,
                 row_cls: Callable[[dict], str] | None = None, table_id: str = '',
                 section_of: Callable[[dict], str | tuple[str, str]] | None = None,
                 cell_attrs: Callable[[dict, dict], str] | None = None,
                 row_attrs: Callable[[dict], str] | None = None,
                 cells_by_key: dict[str, Callable[[dict, dict, str], str]] | None = None,
                 group_cls: dict[str, str] | None = None, rel: str = '../', table_attrs: str = '') -> str:
    """`cells_by_key`: a column whose cell is not one number (items: the stats as chips, the effects,
    what an item builds from and into) — builder(row, column, cutoff) -> '<td…>'. A column's own `cls`
    goes on its header and cells, a group's (`group_cls`) on its group header; a `lazy` column has no
    cells (scripts.js builds them). `section_of` -> a band row before each new section: its label, or
    (label, row attributes). The box hugs the table at the page's left edge (styles.css `.table-fade`).
    `table_attrs`: extra attributes of the <table> (Item Stats' data-heat-by)."""
    cutoff = _recent_cutoff(as_of)
    groups: list[list] = []
    for c in cols:
        if groups and groups[-1][0] == c['group']:
            groups[-1][1] += 1
        else:
            groups.append([c['group'], 1])
    first_of_group = {cols[sum(n for _, n in groups[:i])]['key'] for i in range(len(groups))}
    # every other column group gets a faint tint so the eye keeps its place in 46 columns
    odd_groups = {g for i, (g, _) in enumerate(groups) if i % 2}
    group_cls = group_cls or {}

    def gcls(group: str) -> str:
        return ((' g-details' if group in DETAIL_GROUPS else '')
                + (f' {group_cls[group]}' if group_cls.get(group) else ''))
    # the group's name in a span of its own: sticky inside its header, it stays in sight while the group runs off
    # either edge (a phone showed an empty band over Weapon's 14 columns; review 2026-10-17)
    cat_row = ('<tr class="cats"><th class="name"></th>' + ''.join(
        f'<th colspan="{n}" class="cat{gcls(g)}" data-group="{esc(g)}"><span class="cl">{esc(g)}</span></th>'
        for g, n in groups) + '</tr>')

    def cell_cls(c: dict) -> list[str]:
        return ((['grp-start'] if c['key'] in first_of_group else [])
                + (['g-details'] if c['group'] in DETAIL_GROUPS else [])
                + (['g-odd'] if c['group'] in odd_groups else []) + ([c['cls']] if c.get('cls') else []))

    def head(c: dict) -> str:
        parts = (['grp-start'] if c['key'] in first_of_group else []) + gcls(c['group']).split()
        cls = ' '.join(dict.fromkeys(parts + ([c['cls']] if c.get('cls') else [])))
        nosort = ' data-nosort' if c.get('nosort') else ''
        # a lazy column has no cells in the page: scripts.js builds them from the row's chips on demand
        lazy = f' data-cell-cls="{" ".join(cell_cls(c))}"' if c.get('lazy') else ''
        return (f'<th data-col="{esc(c["key"])}" data-group="{esc(c["group"])}" class="{cls}"{_head_card(c)}{nosort}{lazy}>'
                f'{_head_label(c, rel)}</th>')
    col_row = (f'<tr class="cols"><th class="name" data-col="name">{esc(name_title)}</th>'
               + ''.join(head(c) for c in cols) + '</tr>')
    body: list[str] = []
    last_section: list[str | None] = [None]
    cells_by_key = cells_by_key or {}
    for r in rows:
        cells = [name_cell(r)]
        for c in cols:
            if c.get('lazy'):
                continue
            if c['key'] in cells_by_key:
                cells.append(cells_by_key[c['key']](r, c, cutoff))
                continue
            v = r['values'].get(c['key'])
            cls = cell_cls(c)
            if extra_cls:
                cls += extra_cls(r, c)
            attrs = (f' data-col="{esc(c["key"])}" data-sort="{"" if v is None else esc(v)}" data-pol="{int(c["pol"])}"'
                     f' data-digits="{int(c["digits"])}"')
            if cell_attrs:
                attrs += cell_attrs(r, c)
            tint = COLUMN_TINT.get(c['key'])
            if tint:
                cls.append(tint)
            if v == 0 and isinstance(v, (int, float)):
                cls.append('zero')                  # a zero reads quieter than a number (Sloppy's regen 0)
            title = f'{r["name"]} · {c["label"]}'
            hcls, hattrs = hist_attrs(r['history'].get(c['key']), c['digits'], title, cutoff,
                                      (r.get('odir') or {}).get(c['key']))
            grown, hcls, hattrs = _growth((r.get('grow') or {}).get(c['key']), title, cutoff, hcls, hattrs)
            cls += hcls + (['grown'] if grown else [])
            attrs += hattrs
            ncls, note = note_parts(r.get('id', ''), c['key'], v)
            cls += [ncls] if ncls else []
            cells.append(f'<td class="{" ".join(cls)}"{attrs}>{_shown(v, c)}{grown}{note}</td>')
        if section_of:
            sec = section_of(r)
            label, sattrs = sec if isinstance(sec, tuple) else (sec, '')
            if label != last_section[0]:
                last_section[0] = label
                body.append(f'<tr class="sec"{sattrs}><td class="name">{label}</td>'
                            f'<td class="sec-fill" colspan="{len(cols)}"></td></tr>')
        rc = f' class="{row_cls(r)}"' if row_cls and row_cls(r) else ''
        ra = row_attrs(r) if row_attrs else ''
        body.append(f'<tr{rc}{ra} data-search="{esc(r["name"].lower())}">' + ''.join(cells) + '</tr>')
    # the fade on the right edge says "more columns this way" until the table is scrolled to its end
    tid = f' id="{esc(table_id)}"' if table_id else ''
    return (f'<div class="table-fade"><div class="table-scroll"><table class="stats"{tid}{table_attrs}><thead>{cat_row}{col_row}</thead>'
            f'<tbody>{"".join(body)}</tbody></table></div></div>')


def filters_fold(inner: str) -> str:
    """A table's or a matrix's bar after its search box: on a phone (≤ 600px) all of it folds behind one "Filters"
    disclosure that counts what differs from the page's start ("Filters (2 active)", scripts.js tb-fold); a desktop
    sees the controls as before (`.tb-opts` is `display: contents`). Hero changes' bar took ~440px of an 844px screen,
    Item Stats' ~400px, before the first row (review 2026-10-17). A <details> outside the controls: it opens without
    scripts, with the keyboard, and a fold keeps every switch's state (the controls only hide)."""
    return ('<details class="tb-fold"><summary class="px-btn">Filters <span class="tb-n"></span></summary></details>'
            f'<div class="tb-opts">{inner}</div>')


def _toolbar(placeholder: str, details: bool = False, extra: str = '', heat_on: bool = False) -> str:
    more = ('<button class="px-btn" data-toggle-class="show-details" data-target=".table-scroll">Details</button>'
            if details else '')
    # the corner notch explained once, at the end of the bar (advisor round 4: "recent" had no legend), in as few words
    # as say it (owner 2026-12-23: the "hover a value for its history" half is gone, the dotted underline says it)
    legend = f'<span class="chip legend-hist">changed within {RECENT_DAYS} days</span>'
    checked = ' checked' if heat_on else ''
    # not sticky: stuck, it covered the table's own sticky header (a third of a phone screen)
    return ('<div class="toolbar tbl-bar">'
            f'<input type="search" placeholder="{esc(placeholder)}" data-search-target="table.stats tbody tr:not(.sec)">'
            + filters_fold(f'<span class="sep"></span><label class="switch"><input type="checkbox" data-heatmap{checked}>'
                           f'<span class="track"></span>Heatmap</label>{more}{extra}<span class="sep"></span>{legend}')
            + '</div>')


MAX_BOONS = 35            # levels 2-36 each give a boon (heroes.vdata m_mapLevelInfo)
# a column's value at N boons = base + N x its per-boon column (DPS grows with the bullet's damage)
BOON_PER = {'hp': 'hp_lvl', 'bullet_dmg': 'bullet_dmg_lvl', 'light_melee': 'melee_lvl',
            'bullet_resist': 'bullet_resist_lvl', 'spirit_resist': 'spirit_resist_lvl'}
# numbers tinted by what they are, as Sloppy tints HP green and mana blue
COLUMN_TINT = {'hp': 'tint-vit', 'hp_lvl': 'tint-vit', 'hp_regen': 'tint-vit', 'dps': 'tint-wpn', 'dps_max': 'tint-wpn',
               'bullet_dmg': 'tint-wpn', 'bullet_dmg_lvl': 'tint-wpn', 'bullet_dmg_max': 'tint-wpn',
               'spirit_lvl': 'tint-spi', 'spirit': 'tint-spi'}


def boon_attrs(r: dict, c: dict) -> str:
    vals = r['values']
    key = c['key']
    if key in BOON_PER and vals.get(key) is not None and vals.get(BOON_PER[key]):
        return f' data-per="{vals[BOON_PER[key]]}"'
    if key == 'heavy_melee' and vals.get('heavy_melee') and vals.get('light_melee') and vals.get('melee_lvl'):
        # the heavy melee grows by the light one's boon step × heavy / light: 1.58 × 116 / 50 = 3.67 a boon, 244 at 35
        # boons, not 171 (mechanics base melee_parry F5, build 6916)
        return f' data-per="{vals["melee_lvl"] * vals["heavy_melee"] / vals["light_melee"]:.6g}"'
    if key == 'dps' and vals.get('dps') and vals.get('bullet_dmg') and vals.get('bullet_dmg_lvl'):
        return f' data-per="{vals["dps"] * vals["bullet_dmg_lvl"] / vals["bullet_dmg"]:.6g}"'
    return ''


# the alternate fire's numbers with a column of their own (its clip and reload are the gun's)
ALT_SHOWN = ('dps', 'bullet_dmg', 'bps', 'ammo_shot', 'bullet_speed')


def with_alt(row: dict) -> dict:
    """The hero's row with its alternate fire's numbers and steps beside its own, under "a." keys."""
    alt = row.get('alt') or {}
    pick = lambda kind: {f'a.{k}': v for k, v in (alt.get(kind) or {}).items() if k in ALT_SHOWN}     # noqa: E731
    return {**row, 'values': {**(row.get('values') or {}), **pick('values')},
            'history': {**(row.get('history') or {}), **pick('history')}}


def hero_columns(t: dict) -> list[dict]:
    """Hero Stats' columns in order, each with its header's words (stat_heads): the table's own and every other
    characteristic in the files (owner 2026-10-22: all of a hero's numbers in this tab)."""
    from .hero_panels import adv_columns
    from .stat_heads import described
    heroes, paths = t['heroes'], hero_paths()
    # a column no hero has a value in today waits at the end of Details with its history (review 2026-10-05: Bullet res
    # read "—" 44 times, Coll. height too); one with zeros stays, its zeros dimmed (.zero)
    cols = [{**c, 'group': UNUSED} if all(h['values'].get(c['key']) is None for h in heroes) else c
            for c in laid_out(t['columns'] + adv_columns(heroes) + [
                {**c, 'key': f'a.{c["key"]}', 'label': f'Alt Fire {c["label"]}'} for c in t.get('alt_columns') or ()
                if c['key'] in ALT_SHOWN], HERO_LAYOUT)]
    grown = {k for h in heroes for k, g in (h.get('grow') or {}).items() if g['now'] is not None}
    return [described(c, paths, c['key'] in grown) for c in sorted(cols, key=_group_rank)]


def heroes_table() -> str:
    rel = '../'
    t = heroes_data()
    t = {**t, 'heroes': [with_alt(h) for h in t['heroes']]}

    def name_cell(h):
        ic = hero_icon(h['id'], rel)
        pre = '<span class="pre">PRE</span>' if h['state'] == 'prerelease' else ''
        img_html = f'<img class="px" src="{esc(ic)}" alt="" loading="lazy">' if ic else ''
        return (f'<td class="name" data-col="name" data-sort="{esc(h["name"])}"><a href="{rel}heroes/'
                f'{esc(h["id"].removeprefix("hero_"))}.html">{img_html}{esc(h["name"])}{pre}</a></td>')

    cols = hero_columns(t)
    table = render_table(cols, [as_read(h, cols) for h in t['heroes']], name_cell, 'Hero', as_of=t.get('date'),
                         row_cls=lambda h: 'pre' if h['state'] == 'prerelease' else '', table_id='hero-stats',
                         cell_attrs=boon_attrs,
                         row_attrs=lambda h: f' data-role="{esc(str(h.get("type") or "").rsplit("_", 1)[-1].lower())}"')
    n_pre = sum(1 for h in t['heroes'] if h['state'] == 'prerelease')
    # pre-release heroes (vote candidates, template stats) hide until asked for, as on the heroes page
    switch = (f'<span class="sep"></span><label class="switch"><input type="checkbox" data-toggle-class="show-pre" '
              f'data-target="#hero-stats"><span class="track"></span>Pre-release <span class="n">{n_pre}</span></label>'
              if n_pre else '')
    roles = sorted({str(h.get('type') or '').rsplit('_', 1)[-1] for h in t['heroes'] if h.get('type')})
    # Sloppy's LVL box: the table at N boons; and its Melee/Ranged buttons, here the game's roles
    boons = (f'<span class="sep"></span><label class="boons">Boons <input type="number" min="0" max="{MAX_BOONS}" '
             f'value="0" data-boons="#hero-stats"></label>')
    role_btns = '<span class="sep"></span>' + ''.join(
        f'<button class="px-btn" data-role-filter="{esc(r.lower())}" data-target="#hero-stats" aria-pressed="false">{esc(r)}</button>' for r in roles)
    body = ('<h1 class="vh">Hero Stats</h1>' + section_tabs('heroes', 'stats') + _toolbar('Hero…', details=True, extra=switch + boons + role_btns)
            + table)
    return page('Hero Stats', body, rel, 'heroes', build=t['build'],
                description='Deadlock hero stats with the full history of every value', wide=True)


UNIT_SECTIONS = (('building', 'Buildings & objectives'), ('trooper', 'Troopers'), ('neutral', 'Neutral camps'),
                 ('unit', 'Other units'))
_UNIT_ID_PREFIX = ('npc_', 'neutral_')


def unit_label(u: dict) -> str:
    """The game's name; a unit the game never names reads as words, never as its raw id."""
    if u['name'] != u['id']:
        return u['name']
    words = u['id']
    for pre in _UNIT_ID_PREFIX:
        words = words.removeprefix(pre)
    return words.replace('_', ' ').strip().title()


def has_stats(u: dict) -> bool:
    """A row worth a line: a value besides a 1-HP placeholder (the Bug, the zipline container)."""
    vals = {k: v for k, v in u['values'].items() if v is not None}
    return bool(vals) and vals != {'hp': 1.0} and not (set(vals) == {'hp'} and vals['hp'] <= 1)


def neutral_groups(rows: list[dict], cols: list[dict], title: str) -> list[tuple[str, str, list[dict]]]:
    """Neutral camps (owner, 2026-10-03: "many identical units, only the tier changes"): every family's
    tier I / II / III shares health, damage and bounty — one TIER table holds what all families share,
    one FAMILY table a row per family with only what differs (speed, range, fire interval); the rest
    (Mid-Boss, Sinner's Sacrifice) as before."""
    from .unit_families import family_name, tier_of
    tiered = [u for u in rows if tier_of(u)]
    other = [u for u in rows if not tier_of(u)]
    by_tier: dict[str, list[dict]] = {}
    for u in tiered:
        by_tier.setdefault(tier_of(u), []).append(u)
    shared = [c['key'] for c in cols
              if all(len({u['values'].get(c['key']) for u in us}) == 1 for us in by_tier.values())
              and any(us[0]['values'].get(c['key']) is not None for us in by_tier.values())]
    tier_rows = [{**us[0], 'name': f'Tier {t}', 'tier_row': True,
                  'values': {k: us[0]['values'].get(k) for k in shared},
                  'history': {k: v for k, v in (us[0].get('history') or {}).items() if k in shared}}
                 for t, us in sorted(by_tier.items(), key=lambda kv: len(kv[0]))]
    families: dict[str, list[dict]] = {}
    for u in tiered:
        families.setdefault(family_name(u), []).append(u)
    # what differs between families: one column, or one per tier where a family's tiers differ too
    # (Gutter Ghoul runs 3.81 / 3.05 / 2.03 — the table showed tier I's 3.81 for all, advisor 10-03)
    tiers = sorted(by_tier, key=len)

    def varies_by_tier(key: str) -> bool:
        for fam in families.values():
            per: dict[str, object] = {}
            for u in fam:
                per.setdefault(tier_of(u), u['values'].get(key))
            if len(set(per.values())) > 1:
                return True
        return False
    fam_cols = []
    kept: list[str] = []
    for c in cols:
        if c['key'] in shared or not any(u['values'].get(c['key']) is not None for u in tiered):
            continue
        # a column that repeats an earlier one in every unit says nothing new (Walk = Run on all neutrals)
        if any(all(u['values'].get(c['key']) == u['values'].get(k) for u in tiered) for k in kept):
            continue
        kept.append(c['key'])
        if varies_by_tier(c['key']):
            fam_cols += [{**c, 'key': f'{c["key"]}@{t}', 'label': f'{c["label"]} {t}',
                          'short': f'{c.get("short") or c["label"]} {t}'} for t in tiers]
        else:
            fam_cols.append(c)
    fam_rows = []
    for name, us in sorted(families.items()):
        by_t = {}
        for u in sorted(us, key=lambda u: u['id']):
            by_t.setdefault(tier_of(u), u)
        values, history, odir = {}, {}, {}
        for c in fam_cols:
            base, _, t = c['key'].partition('@')
            src = by_t.get(t) if t else by_t.get(tiers[0])
            if src:
                values[c['key']] = src['values'].get(base)
                if (src.get('history') or {}).get(base):
                    history[c['key']] = src['history'][base]
                if (src.get('odir') or {}).get(base):
                    odir[c['key']] = src['odir'][base]
        first = by_t.get(tiers[0]) or us[0]
        fam_rows.append({**first, 'name': name, 'values': values, 'history': history, 'odir': odir})
    out = []
    if tier_rows:
        out.append(('neutral', f'{title}, tiers', tier_rows))
    if fam_rows:
        out.append(('neutral', f'{title}, families', merge_copies(fam_rows), fam_cols))
    if other:
        out.append(('neutral', f'{title}, others', merge_copies(sorted(other, key=lambda u: unit_label(u).lower()))))
    return out


def merge_copies(rows: list[dict]) -> list[dict]:
    """One unit kept under several ids with the same numbers (Walker x4, Guardian x2) is one row x N."""
    seen: dict[tuple, dict] = {}
    out = []
    for r in rows:
        key = (unit_label(r), tuple(sorted((k, v) for k, v in r['values'].items())))
        if key in seen:
            seen[key]['copies'] = seen[key].get('copies', 1) + 1
            continue
        r = {**r}
        seen[key] = r
        out.append(r)
    return out


def _section_tables(groups: list[tuple[str, str, list[dict]]], cols: list[dict], name_cell, name_title: str,
                    as_of: str | None, section_of=None) -> str:
    """One banner + table per group, each with only the columns its rows fill; a group may bring its own
    columns as a 4th element (the neutral families' per-tier speeds). Titles are plain text (escaped here)."""
    out = []
    for group in groups:
        key, title, rows = group[:3]
        own_cols = group[3] if len(group) > 3 else cols
        if not rows:
            continue
        out.append(f'<div class="banner sub tbl-sec {esc(key)}"><span class="bt">{esc(title)}</span>'
                   f'<span class="bc">{len(rows)}</span></div>'
                   + render_table(non_empty(own_cols, rows), rows, name_cell, name_title, as_of=as_of,
                                  section_of=section_of))
    return ''.join(out)


def units_table() -> str:
    rel = '../'
    t = load_json('tables/units.json')

    from .unit_families import is_named, main_of
    ents = [e for e in load_json('entities.json')['entities'] if e['file'] == 'npc_units.vdata' and not e.get('template')]
    main = main_of(ents)

    def name_cell(u):
        from .common import glyph_for, visual
        ic = entity_icon('npc_units.vdata', u['id'], u['kind'], rel)
        # no art: the unit glyph, so every row has its mark (Shrine, Overseer had none, round 3)
        img_html = visual(ic, glyph_for('npc_units.vdata', u['id']), 'px')
        copies = f'<span class="copies">×{u["copies"]}</span>' if u.get('copies') else ''
        label = unit_label(u)
        if u.get('tier_row'):                  # a row of the tier template: no page of its own
            return f'<td class="name" data-col="name" data-sort="{esc(label)}"><span>{img_html}{esc(label)}</span></td>'
        page_id = main.get(u['id'], u['id'])   # the unit family's page
        return (f'<td class="name" data-col="name" data-sort="{esc(label)}"><a href="{rel}units/{esc(page_id)}.html">'
                f'{img_html}{esc(label)}{copies}</a></td>')

    groups = []
    paths = unit_paths()
    from .stat_eyes import mark_row
    units = [mark_row(directed(u, paths, u['kind']), [f'npc_units.vdata:{u["id"]}'], paths) for u in t['units']]
    for kind, title in UNIT_SECTIONS:
        # what the Units index shows: named units (unit_families.is_named) with a stat besides a placeholder
        rows = [u for u in units if (u['kind'] if u['kind'] in dict(UNIT_SECTIONS) else 'unit') == kind
                and has_stats(u) and is_named(u)]
        if kind == 'neutral':
            groups += neutral_groups(rows, t['columns'], title)
            continue
        groups.append((kind, title, merge_copies(sorted(rows, key=lambda u: unit_label(u).lower()))))
    body = ('<h1 class="vh">Unit Stats</h1>' + section_tabs('units', 'stats') + _toolbar('Unit…')
            + _section_tables(groups, t['columns'], name_cell, 'Unit', t.get('date')))
    return page('Unit Stats', body, rel, 'units', build=t['build'],
                description='Deadlock troopers, guardians, walkers, patron and neutrals with the history of every value', wide=True)


ITEM_SECTIONS = (('Weapon', 'w', 'courage'), ('Spirit', 's', 'spirit'), ('Vitality', 'v', 'fortitude'))
# stat families (pipeline.item_table.family) -> the class that colours their numbers
FAMILY_CSS = {'Weapon': 'f-w', 'Spirit': 'f-s', 'Vitality': 'f-v', 'Movement': 'f-m', 'Other': 'f-u', 'Utility': 'f-u'}
STATS_COL = {'key': 'stats', 'label': 'Always on', 'group': 'Stats', 'cls': 'sumc', 'nosort': True, 'pol': 0, 'digits': 0}
EFFECT_COL = {'key': 'effect', 'label': 'Passive · Active', 'group': 'Effect', 'cls': 'fxc', 'nosort': True, 'pol': 0,
              'digits': 0}
# what an item is built from → what it builds into: last, after what the item does
BUILDS_COL = {'key': 'builds', 'label': 'From → into', 'group': 'Builds', 'cls': 'xcol', 'nosort': True, 'pol': 0,
              'digits': 0}


def item_columns(cols: list[dict]) -> list[dict]:
    """Item Stats in display order: Shop | Stats — the always-on stats as chips in one cell, or (the
    "Stat columns" switch) one sortable column per stat by family | Effect | Utility (cooldown, duration).
    Folded into one cell the stats leave few dashes: 156 items give ~2 of 25 stats each, so a column
    per stat is ~90% empty (owner complaint 6, 2026-10-04)."""
    shop = [c for c in cols if c['group'] == 'Shop']
    # the per-stat cells are not in the page (~3.5k cells, 90% dashes): scripts.js stat-cols builds them
    # from the chips the first time the columns open
    stats = [{**c, 'cls': 'stc', 'lazy': True} for c in cols if c.get('stat')]
    rest = [c for c in cols if c['group'] not in ('Shop',) and not c.get('stat')]
    return shop + [STATS_COL] + stats + [EFFECT_COL] + rest + [BUILDS_COL]


def _chip(cls: str, value: str, label: str, css: str | None, attrs: str, rel: str) -> str:
    """One number as the game's tooltip shows it: the property's icon, the value, its label. A property without an
    icon in the game's files has no empty slot ("+20% Melee Resist" kept a blank square; review 2026-10-17)."""
    from .common import icon
    src = icon(f'prop:{css}', rel) if css else None
    pic = f'<img class="pi" src="{esc(src)}" alt="" loading="lazy">' if src else ''
    return f'<span class="{cls}"{attrs}>{pic}<b>{esc(value)}</b> <i>{esc(label)}</i></span>'


def stats_cell(row: dict, stat_cols: list[dict], cutoff: str, rel: str = '../') -> str:
    """The row's always-on stats as chips (value as the game prints it + label), each with its own
    history; a chip carries its column's key and value, so the heatmap ranks it with that column and a
    click opens the columns sorted by it."""
    chips, gone = [], []
    for c in stat_cols:
        v = row['values'].get(c['key'])
        hcls, hattrs = hist_attrs(row['history'].get(c['key']), c['digits'], f'{row["name"]} · {c["label"]}', cutoff,
                                  (row.get('odir') or {}).get(c['key']))
        if v is None:
            # a stat the item no longer gives keeps its history for the column view (an empty marker)
            if hattrs:
                gone.append(f'<span class="sc gone {" ".join(hcls)}" data-col="{esc(c["key"])}" data-pol="{c["pol"]}" '
                            f'data-digits="{c["digits"]}"{hattrs}></span>')
            continue
        cls = ' '.join(['sc', FAMILY_CSS.get(c['group'], 'f-u')] + hcls)
        attrs = (f' data-col="{esc(c["key"])}" data-sort="{v}" data-pol="{c["pol"]}" data-digits="{c["digits"]}"'
                 f' data-spp{hattrs}')
        shown = (row.get('shown') or {}).get(c['key']) or _fmt(v, c['digits'])
        chips.append(_chip(cls, shown, c['label'], c.get('css'), attrs, rel))
    inner = (f'<div class="chips">{"".join(chips)}</div>' if chips else '<span class="dash">—</span>') + ''.join(gone)
    return f'<td class="sumc grp-start" data-col="stats" data-sort="{len(chips) or ""}" data-pol="0">{inner}</td>'


def effects_cell(row: dict, cutoff: str, rel: str = '../') -> str:
    """Every other number on the item's card (Headshot Booster's +45 Head Shot Bonus Damage), labelled,
    with units, each with its own history. What the item's active gives follows an "Active" tag and is
    framed apart (`fx-act`): Infuser's +70% Spirit Lifesteal while it runs is not its always-on +13%.
    A number the item lost lately (within the corner notch's window) stays a moment, struck through."""
    chips, tagged = [], False
    for e in row.get('effects') or []:
        hcls, hattrs = hist_attrs(row['history'].get(e['key']), e['digits'], f'{row["name"]} · {e["label"]}', cutoff,
                                  (row.get('odir') or {}).get(e['key']))
        attrs = f' data-pol="{e["pol"]}" data-digits="{e["digits"]}"{hattrs}'
        if e.get('active') and not tagged:
            chips.append('<span class="fx-tag">Active</span>')
            tagged = True
        cls = ['fx'] + (['fx-act'] if e.get('active') else []) + hcls
        chips.append(_chip(' '.join(cls), e['value'], e['label'], e.get('css'), attrs, rel))
    n = len(row.get('effects') or [])
    for x in row.get('removed') or []:
        hist = x.get('history') or []
        if not hist or str(hist[-1][1])[:10] < cutoff:
            continue
        hcls, hattrs = hist_attrs(hist, x['digits'], f'{row["name"]} · {x["label"]}', cutoff)
        attrs = f' data-pol="{x["pol"]}" data-digits="{x["digits"]}"{hattrs}'
        chips.append(_chip(' '.join(['fx', 'fx-gone'] + hcls), _fmt(hist[-1][2], x['digits']), x['label'],
                           x.get('css'), attrs, rel))
    inner = f'<div class="chips">{"".join(chips)}</div>' if chips else '<span class="dash">—</span>'
    return f'<td class="fxc grp-start" data-col="effect" data-sort="{n or ""}" data-pol="0">{inner}</td>'


def tier_starts(rows: list[dict]) -> set[str]:
    """Ids of the first row of each tier inside each category (a divider line above it)."""
    out, last = set(), None
    for r in rows:
        key = (r.get('slot'), r['values'].get('tier'))
        if key != last:
            out.add(r['id'])
            last = key
    return out


def tier_label(tier) -> str:
    """An item tier as the site writes it everywhere: "Tier 1" (the game's own words: its shop art reads "TIER 1",
    lane stats "Tier 1", an item's info "T1"). It read "TIER 4" on a chip, "Tier I" here, "I" on Item changes
    (review 2026-10-17). Item tiers only: a neutral camp's tiers are another scale (unit_families)."""
    return f'Tier {tier}'


def item_filter_chips(cat_icon: Callable[[str], str] = lambda ik: '') -> str:
    """Item Stats' toolbar: category / tier / kind chips, the "Stat columns" and "Souls per point" switches
    (scripts.js item-filter)."""
    return ('<span class="it-filter">'
            + ''.join(f'<button class="px-btn" data-f="cat" data-v="{css}" aria-pressed="false">{cat_icon(ik)}{esc(slot)}</button>'
                      for slot, css, ik in ITEM_SECTIONS)
            + '</span><span class="sep"></span><span class="it-filter">'
            + ''.join(f'<button class="px-btn" data-f="tier" data-v="{n}" aria-pressed="false">{esc(tier_label(n))}</button>'
                      for n in (1, 2, 3, 4))
            + '</span><span class="sep"></span><span class="it-filter">'
            + ''.join(f'<button class="px-btn" data-f="kind" data-v="{k}" aria-pressed="false">{lbl}</button>'
                      for k, lbl in (('active', 'Active'), ('passive', 'Passive'), ('imbue', 'Imbue')))
            + '</span><span class="sep"></span><label class="switch"><input type="checkbox" data-stat-cols '
              'data-toggle-class="cols-open" data-target="#items-table"><span class="track"></span>Stat columns</label>'
              '<label class="switch"><input type="checkbox" data-souls-per>'
              '<span class="track"></span>Souls per point</label>')


def check_items_data(t: dict) -> None:
    """The page reads the card-based items.json (columns with `stat`, rows with `effects`); an older file
    rendered two "Stats" groups and empty cells without failing the build (review 2026-10-04) — stop."""
    if not any(c.get('stat') for c in t.get('columns') or []) or any('effects' not in r for r in t.get('items') or []):
        raise RuntimeError('data/tables/items.json is in the old format (no stat columns / row effects): '
                         'regenerate it with pipeline.item_table (build_site.py --data --no-sync)')


def items_table() -> str:
    from .common import icon
    rel = '../'
    t = load_json('tables/items.json')
    check_items_data(t)
    cards = load_json('abilities.json')['abilities']

    def name_cell(it):
        ic = entity_icon('abilities.vdata', it['id'], 'item', rel)
        # the shop's art, smooth and framed (pixelated 22px icons read as noise, 2026-10-04)
        img_html = f'<img class="ti" src="{esc(ic)}" alt="" loading="lazy">' if ic else '<span class="ti"></span>'
        act = '<span class="it-act">Active</span>' if it.get('activation') == 'Active' else ''
        return (f'<td class="name" data-col="name" data-sort="{esc(it["name"])}"><a href="{rel}items/'
                f'{esc(it["id"].removeprefix("upgrade_"))}.html">{img_html}<span class="nm">{esc(it["name"])}</span>{act}</a></td>')

    from .shop_page import on_sale

    def in_shop(it) -> bool:
        info = (cards.get(it['id']) or {}).get('item') or {}
        return on_sale(info)

    # ONE table of the shop (owner, 2026-10-03; Sloppy's Mana Items): Weapon → Spirit → Vitality, each by
    # tier; chips filter by category, tier and kind, the columns no shown row fills hide (scripts.js
    # item-filter), "Souls per point" turns each stat into what one point of it costs
    order = {slot: i for i, (slot, _, _) in enumerate(ITEM_SECTIONS)}
    cat_of = {slot: css for slot, css, _ in ITEM_SECTIONS}
    from .stat_eyes import mark_row         # a step the notes left out carries the eye in its history tip
    rows = sorted((mark_row(it, [f'abilities.vdata:{it["id"]}']) for it in t['items'] if in_shop(it)),
                  key=lambda it: (order.get(it.get('slot'), 9), it['values'].get('tier') or 9, it['name'].lower()))
    names = {it['id']: it['name'] for it in t['items']}
    into: dict[str, list[str]] = {}
    for it in rows:
        for comp in ((cards.get(it['id']) or {}).get('item') or {}).get('components') or []:
            into.setdefault(comp, []).append(it['id'])

    def mini(iid: str) -> str:
        ic = entity_icon('abilities.vdata', iid, 'item', rel)
        nm = names.get(iid) or pretty_id(iid)
        img = f'<img src="{esc(ic)}" alt="" loading="lazy">' if ic else ''
        return (f'<a class="bmini" href="{rel}items/{esc(iid.removeprefix("upgrade_"))}.html" data-tooltip="{esc(nm)}" '
                f'aria-label="{esc(nm)}">{img}</a>')

    def builds(it: dict, c: dict | None = None, cutoff: str = '') -> str:
        comps = ((cards.get(it['id']) or {}).get('item') or {}).get('components') or []
        ups = into.get(it['id'], [])
        if not comps and not ups:
            return '<td class="xcol grp-start" data-col="builds" data-pol="0"><span class="dash">—</span></td>'
        arrow = '<span class="barrow">→</span>' if comps and ups else ''
        return (f'<td class="xcol grp-start" data-col="builds" data-sort="{len(comps) + len(ups)}" data-pol="0">'
                f'{"".join(mini(c) for c in comps)}{arrow}{"".join(mini(u) for u in ups)}</td>')

    def row_attrs(it: dict) -> str:
        info = (cards.get(it['id']) or {}).get('item') or {}
        kind = 'imbue' if info.get('imbue') else (it.get('activation') or 'passive').lower()
        return (f' data-cat="{cat_of.get(it.get("slot"), "")}" data-tier="{it["values"].get("tier") or ""}"'
                f' data-kind="{esc(kind)}" data-cost="{it["values"].get("cost") or ""}"')

    def cat_icon(ik: str) -> str:
        src = icon(f'prop:{ik}', rel)
        return f'<img class="cat-i" src="{esc(src)}" alt="">' if src else ''
    chips = item_filter_chips(cat_icon)
    # a band row per category (Weapon → Spirit → Vitality) and a divider at each new tier; both stand
    # aside while the table is sorted by a column (scripts.js table-sort)
    n_in = {slot: sum(1 for r in rows if r.get('slot') == slot) for slot, _, _ in ITEM_SECTIONS}
    icon_of = {slot: ik for slot, _, ik in ITEM_SECTIONS}

    def band(it: dict) -> tuple[str, str]:
        slot = it.get('slot') or ''
        label = (f'<span class="band">{cat_icon(icon_of.get(slot, ""))}{esc(slot)}'
                 f'<span class="bn">{n_in.get(slot, 0)}</span></span>')
        return label, f' data-cat="{cat_of.get(slot, "")}"'

    def cell_attrs(r: dict, c: dict) -> str:
        if c.get('stat'):
            return ' data-spp'
        # the price follows the tier: shading it only repeated the tier bands (all 800s green)
        return ' data-hpol="0"' if c['key'] == 'cost' else ''
    starts = tier_starts(rows)
    cols = item_columns(non_empty(t['columns'], rows))
    stat_cols = [c for c in cols if c.get('stat')]
    group_cls = {c['group']: 'stc' for c in stat_cols}
    group_cls.update({c['group']: '' for c in cols if not c.get('stat') and c['group'] in group_cls})
    group_cls['Stats'] = 'sumc'
    group_cls['Builds'] = 'xcol'
    table = render_table(cols, rows, name_cell, 'Item', as_of=t.get('date'),
                         row_attrs=row_attrs, table_id='items-table',
                         row_cls=lambda it: 'tier-start' if it['id'] in starts else '', section_of=band,
                         cell_attrs=cell_attrs,
                         cells_by_key={'stats': lambda r, c, cut: stats_cell(r, stat_cols, cut, rel),
                                       'effect': lambda r, c, cut: effects_cell(r, cut, rel), 'builds': builds},
                         group_cls=group_cls, rel=rel,
                         # the heat compares items of one tier (one price): ranked over all tiers every
                         # tier-I number read red and every tier-IV one green; "Souls per point" evens
                         # the price out, so it ranks over all (scripts.js heatmap)
                         table_attrs=' data-heat-by="tier"')
    body = ('<h1 class="vh">Item Stats</h1>' + section_tabs('items', 'stats')
            + _toolbar('Item…', extra='<span class="sep"></span>' + chips, heat_on=True) + table)
    return page('Item Stats', body, rel, 'items', build=t['build'],
                description='Deadlock shop items with the history of every value', wide=True)


def build_all() -> int:
    write('tables/heroes.html', heroes_table())
    write('tables/units.html', units_table())
    write('tables/items.html', items_table())
    return 3
