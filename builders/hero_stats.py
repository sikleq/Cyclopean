"""A hero's Stats tab: every number as a row of squares, today's first, then what it was, newest first (the mockup the owner
approved on 2026-12-27; it replaced the "Now" column at the left, where a change was seen on hover only). A square's colour
is the change that brought its number: a buff or a nerf; a number no change brought (the first one) has a frame."""
from __future__ import annotations

from dataclasses import dataclass, field
import re

from .common import esc, json_attr
from .tables_pages import _fmt, _power, _same_shown, boon_attrs

# every stat heroes differ in, by the panels of the game: (Hero Stats column, its word, digits, the column of its gain per
# boon). The gun's engine fields stay in Hero Stats ("Details")
NOW = (
    ('Weapon', (('dps', 'DPS', 1, None), ('dps_max', 'Max DPS', 1, None), ('bullet_dmg', 'Bullet damage', 2, 'bullet_dmg_lvl'),
                ('pellets', 'Pellets', 0, None), ('bps', 'Shots per second', 2, None), ('fire_rate', 'Fire rate', 1, None),
                ('clip', 'Ammo', 0, None), ('reload', 'Reload', 2, None), ('headshot', 'Headshot', 2, None),
                ('bullet_speed', 'Bullet speed', 0, None), ('falloff_start', 'Falloff from', 1, None), ('falloff_end', 'Falloff to', 1, None))),
    ('Vitality', (('hp', 'Health', 0, 'hp_lvl'), ('hp_regen', 'Health regen', 2, None), ('bullet_resist', 'Bullet resist', 1, 'bullet_resist_lvl'),
                  ('spirit_resist', 'Spirit resist', 1, 'spirit_resist_lvl'), ('melee_resist', 'Melee resist', 1, None),
                  ('debuff_resist', 'Debuff resist', 1, None), ('headshot_taken', 'Headshot taken', 2, None),
                  ('bullet_lifesteal', 'Bullet lifesteal', 1, None))),
    ('Melee', (('light_melee', 'Light', 0, 'melee_lvl'), ('heavy_melee', 'Heavy', 0, None))),
    ('Spirit', (('spirit_lvl', 'Spirit power', 0, 'spirit_lvl'),)),
    ('Mobility', (('move', 'Move speed', 1, None), ('sprint', 'Sprint', 1, None), ('stamina', 'Stamina', 0, None),
                  ('stamina_regen', 'Stamina regen', 2, None), ('ground_dash', 'Ground dash', 2, None), ('air_dash', 'Air dash', 2, None))),
)
# the finer ones: a default prints too (no other place on the tab has the number)
MORE = (
    ('Weapon', (('bullet_dmg_max', 'Max bullet dmg', 2, None), ('reload_full', 'Full reload', 2, None),
                ('full_clip', 'Full clip', 2, None), ('windup', 'Windup', 2, None), ('spread', 'Spread', 2, None),
                ('bullet_radius', 'Bullet radius', 2, None), ('gravity', 'Bullet gravity', 2, None), ('range', 'Max range', 0, None))),
    ('Melee', (('light_every', 'Light interval', 2, None), ('melee_angle', 'Half angle', 0, None))),
    ('Vitality', (('bullet_ls_eff', 'Lifesteal eff.', 0, None),)),
    ('Mobility', (('crouch', 'Crouch', 2, None), ('jump', 'Jump speed', 2, None), ('hero_gravity', 'Hero gravity', 0, None),
                  ('air_control', 'Air control', 0, None), ('air_accel', 'Air acceleration', 0, None),
                  ('collision_r', 'Body radius', 2, None), ('step_h', 'Step height', 2, None))),
)
# the alt fire's own numbers (Hero Stats' `alt`)
ALT_NOW = (('dps', 'DPS'), ('bullet_dmg', 'Bullet damage'), ('pellets', 'Pellets'), ('bps', 'Shots per second'), ('clip', 'Ammo'),
           ('ammo_shot', 'Ammo per shot'), ('reload', 'Reload'), ('bullet_speed', 'Bullet speed'), ('range', 'Max range'))
# on the tab before "+ All stats", in this order: (column, its gain per boon stands under it)
MAIN = (('hp', True), ('hp_regen', False), ('dps', False), ('bullet_dmg', True), ('clip', False), ('reload', False),
        ('move', False), ('sprint', False), ('stamina', False), ('light_melee', True))
GROUPS = ('Weapon', 'Vitality', 'Melee', 'Spirit', 'Mobility', 'Alt fire')
GAIN_DIGITS = 3         # what a boon adds
SPIRIT_DIGITS = 5       # what one Spirit Power adds (0.0084 m/s)
WEAPON_DIGITS = 2
_OTHER = {'buff': 'nerf', 'nerf': 'buff'}


@dataclass(frozen=True)
class Update:
    """One patch's change of a number: its builds' steps as one."""
    pid: str
    date: str
    old: float
    new: float
    side: str               # buff, nerf, changed
    hidden: bool            # some of it is not in the notes


@dataclass(frozen=True)
class Stat:
    group: str
    key: str
    label: str
    kind: str               # '' the number, 'boon' / 'spirit' what a boon / one Spirit Power adds to it
    now: str | None         # today's text (html), None: the hero has it no more
    unit: str = ''
    digits: int = 2         # its column's
    updates: tuple[Update, ...] = field(default=())
    first: float | None = None      # the oldest known number

    @property
    def name(self) -> str:
        return self.label + {'boon': ' per boon', 'spirit': ' per Spirit Power'}.get(self.kind, '')


@dataclass(frozen=True)
class Page:
    """The hero's page: its name for the cards, the ids of the patches its history has."""
    name: str
    bands: frozenset[str]


def _number(v) -> float | None:
    """A step's value; a share is written "7%" (tables_pages.with_growth)."""
    if isinstance(v, str) and v.endswith('%'):
        return float(v[:-1])
    return v if isinstance(v, (int, float)) else None


def _side(up: bool, dirs: list, pol: int) -> str:
    """buff / nerf / changed: the direction the history gave a step of it (tables_pages.directed, the entity pages' own),
    else the column's polarity."""
    if not pol and not any(d for d, _ in dirs):
        return 'changed'
    for d, rose in dirs:
        if d in ('buff', 'nerf'):
            return d if rose == up else _OTHER[d]
    if any(d == 'changed' for d, _ in dirs):
        return 'changed'
    return 'buff' if up == (pol > 0) else 'nerf'


def updates_of(steps: list | None, digits: int, pol: int) -> tuple[tuple[Update, ...], float | None]:
    """(a number's changes, a patch each, oldest first; the oldest known number). The first value is no change, a number that
    went and came back counts from what it was, and a step the column's rounding hides is none (tables_pages.hist_attrs)."""
    from .archive import patch_of_build
    of = patch_of_build()
    first = last = None
    by_patch: dict[str, dict] = {}
    for h in steps or ():
        old, new = _number(h[2]), _number(h[3])
        said = h[4] if len(h) > 4 and old is not None else None
        old = last if old is None else old
        first = old if first is None else first
        if new is None:
            last = old
            continue
        first = new if first is None else first
        last = new
        if old is None or old == new:
            continue
        r = of.get(h[0]) or {'id': '', 'date': str(h[1])[:10]}
        got = by_patch.setdefault(r['id'] or r['date'], {'r': r, 'old': old, 'dirs': [], 'hidden': False})
        got['new'] = new
        got['dirs'].append((said, new > old))
        got['hidden'] |= len(h) > 5 and bool(h[5])
    out = tuple(Update(g['r']['id'], g['r']['date'], g['old'], g['new'], _side(g['new'] > g['old'], g['dirs'], pol), g['hidden'])
                for g in by_patch.values() if not _same_shown(g['old'], g['new'], digits))
    return out, first


def _unit(label: str) -> str:
    m = re.search(r'\((m/s|m|s|/s|%|°)\)$', label)
    return m.group(1) if m else ''


def _stat(group: str, row: dict, col: dict | None, label: str, digits: int, kind: str = '') -> Stat | None:
    """A number of the row (or what a boon adds to it), None when the hero has none."""
    v = row['values'].get(col['key']) if col else None
    if v is None or (kind and not v):
        return None
    grown = ((row.get('grow') or {}).get(col['key']) or {}).get('now') if not kind else None
    unit = '' if kind else _unit(col['label'])
    now = (f'{"+" if kind and v > 0 else ""}{_fmt(v, digits)}' + (f'<span class="u">{esc(unit)}</span>' if unit else '')
           + (f'<span class="grow">{_power(grown)}</span>' if grown is not None else ''))
    ups, first = updates_of(row['history'].get(col['key']), col['digits'], col['pol'])
    return Stat(group, col['key'], label, kind, now, unit, col['digits'], ups, first)


def _spirit_gain(group: str, row: dict, col: dict, label: str) -> Stat | None:
    """What one Spirit Power adds, a row of its own when it ever changed: today's is raised after the stat's number, one the
    hero has no more is a dash here."""
    g = (row.get('grow') or {}).get(col['key'])
    if not g:
        return None
    ups, first = updates_of(g.get('history'), SPIRIT_DIGITS, 1)
    if g.get('now') is not None and not ups or first is None:
        return None
    unit = '%' if any(isinstance(v, str) for h in g['history'] for v in h[2:4]) else ''
    now = f'+{_power(g["now"])}' if g.get('now') is not None else None
    return Stat(group, col['key'], label, 'spirit', now, unit, SPIRIT_DIGITS, ups, first)


def stats_of(row: dict, cols: list[dict]) -> list[Stat]:
    """Every number of the hero, by group. A stat it does not have or that prints only a default has none; a borrowed gun's
    (hero_page.borrowed_gun: no weapon in the row) are not the hero's."""
    from .hero_page import _alt_columns, at_default, says_nothing
    by_key = {c['key']: c for c in cols}
    out: list[Stat | None] = []
    for groups, every in ((NOW, False), (MORE, True)):
        for group, stats in groups:
            if group == 'Weapon' and not row.get('weapon'):
                continue
            for key, label, digits, per in stats:
                c = by_key.get(key)
                if not c or (key != per and not every and (says_nothing(row, c) or not _has(row, key))):
                    continue
                if key != per:
                    out += [_stat(group, row, c, label, digits), _spirit_gain(group, row, c, label)]
                if per:
                    out.append(_stat(group, row, by_key.get(per), label, GAIN_DIGITS, 'boon'))
                elif m := re.search(r'data-per="([^"]+)"', boon_attrs(row, c)):
                    out.append(Stat(group, key, label, 'boon', f'+{_fmt(float(m.group(1)), 2)}'))   # worked out: no field, no history
    alt = row.get('alt') or {}
    sub = {'values': alt.get('values') or {}, 'history': alt.get('history') or {}}
    acols = _alt_columns() if alt else {}
    out += [_stat('Alt fire', sub, acols.get(key), label, min((acols.get(key) or {}).get('digits', 2), WEAPON_DIGITS))
            for key, label in ALT_NOW if not at_default(sub, key)]
    got = [s for s in out if s]
    # most guns reload whole: "Full reload" is Reload again, number and history
    reload_ = next((s for s in got if s.key == 'reload' and s.group == 'Weapon'), None)
    return [s for s in got if not (s.key == 'reload_full' and reload_ and (s.now, s.updates) == (reload_.now, reload_.updates))]


def _has(row: dict, key: str) -> bool:
    """A resist or lifesteal at 0 with nothing raising it is no stat of the hero; one Spirit Power or a boon raises is."""
    grow = ((row.get('grow') or {}).get(key) or {}).get('now')
    return bool(row['values'].get(key)) or grow is not None or bool(row['values'].get(f'{key}_lvl'))


def _texts(s: Stat, values: list[float]) -> list[str]:
    """The old numbers, one precision a row: today's, two decimals under 10, more only while two neighbours read the same."""
    dec = len(re.sub(r'<.*', '', s.now or '').partition('.')[2])
    if max(map(abs, values), default=0) < 10:
        dec = max(dec, 2)
    most = max(s.digits, GAIN_DIGITS)
    while dec < most and any(a != b and _fmt(a, dec) == _fmt(b, dec) for a, b in zip(values, values[1:])):
        dec += 1
    return [_fmt(v, dec) for v in values]


def _card(s: Stat, ups: tuple[Update, ...] | list[Update], name: str) -> str:
    """The attributes of the site's history card (02-tooltips.js hist-tip), the one a Hero Stats cell has: its heading, a line
    a change with the patch's date, the eye. On today's number all of them with "Overall", on an older one its own."""
    steps = [[0, u.date, u.old, u.new, u.side, *([1] if u.hidden else [])] for u in ups]
    unit = f' data-unit="{esc(s.unit)}"' if s.unit else ''
    whole = ''
    if len(ups) > 1:
        a, b = ups[0], ups[-1]
        whole = f' data-odir="{b.side if (b.new > a.old) == (b.new > b.old) or b.side == "changed" else _OTHER[b.side]}"'
    return f'{json_attr("data-hist", steps)} data-title="{esc(f"{name}, " if name else "")}{esc(s.name)}" data-digits="{s.digits}"{unit}{whole}'


def _square(s: Stat, u: Update, text: str, page: Page, whole: bool = False) -> str:
    """A number and the change that brought it: a link to its patch in the History tab, when the page has the band."""
    tag, at = ('a', f' href="#p-{esc(u.pid)}"') if u.pid in page.bands else ('span', '')
    return f'<{tag} class="hst-u {u.side}"{at}{_card(s, s.updates if whole else [u], page.name)}>{text}</{tag}>'


def _row(s: Stat, page: Page, sub: bool = False) -> str:
    ups = s.updates[::-1]
    old = [u.new for u in ups] + ([s.first] if s.first is not None and (ups or s.now is None) else [])
    texts = _texts(s, old)
    if s.now is not None:
        now = _square(s, ups[0], s.now, page, whole=True) if ups else f'<span class="hst-u first">{s.now}</span>'
        past = [_square(s, u, t, page) for u, t in zip(ups[1:], texts[1:])]
    else:                       # gone: its last number is the first of the old ones
        now = '<span class="hst-u"><span class="dash">—</span></span>'
        past = [_square(s, u, t, page) for u, t in zip(ups, texts)]
    if len(texts) > len(ups):
        past.append(f'<span class="hst-u first">{texts[-1]}</span>')
    cls = ('' if ups or s.now is None else ' still') + (' sub' if sub else '')
    label = s.name.removeprefix(s.label).strip() if sub else s.name
    return (f'<div class="hst-r{cls}"><span class="hst-n">{esc(label)}</span><div class="hst-w">{now}</div>'
            f'<div class="hst-p">{"".join(past)}</div></div>')


def _key(stats: list[Stat]) -> str:
    """What a square's colour says (owner 2026-12-28: "it is not clear what the colour means"): the sides the table has."""
    sides = {u.side for s in stats for u in s.updates}
    words = [(k, w) for k, w in (('buff', 'Buff'), ('nerf', 'Nerf'), ('changed', 'Changed')) if k in sides]
    return ('<div class="hst-key">' + ''.join(f'<span class="{k}">{w}</span>' for k, w in (*words, ('first', 'First value'))) + '</div>')


def stats_tab(row: dict | None, cols: list[dict], bands: set[str], name: str = '') -> str:
    """The tab's table: the main stats, then under "+ All stats" the other ones with a history by group and the numbers
    without one. '' without a Hero Stats row. `bands`: the ids of the patches the page's history has; `name`: the hero's."""
    stats = stats_of(row, cols) if row else []
    if not stats:
        return ''
    page = Page(name, frozenset(bands))
    own = {(s.key, s.kind): s for s in stats if s.group != 'Alt fire'}
    top = []
    for key, gain in MAIN:
        if (key, '') in own:
            top.append((own[key, ''], False))
        per = next((s for s in stats if gain and s.kind == 'boon' and s.updates and s.label == own.get((key, ''), s).label), None)
        if per:
            top.append((per, (key, '') in own))
    shown = [s for s, _ in top]
    rest = [s for s in stats if not any(s is t for t in shown)]
    more = ''
    for g in GROUPS:
        lines = ''.join(_row(s, page) for s in rest if s.group == g and (s.updates or s.now is None))
        more += f'<h3>{g}</h3>{lines}' if lines else ''
    # the alt fire's still numbers say whose they are: "Ammo" alone would be the gun's
    still = ''.join(f'<div><span>{esc(("Alt fire, " + s.name[0].lower() + s.name[1:] if s.name != "DPS" else "Alt fire, DPS") if s.group == "Alt fire" else s.name)}'
                    f'</span><b>{s.now}</b></div>' for s in rest if not s.updates and s.now is not None)
    more += f'<h3>Other stats</h3><div class="hst-rest">{still}</div>' if still else ''
    head = '<div class="hst-r hst-h"><span class="hst-n">Stat</span><div class="hst-w">Now</div><div class="hst-p">Before</div></div>'
    return (f'<h2 class="vh">Stats</h2>{_key(stats)}<div class="hst">{head}{"".join(_row(s, page, sub) for s, sub in top)}'
            + (f'<details><summary>+ All stats</summary>{more}</details>' if more else '') + '</div>')
