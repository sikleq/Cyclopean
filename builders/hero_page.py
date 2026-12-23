"""Hero page: portrait, the weapon block (the game's own panels), ability cards (the in-game
tooltip rebuilt from data), and the full history grouped by patch and by ability."""
from __future__ import annotations

from functools import lru_cache
import re

from .common import cosmetics, display_name, entity_icon, esc, first_seen, hero_icon, icon, img, load_json, mark, page
from .history_view import history_table
from .now_values import Row, flow as now_flow, group as now_group
from .render import tag_badge
from .tables_pages import _fmt, hist_attrs
from .value_notes import note_parts

SLOT_ORDER = ('Weapon_Primary', 'Weapon_Secondary', 'Signature_1', 'Signature_2', 'Signature_3', 'Signature_4')
SLOT_LABEL = {'Weapon_Primary': 'Weapon', 'Weapon_Secondary': 'Alt weapon', 'Signature_1': 'Ability 1',
              'Signature_2': 'Ability 2', 'Signature_3': 'Ability 3', 'Signature_4': 'Ultimate'}
ULT_SLOT = 'Signature_4'    # its icon carries the ultimate's corner mark (cards.ability_plate)
# the same for every hero (Crouch Speed 4.75 on all 44): no hero's own number; its one step is in the history
NOT_ON_HERO = ('crouch',)
# the head chip of a hero whose skin base body is in the files (pipeline/cosmetics.py)
SKIN_CHIP = 'skins in the works'
# the short labels of a gun's headline numbers (the alt fire's row, ALT_LABEL)
WEAPON_TOP = {'dps': 'DPS', 'dps_max': 'Max DPS', 'bullet_dmg': 'Bullet dmg', 'bps': 'Bullets/s',
              'clip': 'Ammo', 'reload': 'Reload'}
WEAPON_DIGITS = 2
# in-game stat icons (icons/stats/StatDesc) for the stat cells
STAT_ICON = {
    'dps': 'DPS', 'dps_max': 'DPS', 'bullet_dmg': 'BulletDamage', 'bullet_dmg_lvl': 'BulletDamage',
    'bullet_dmg_max': 'BulletDamage', 'clip': 'ClipSizeBonus', 'full_clip': 'ClipSizeBonus', 'ammo_shot': 'ClipSizeBonus',
    'reload': 'ReloadTime', 'reload_full': 'ReloadTime', 'headshot': 'CritDamageBonusScale',
    'cycle': 'FireRate', 'bps': 'RoundsPerSecond', 'burst_cycle': 'FireRate', 'bullet_speed': 'BulletSpeed',
    'range': 'WeaponRange', 'falloff_start': 'WeaponRange', 'falloff_end': 'WeaponRange', 'range_lvl': 'WeaponRange',
    'light_melee': 'LightMeleeDamage', 'heavy_melee': 'HeavyMeleeDamage', 'melee_lvl': 'MeleeDamage',
    'hp': 'MaxHealth', 'hp_lvl': 'MaxHealth', 'hp_regen': 'BaseHealthRegen',
    'bullet_resist': 'BulletArmorDamageReduction', 'bullet_resist_lvl': 'BulletArmorDamageReduction',
    'spirit_resist': 'TechArmorDamageReduction', 'spirit_resist_lvl': 'TechArmorDamageReduction',
    'headshot_taken': 'CritDamageReceivedScale', 'move': 'RunSpeed', 'sprint': 'SprintSpeed',
    'stamina': 'Stamina', 'stamina_regen': 'StaminaRegenPerSecond', 'ground_dash': 'DashSpeedInMeters',
    'air_dash': 'DashSpeedInMeters', 'spirit_lvl': 'TechPower',
}


@lru_cache(maxsize=1)
def _recent_cutoff() -> str:
    """Values changed after this date get the corner dot (the rest: history on hover only)."""
    from .tables_pages import _recent_cutoff as cutoff
    return cutoff(load_json('tables/heroes.json').get('date'))


def _hist_attrs(row: dict, col: dict, name: str) -> tuple[str, str]:
    """The Hero Stats cell's history on the hero page's own tiles — the same helper as the table
    (tables_pages.hist_attrs), so steps the column's rounding cannot show drop here too (they had drifted:
    8 such steps sat on hero heads, python audit 2026-10-04); directed like the table's (tables_pages.directed)."""
    cls = ['spirit'] if col['key'] in row.get('spirit_scaled', []) else []
    hcls, hattrs = hist_attrs(row['history'].get(col['key']), col['digits'], f'{name} · {col["label"]}',
                              _recent_cutoff(), (row.get('odir') or {}).get(col['key']))
    return ' '.join(cls + hcls), f' data-pol="{col["pol"]}" data-digits="{col["digits"]}"' + hattrs


def _real_steps(row: dict, key: str, digits: int) -> list:
    """The steps of a stat's history a reader sees: a value that changed (not the field's first appearance, null →
    value, and not a step its rounding hides)."""
    out = []
    for h in row.get('history', {}).get(key) or ():
        if h[2] is None:
            continue
        if _fmt(h[2], digits) != _fmt(h[3], digits):
            out.append(h)
    return out


# a stat at its neutral value says nothing (review 2026-10-05: "+Range / boon 0m" on 38 of 39 heroes,
# "+Bullet Resist / boon 0", "Headshot Taken × 1" on 42): hidden unless it ever moved
NEUTRAL = {'range_lvl': 0, 'bullet_resist_lvl': 0, 'spirit_resist_lvl': 0, 'headshot_taken': 1, 'ammo_shot': 1}
# …and a gun's pellet / burst details when it fires one pellet / one bullet a burst
NEEDS = {'pellet_spread': ('pellets', 1), 'pellets': ('pellets', 1), 'burst': ('burst', 1),
         'burst_cycle': ('burst', 1)}


def at_default(row: dict, key: str) -> bool:
    """The stat prints only a default (`NEUTRAL`, `NEEDS`): +0 range a boon, one pellet, one ammo a shot."""
    vals = row.get('values') or {}
    if key in NEUTRAL:
        v = vals.get(key)
        return v is not None and float(v) == NEUTRAL[key]
    if key in NEEDS:
        base, one = NEEDS[key]
        v = vals.get(base)
        return v is not None and float(v) == one
    return False


def says_nothing(row: dict, c: dict) -> bool:
    """A stat tile or row that would only print a default (`at_default`) with no real step in its history."""
    return at_default(row, c['key']) and not _real_steps(row, c['key'], c.get('digits', 2))


def _stat_src(key: str, rel: str) -> str | None:
    return icon(f'StatDesc:{STAT_ICON[key]}', rel) if key in STAT_ICON else None


def _stat_icon(key: str, rel: str) -> str:
    src = _stat_src(key, rel)
    return f'<img class="si" src="{esc(src)}" alt="" loading="lazy">' if src else '<span class="si"></span>'


def more_stats(row: dict, cols: list[dict], name: str, rel: str) -> str:
    """A hero with a stats row but none of the game's panels (no hero today): every stat, the gun's included, as open
    panels below the abilities (owner 2026-10-04: nothing folded by default); a hero with the game's panels has them
    there and behind their Advanced switch (hero_panels.advanced)."""
    panels = stat_tables(row, cols, name, rel, skip_keys=NOT_ON_HERO)
    if not panels:
        return ''
    return f'<h2>Stats</h2>{panels}'


def _cells(row: dict, cs: list[dict], name: str, rel: str) -> list[Row]:
    out = []
    for c in cs:
        v = row['values'].get(c['key'])
        if v is None or says_nothing(row, c):
            continue
        cls, attrs = _hist_attrs(row, c, name)
        label, unit = _split_unit(c['label'])           # "Ground Dash 0.72 s", not "Ground Dash (s) 0.72"
        ncls, note = note_parts(row.get('id', ''), c['key'], v)
        out.append(Row(esc(label), f'{_fmt(v, c["digits"])}{_unit_html(unit)}{note}', _stat_src(c['key'], rel),
                       vcls=f'{cls} {ncls}'.strip(), attrs=attrs))
    return out


def stat_tables(row: dict, cols: list[dict], name: str, rel: str = '../', skip: tuple[str, ...] = (),
                skip_keys: tuple[str, ...] = ()) -> str:
    """Stat groups flowing in columns (now_values: the one "today" component of units, items and Game systems);
    skip_keys are already on screen (the head strip) and are not repeated."""
    groups: dict[str, list[dict]] = {}
    for c in cols:
        if c['group'] not in skip and c['key'] not in skip_keys:
            groups.setdefault(c['group'], []).append(c)
    return now_flow([now_group(g, _cells(row, cs, name, rel)) for g, cs in groups.items()])


_UNIT = re.compile(r'^(.*?)\s*\(([^()]+)\)$')


def _split_unit(label: str) -> tuple[str, str]:
    """'Bullet Speed (m/s)' -> ('Bullet Speed', 'm/s'): in a narrow weapon cell the unit rides
    on the number, so the label fits one line."""
    m = _UNIT.match(label)
    return (m.group(1), m.group(2)) if m else (label, '')


def _unit_html(unit: str) -> str:
    return f'<span class="u">{esc(unit)}</span>' if unit else ''


def weapon_block(card: dict | None, row: dict | None, cols: list[dict], name: str, rel: str,
                 alt: dict | None = None, cards: list[dict] = ()) -> str:
    """The gun is not an ability: its own block, first — the game's Weapon / Vitality / Spirit panels when the stats
    row has them (`hero_panels.panels`). `alt`: the gun's alt fire (a Weapon_Secondary card: the files give it no text)
    as a line in the block — what changed it lately, its trail, its history (its rows are in the gun's group:
    hero_page.fold_alt) — over a compact row of its own numbers (`alt_cells`, Hero Stats' `alt`). Without a stats row
    (a hero in development) the block is the gun's name and that line, never an empty ability card; with one but no
    panels the gun's numbers are in the Stats panels (`more_stats`)."""
    wname = (card or {}).get('name') or (row or {}).get('weapon_name') or ''
    wid = (card or {}).get('id') or (row or {}).get('weapon')
    if not wid:
        # no gun of its own (a hero in development borrowing another's: `borrowed_gun`)
        return ('<section class="weapon-block px-frame" id="weapon"><div class="wb-id">'
                f'{img(None, "", "px", "abilities")}<div><div class="wb-kicker">Weapon</div>'
                '<div class="wb-name unnamed">No gun of its own yet</div></div></div></section>')
    # heroes in development often have no localized gun name yet: never show the internal id
    name_html = (f'<div class="wb-name">{esc(wname)}</div>' if wname and not wname.startswith('citadel_weapon_')
                 else '<div class="wb-name unnamed">No in-game name yet</div>')
    ic = entity_icon('abilities.vdata', wid, 'weapon', rel) if wid else None
    desc = f'<div class="wb-desc">{esc(card["desc"])}</div>' if card and card.get('desc') else ''
    game_panels = bool(row and row.get('panels'))
    # the game-style weapon panel carries no "History" link (owner 2026-10-22); the old block keeps it
    links = _gun_links(wid, wid, rel, history=not game_panels) if wid else ''
    lines = ''
    if alt:
        lines += (f'<div class="wb-alt"><span class="wb-alt-l">Alt fire</span>'
                  f'{_gun_links(alt["id"], wid or alt["id"], rel, history=not game_panels)}'
                  f'{alt_cells(row, alt["id"], name, rel)}</div>')
    if game_panels:
        # the game's own Weapon / Vitality / Spirit Stats panels and its Boon Rewards card (owner 2026-10-22)
        from .hero_panels import panels
        return panels(row, cols, name, rel, list(cards), name_html, links + desc, lines)
    # Hero Stats lists playable heroes only (hero_table.PLAYABLE_STATES; a borrowed stand-in gun is no gun)
    nums = '' if row else '<div class="wb-none">Gun numbers come with Hero Stats once the hero is playable</div>'
    return (f'<section class="weapon-block px-frame" id="weapon"><div class="wb-id">{img(ic, "", "px", "abilities")}'
            f'<div><div class="wb-kicker">Weapon</div>{name_html}{links}{desc}</div></div>'
            f'<div class="wb-nums">{nums}{lines}</div></section>')


# the alt fire's compact row: what it hits for, how fast, what it costs of the clip, how far (pipeline.hero_table
# ALT_COLUMNS; Viscous' goo ball 42 a shot, 5 ammo a shot, 38 m/s)
ALT_SHOWN = ('dps', 'bullet_dmg', 'pellets', 'bps', 'clip', 'ammo_shot', 'reload', 'bullet_speed', 'range')
ALT_LABEL = {**WEAPON_TOP, 'ammo_shot': 'Ammo/shot'}


@lru_cache(maxsize=1)
def _alt_columns() -> dict[str, dict]:
    return {c['key']: c for c in load_json('tables/heroes.json').get('alt_columns') or []}


def alt_cells(row: dict | None, aid: str, name: str, rel: str) -> str:
    """The alt fire's numbers today as one compact row of cells under its "Alt fire" line, each with its history on
    hover like the gun's; '' when Hero Stats has none for this alt fire. A default (one pellet) is left out even when
    its history moved: the steps were an older alt fire's (Viscous' five-pellet one, removed 2024-08-01)."""
    alt = (row or {}).get('alt') or {}
    if alt.get('weapon') != aid:
        return ''
    cols = _alt_columns()
    sub = {'values': alt.get('values') or {}, 'history': alt.get('history') or {}}
    out = []
    for k in ALT_SHOWN:
        c, v = cols.get(k), sub['values'].get(k)
        if not c or v is None or at_default(sub, k):
            continue
        cls, attrs = _hist_attrs(sub, c, f'{name} · Alt fire')
        label, unit = _split_unit(c['label'])
        out.append(f'<div class="wcell {cls}"{attrs}>{_stat_icon(k, rel)}'
                   f'<span class="v">{_fmt(v, min(c["digits"], WEAPON_DIGITS))}{_unit_html(unit)}</span>'
                   f'<span class="l">{esc(ALT_LABEL.get(k, label))}</span></div>')
    return f'<div class="wb-alt-cells">{"".join(out)}</div>' if out else ''


def _gun_links(aid: str, group: str, rel: str, history: bool = True) -> str:
    """A gun's (or its alt fire's) last change, trail squares and "History" — the ability card's head line.
    `group`: the gun whose history group holds the rows (an alt fire's are in its gun's); `history=False`: no
    "History" link (the game-style weapon panel, owner 2026-10-22)."""
    from .trail import trail_html
    hist = f'<a class="ac-hist" href="#ab-{esc(group)}">History</a>' if history else ''
    return (f'<div class="wb-links">{last_change(aid, group)}{hist}'
            f'{trail_html("abilities.vdata:" + aid, None, rel, local=True)}</div>')


def prop_src(css: str | None, rel: str) -> str | None:
    """The property's icon from the in-game tooltip (m_strCSSClass -> icons/stats/prop), None without one."""
    return icon(f'prop:{css}', rel) if css else None


def prop_icon(css: str | None, rel: str) -> str:
    src = prop_src(css, rel)
    return f'<img class="pi" src="{esc(src)}" alt="" loading="lazy">' if src else '<span class="pi"></span>'


def scale_html(r: dict) -> str:
    """"+0.5×Spirit", "−0.186×Spirit" (not "+-"), "+4×Boon" for what the coefficient really multiplies; '' without."""
    if not r.get('scale'):
        return ''
    return (f'<span class="scale">{"+" if r["scale"] >= 0 else "−"}{abs(round(r["scale"], 4)):g}'
            f'×{esc(r.get("scale_by") or "Spirit")}</span>')


def prop_values(rows: list[dict], rel: str) -> list[Row]:
    """An item section's properties as rows of the "today" component (now_values): the tooltip's icon, the label,
    the value with its scaling under it, the game's colour for spirit / bullet damage and healing (`p-<css>`)."""
    return [Row(esc(r['label']), f'{esc(r["value"])}{scale_html(r)}', prop_src(r.get('css'), rel),
                cls=f'p-{esc(r.get("css") or "")}') for r in rows]


def prop_rows(rows: list[dict], rel: str) -> str:
    out = []
    for r in rows:
        css = r.get('css') or ''
        out.append(f'<tr class="p-{esc(css)}"><td>{prop_icon(css, rel)}{esc(r["label"])}</td>'
                   f'<td class="v">{esc(r["value"])}{scale_html(r)}</td></tr>')
    return ''.join(out)


def ability_card(c: dict, rel: str, slot_label: str = '') -> str:
    ic = entity_icon('abilities.vdata', c['id'], c['kind'], rel, c.get('name'), c.get('owner'))
    hdr = ''.join(f'<span class="chip p-{esc(h.get("css") or "")}">{prop_icon(h.get("css"), rel)}'
                  f'{esc(h["label"])} <b>{esc(h["value"])}</b></span>' for h in c.get('header', []))
    rows = prop_rows(c.get('important', []) + c.get('basic', []), rel)
    table = f'<table class="kvt">{rows}</table>' if rows else ''
    desc = f'<div class="ac-desc">{esc(c["desc"])}</div>' if c.get('desc') else ''
    # a tier with neither text nor bonuses is not drawn: 97 bare "T1 / T2 / T3" lines sat on the cards of
    # heroes still in development (python audit 2026-10-04)
    tiers = ''.join(
        f'<div class="tier"><span class="tn">T{t["tier"]}</span><span class="tt">'
        f'{esc(t["text"] or ", ".join(b["label"] + " " + b["value"] for b in t["bonuses"]))}</span></div>'
        for t in c.get('tiers', []) if t.get('text') or t.get('bonuses'))
    name = display_name(c)
    from .cards import ability_plate
    from .trail import trail_html
    last_html = last_change(c['id'])
    plate = ability_plate(ic, 'abilities', c.get('slot') == ULT_SLOT)
    key = 'abilities.vdata:' + c['id']
    return (f'<div class="ability-card px-frame" id="{esc(c["id"])}"><div class="ac-head">{plate}'
            f'<div class="ac-id"><div class="ac-name">{esc(name)}</div><div class="ac-sub">{esc(slot_label)}{last_html}'
            f'<a class="ac-hist" href="#ab-{esc(c["id"])}">History</a></div>'
            f'{trail_html(key, None, rel, local=True)}</div></div>'
            f'{"<div class=ac-hdr>" + hdr + "</div>" if hdr else ""}{desc}{table}'
            f'{"<div class=tiers>" + tiers + "</div>" if tiers else ""}</div>')


def last_change(aid: str, ab: str | None = None) -> str:
    """What happened to an ability or gun lately: the last patch that touched it, its tag counters and date — it
    opens that patch's band in the history below, not the patch archive (owner 2026-10-04). `ab`: the history group
    it lands in (an alt fire's rows are in its gun's group)."""
    from .render import TAG_ORDER, pip
    from .trail import last_counts
    last = last_counts(f'abilities.vdata:{aid}')
    if not last:
        return ''
    prow, counts = last
    pips = ''.join(pip(t, n) for t, n in sorted(counts.items(), key=lambda kv: TAG_ORDER.get(kv[0], 9)))
    return (f'<a class="ac-last" href="#p-{esc(prow["id"])}" data-p="{esc(prow["id"])}" '
            f'data-ab="{esc(ab or aid)}"><span class="tsum">{pips}</span> {esc(prow["date"])}</a>')


def has_content(c: dict) -> bool:
    """A card with something to read: text, header values, property rows or a tier (an alt fire and a gun in
    development are bare: Viscous' "Alt weapon" was a 579 px empty card that pushed Goo Ball to a row of its own)."""
    return bool(c.get('desc') or c.get('header') or c.get('important') or c.get('basic')
                or any(t.get('text') or t.get('bonuses') for t in c.get('tiers', [])))


def prerelease_kit(hid: str, ents_by_id: dict, by_ent: dict) -> set[str]:
    """The hero's nameless abilities from before its release that never shipped: gone from the files, and every change
    they had came while the hero was in development (Shiv's "Dive" and "Blood Rage" of 2024, Drifter's "Ability 1"):
    their stand-in names read like the kit's (#39)."""
    out = set()
    for e in ents_by_id.values():
        if e.get('owner') != hid or e.get('alive') or (e.get('name') and e['name'] != e['id']):
            continue
        rows = [c for _, ch in by_ent.get(f'abilities.vdata:{e["id"]}', []) for c in ch]
        if rows and all(c.get('status') == 'unreleased' for c in rows):
            out.add(e['id'])
    return out


def _owned_keys(hid: str, mine: list[dict], ents_by_id: dict, rel: str, skip: set[str] = frozenset(),
                parents: dict[str, str] | None = None, prerelease: set[str] = frozenset()) -> list[tuple]:
    """History entities in page order: base stats, weapon, abilities by slot, the rest by name. `skip`: ids whose
    rows sit in another group (an alt fire's are its gun's); `parents`: a nameless sub-ability -> the ability it
    belongs to ("Ava · trigger" with Ava's icon, not "Catform trigger"); `prerelease`: stand-in names marked
    "(pre-release)" (`prerelease_kit`)."""
    keys = [(f'heroes.vdata:{hid}', 'Base stats', hero_icon(hid, rel))]
    slot_of = {c['id']: c.get('slot') for c in mine}
    owned = [e for e in ents_by_id.values() if e.get('owner') == hid and e['id'] not in skip]
    parents = parents or {}

    def rank(e: dict) -> tuple:
        s = slot_of.get(e['id'])
        return (SLOT_ORDER.index(s) if s in SLOT_ORDER else len(SLOT_ORDER), e.get('name') or '')
    for e in sorted(owned, key=rank):
        par = ents_by_id.get(parents.get(e['id'], ''))
        if par:
            nm = f'{display_name(par)} · {e["id"][len(par["id"]) + 1:].replace("_", " ")}'
            ic = entity_icon('abilities.vdata', par['id'], par.get('kind', ''), rel, display_name(par), hid)
        else:
            nm = display_name(e)                 # its owner is this hero
            ic = entity_icon('abilities.vdata', e['id'], e.get('kind', ''), rel, nm, hid)
            if e['id'] in prerelease:
                nm = f'{nm} (pre-release)'
        keys.append((f'abilities.vdata:{e["id"]}', nm, ic))
    return keys


_ALT_GUN = re.compile(r'^citadel_weapon_.+(?:_alt|_set_?2)$')


def borrowed_gun(hid: str, gun: str | None, ents_by_id: dict) -> bool:
    """The hero's gun belongs to another hero (the files give a hero in development a stand-in: five fired Infernus'
    Incendiary Remarks, whose last change and "History" link on their pages pointed at nothing; review 2026-10-05)."""
    owner = (ents_by_id.get(gun) or {}).get('owner') if gun else None
    return bool(owner) and owner != hid


def alt_guns(hid: str, gun: str | None, ents_by_id: dict) -> list[str]:
    """The hero's alt fire guns (citadel_weapon_viscous_set_2, the removed …_alt): the files give them no name, and
    their history repeated the gun's (Viscous 2024-07-18 "Ammo 20 → 21" twice)."""
    return sorted(e['id'] for e in ents_by_id.values()
                  if e.get('owner') == hid and e['id'] != gun and _ALT_GUN.match(e['id']))


def sub_parents(hid: str, mine: list[dict], ents_by_id: dict) -> dict[str, str]:
    """A nameless sub-ability no slot binds -> the owned ability whose id it extends (ability_nano_pounce_instant ->
    …_pounce, …_catform_trigger -> …_catform): Calico's history showed "Pounce instant", "Catform trigger"."""
    slotted = {c['id'] for c in mine}
    owned = {e['id']: e for e in ents_by_id.values() if e.get('owner') == hid and e.get('kind') != 'weapon'}
    out = {}
    for eid, e in owned.items():
        if eid in slotted or (e.get('name') and e['name'] != eid):
            continue
        cands = [p for p in owned if p != eid and eid.startswith(p + '_') and owned[p].get('name')
                 and owned[p]['name'] != p]
        if cands:
            out[eid] = max(cands, key=len)
    return out


def _sig(c: dict) -> tuple:
    return (str(c.get('label')), str(c.get('old_s')), str(c.get('new_s')))


def fold_alt(by_ent: dict, gun: str, alts: list[str]) -> dict:
    """by_ent with the alt fire's rows in its gun's group, "Alt fire: …" — a row the gun has in the same band with
    the same label and values is said once. Returns a new mapping; `by_ent` is shared and stays as it is."""
    return fold_into(by_ent, gun, alts, 'Alt fire: ')


def fold_into(by_ent: dict, into: str, ids: list[str], prefix: str = '') -> dict:
    """by_ent with the rows of `ids` in the group of `into` (labels prefixed with `prefix`); a row `into` has in the
    same band with the same label and values is said once. A new mapping: `by_ent` is shared and stays as it is."""
    gk = f'abilities.vdata:{into}'
    bands = {row['id']: (row, list(ch)) for row, ch in by_ent.get(gk, [])}
    for a in ids:
        for row, ch in by_ent.get(f'abilities.vdata:{a}', []):
            row_, have = bands.setdefault(row['id'], (row, []))
            seen = {_sig(c) for c in have}
            have += [{**c, 'label': f'{prefix}{c.get("label")}'} if prefix else c for c in ch if _sig(c) not in seen]
    out = {**by_ent, gk: sorted(bands.values(), key=lambda rc: rc[0]['date'])}
    for a in ids:
        out.pop(f'abilities.vdata:{a}', None)
    return out


_GUN_TEMPLATE = re.compile(r'^(citadel_weapon_\w+?)_shared_(?:base|weapon_info)$')


def gun_templates(hid: str, ents_by_id: dict) -> dict[str, str]:
    """A gun's template entries -> the gun (Holliday's citadel_weapon_astro_set_shotgun_shared_base and …_weapon_info
    hold what the shotgun and its backwards copy share): their rows read "Weapon (shotgun) · shared base" as a gun of
    their own (#40.2)."""
    return {e['id']: m.group(1) for e in ents_by_id.values()
            if e.get('owner') == hid for m in [_GUN_TEMPLATE.match(e['id'])] if m and m.group(1) in ents_by_id}


def drop_parent_rows(by_ent: dict, parents: dict[str, str]) -> dict:
    """A sub-ability's row its parent shows in the same band with the same label and values goes (Calico's "Pounce"
    and "Pounce · instant" both read "Movement Slow 30% → 24%" on 2026-09-16)."""
    out = dict(by_ent)
    for child, par in parents.items():
        ck, pk = f'abilities.vdata:{child}', f'abilities.vdata:{par}'
        mine = {row['id']: {_sig(c) for c in ch} for row, ch in by_ent.get(pk, [])}
        rows = [(row, kept) for row, ch in by_ent.get(ck, [])
                for kept in [[c for c in ch if _sig(c) not in mine.get(row['id'], ())]] if kept]
        out[ck] = rows
    return out


def history_folds(hid: str, cards: dict, table_row: dict | None, ents_by_id: dict) -> dict[str, str]:
    """ability id -> the id whose rows it repeats on the hero's page: an alt fire -> its gun (fold_alt), a nameless
    sub-ability -> its parent (drop_parent_rows). The change matrix drops the same repeats, so its cell weighs what
    the page's band weighs (Shiv 2025-05-08: band 1 DEL, cell 2; Tengu 2024-06-06: band 1 NEW, cell 3; 2026-10-06)."""
    mine = current_cards(cards, hid)
    weapon_card = next((c for c in mine if c.get('slot') == 'Weapon_Primary'), None)
    gun = (weapon_card or {}).get('id') or (table_row or {}).get('weapon')
    if borrowed_gun(hid, gun, ents_by_id):
        gun = None
    out = {a: gun for a in (alt_guns(hid, gun, ents_by_id) if gun else [])}
    out.update(sub_parents(hid, mine, ents_by_id))
    out.update(gun_templates(hid, ents_by_id))
    return out


@lru_cache(maxsize=1)
def every_history_fold() -> dict[str, str]:
    """`history_folds` of every hero: ability id -> the id whose rows it repeats on its hero's page."""
    cards = load_json('abilities.json')['abilities']
    trow = {t['id']: t for t in load_json('tables/heroes.json')['heroes']}
    ents = load_json('entities.json')['entities']
    abil_by_id = {e['id']: e for e in ents if e['file'] == 'abilities.vdata'}
    out: dict[str, str] = {}
    for h in ents:
        if h['file'] == 'heroes.vdata' and not h.get('template'):
            out.update(history_folds(h['id'], cards, trow.get(h['id']), abil_by_id))
    return out


def repeats_dropped(changes: list[dict], of: list[dict]) -> list[dict]:
    """`changes` without the rows `of` already says (same label and values): what fold_alt / drop_parent_rows keep."""
    said = {_sig(c) for c in of}
    return [c for c in changes if _sig(c) not in said]


def removed_parts(hid: str, mine: list[dict], ents_by_id: dict) -> set[str]:
    """The hero's abilities its kit no longer has: gone from the files, or bound in a slot once and not today
    (Calico's Nekomata Ward). One no slot ever bound that is still in the files is a part of today's kit — a recast
    or a piece's move (Solomon's "Move King", "Move Piece" sat under "Removed", review 2026-10-17)."""
    now = {c['id'] for c in mine}
    return {f'abilities.vdata:{e["id"]}' for e in ents_by_id.values() if e.get('owner') == hid
            and e['id'] not in now and (not e.get('alive') or e.get('ability_slot') in SLOT_ORDER)}


def current_cards(cards: dict, hid: str) -> list[dict]:
    """The hero's cards as the game shows them: the guns and the four abilities its build binds now.
    Abilities it no longer binds stay in the files (Calico's Nekomata Ward, Catform pounce) and keep
    their history below, but get no card (user, 2026-10-03); so do the shared movement abilities."""
    mine = [c for c in cards.values() if c.get('owner') == hid and c.get('slot') in SLOT_ORDER]
    return sorted(mine, key=lambda c: SLOT_ORDER.index(c['slot']))


# the "Now" column: every stat heroes differ in, by the panels of the game (owner 2026-12-23: twelve of them, a date under
# each, read as "not all of it" and took the whole screen). (Hero Stats column, its word, digits, the column of its gain
# per boon); the gun's, gun's alt fire's and handling details stay in the Stats tab
NOW = (
    ('Weapon', (('dps', 'DPS', 1, None), ('dps_max', 'Max DPS', 1, None), ('bullet_dmg', 'Bullet damage', 2, 'bullet_dmg_lvl'),
                ('pellets', 'Pellets', 0, None), ('bps', 'Shots per second', 2, None), ('fire_rate', 'Fire rate', 1, None),
                ('clip', 'Ammo', 0, None), ('reload', 'Reload', 2, None), ('headshot', 'Headshot', 2, None),
                ('bullet_speed', 'Bullet speed', 0, None), ('falloff_start', 'Falloff from', 1, None), ('falloff_end', 'Falloff to', 1, None))),
    ('Melee', (('light_melee', 'Light', 0, 'melee_lvl'), ('heavy_melee', 'Heavy', 0, None))),
    ('Vitality', (('hp', 'Health', 0, 'hp_lvl'), ('hp_regen', 'Health regen', 2, None), ('bullet_resist', 'Bullet resist', 1, 'bullet_resist_lvl'),
                  ('spirit_resist', 'Spirit resist', 1, 'spirit_resist_lvl'), ('melee_resist', 'Melee resist', 1, None),
                  ('debuff_resist', 'Debuff resist', 1, None), ('headshot_taken', 'Headshot taken', 2, None),
                  ('bullet_lifesteal', 'Bullet lifesteal', 1, None))),
    ('Mobility', (('move', 'Move speed', 1, None), ('sprint', 'Sprint', 1, None), ('stamina', 'Stamina', 0, None),
                  ('stamina_regen', 'Stamina regen', 2, None), ('ground_dash', 'Ground dash', 2, None), ('air_dash', 'Air dash', 2, None))),
    ('Spirit', (('spirit_lvl', 'Spirit power', 0, 'spirit_lvl'),)),
)
# beside the open Stats tab the column would repeat the game's panels (owner 2026-12-23): there it holds the numbers they lack.
# `None` digits: only what a boon adds (the panel has the value). The gun's engine fields stay in Hero Stats ("Advanced")
MORE = (
    ('Weapon', (('dps', 'DPS', None, None), ('dps_max', 'Max DPS', 1, None), ('bullet_dmg_max', 'Max bullet damage', 2, None),
                ('headshot', 'Headshot', 2, None), ('pellets', 'Pellets', 0, None), ('reload_full', 'Full reload', 2, None),
                ('full_clip', 'Full clip', 2, None), ('windup', 'Windup', 2, None), ('spread', 'Spread', 2, None),
                ('bullet_radius', 'Bullet radius', 2, None), ('gravity', 'Bullet gravity', 2, None), ('range', 'Max range', 0, None))),
    ('Melee', (('heavy_melee', 'Heavy', None, None), ('light_every', 'Light interval', 2, None), ('melee_angle', 'Half angle', 0, None))),
    ('Vitality', (('bullet_resist_lvl', 'Bullet resist', 0, 'bullet_resist_lvl'), ('spirit_resist_lvl', 'Spirit resist', 0, 'spirit_resist_lvl'),
                  ('bullet_ls_eff', 'Bullet lifesteal eff.', 0, None))),
    ('Mobility', (('crouch', 'Crouch', 2, None), ('ground_dash', 'Ground dash', 2, None), ('air_dash', 'Air dash', 2, None),
                  ('jump', 'Jump speed', 2, None), ('hero_gravity', 'Hero gravity', 0, None), ('air_control', 'Air control', 0, None),
                  ('air_accel', 'Air acceleration', 0, None), ('collision_r', 'Body radius', 2, None), ('step_h', 'Step height', 2, None))),
)


def _now_cell(tag: str, row: dict, col: dict | None, name: str, digits: int, plus: bool = False) -> str:
    """One number of the "Now" column with its own history card, as its Hero Stats cell has; the raised gain from Spirit
    Power after it (`tables_pages._growth`)."""
    from .tables_pages import _growth
    v = row['values'].get(col['key']) if col else None
    if v is None or (plus and not v):
        return ''
    cls, attrs = _hist_attrs(row, col, name)
    grown, hcls, attrs = _growth(None if plus else (row.get('grow') or {}).get(col['key']), f'{name} · {col["label"]}',
                                 _recent_cutoff(), cls.split(), attrs)
    unit = '' if plus else _unit_html(_split_unit(col['label'])[1])
    text = f'{"+" if plus and v > 0 else ""}{_fmt(v, digits)}{unit}{grown}'
    at = f' class="{" ".join(hcls)}"' if hcls else ''
    return f'<{tag}{at}{attrs}>{text}</{tag}>'


def now_column(row: dict | None, cols: list[dict], name: str, panels: bool = False) -> str:
    """The hero's numbers today by panel, a line each: the stat, its value, what a boon adds; what each was before is in
    its card (hover, tap), as in Hero Stats. '' without a Hero Stats row. A stat the hero does not have, or that prints
    only a default, has no line. A borrowed gun's numbers (`borrowed_gun`: no weapon in the row) are not the hero's.
    `panels`: the Stats tab has the game's panels, so beside it the column shows `MORE`, what they lack."""
    if not row:
        return ''
    now = _now_sections(row, cols, name, NOW)
    more = _now_sections(row, cols, name, MORE, every=True) if panels else ''
    if not now:
        return ''
    two = f'<div class="now-more"><h2>More stats</h2>{more}</div>' if more else ''
    return f'<aside class="ep-now ep-side{" two" if two else ""}"><div class="now-main"><h2>Now</h2>{now}</div>{two}</aside>'


def _now_sections(row: dict, cols: list[dict], name: str, groups: tuple, every: bool = False) -> str:
    """The panels of `groups`, a line a stat. `every`: a default prints too (a number no other place on the tab has)."""
    from .tables_pages import boon_attrs
    by_key = {c['key']: c for c in cols}
    out = []
    for group, stats in groups:
        if group == 'Weapon' and not row.get('weapon'):
            continue
        lines, gains = [], False
        for key, label, digits, per in stats:
            c = by_key.get(key)
            if not c or (key != per and not every and (says_nothing(row, c) or not _now_has(row, key))):
                continue
            value = '' if key == per or digits is None else _now_cell('b', row, c, name, digits)
            gain = _now_cell('i', row, by_key.get(per), name, 3, plus=True) if per else ''
            if not per and (m := re.search(r'data-per="([^"]+)"', boon_attrs(row, c))):
                gain = f'<i>+{_fmt(float(m.group(1)), 2)}</i>'        # DPS and the heavy melee: worked out, no field
            if not value and not gain:
                continue
            gains = gains or bool(gain)
            lines.append(f'<div class="nw"><span>{esc(label)}</span>{value or "<b></b>"}{gain or "<i></i>"}</div>')
        if lines:
            out.append(f'<h3>{group}{"<i>per boon</i>" if gains else ""}</h3>{"".join(lines)}')
    return ''.join(f'<section>{g}</section>' for g in out)


def _now_has(row: dict, key: str) -> bool:
    """A resist or lifesteal at 0 with nothing raising it is no stat of the hero; one Spirit Power or a boon raises is."""
    grow = ((row.get('grow') or {}).get(key) or {}).get('now')
    return bool(row['values'].get(key)) or grow is not None or bool(row['values'].get(f'{key}_lvl'))


def hero_picker(name: str, own: str, peers: list[tuple[str, str]]) -> str:
    """The heroes by name; a choice opens the page (scripts.js hero-jump). One out of the list (in development) stands
    first, so the box never names another hero."""
    if not peers:
        return ''
    rows = peers if any(href == own for href, _ in peers) else [(own, name), *peers]
    return ('<select class="sec-jump" aria-label="Hero">' + ''.join(
        f'<option value="{esc(href)}"{" selected" if href == own else ""}>{esc(nm)}</option>' for href, nm in rows)
        + '</select>')


def head_counts(told: dict) -> str:
    """BUFF and NERF over every patch and what the notes left out, at the head's right: the filter's own numbers."""
    from .render import pip
    tally, hidden = told.get('tally') or {}, told.get('hidden') or 0
    parts = [pip(t, tally[t]) for t in ('buff', 'nerf') if tally.get(t)]
    if hidden:
        parts.append(f'<a class="eye-link" href="#hidden" aria-label="{hidden} not in patch notes">{mark("hidden")}{hidden}</a>')
    return f'<div class="hh-n">{"".join(parts)}</div>' if parts else ''


def page_tabs(panels: list[tuple[str, str, str]]) -> str:
    """History | Stats | Abilities (scripts.js tabs): the first with something in it is open; one alone needs no row."""
    got = [p for p in panels if p[2]]
    row = ''.join(f'<button class="ep-tab{" on" if i == 0 else ""}" data-tab="{k}" aria-pressed="{"false" if i else "true"}">'
                  f'{esc(lbl)}</button>' for i, (k, lbl, _) in enumerate(got))
    return ((f'<div class="ep-tabs">{row}</div>' if len(got) > 1 else '') + '<div class="ep-body">' + ''.join(
        f'<section class="tab-panel{" on" if i == 0 else ""}" id="{k}">{html}</section>'
        for i, (k, _, html) in enumerate(got)) + '</div>')


def hero_page(h: dict, cards: dict, table_row: dict | None, cols: list[dict], ents_by_id: dict,
              by_ent, by_subject, pickups: list[dict] = (), peers: list[tuple[str, str]] = ()) -> str:
    """`pickups`: what the hero's abilities drop (game_map.pickup_owner: Violet's sketches), after its abilities in
    the history (owner 2026-10-21, question 13: they sat in Game › Pickups). `peers`: (page, name) of the heroes the
    picker lists.
    The page (redesign of 2026-12-23): the main numbers on the left, the filter on the right, the head with its curve
    and the tabs History | Stats | Abilities between them — the history stood 1600px down under everything else."""
    rel = '../'
    hid = h['id']
    name = display_name(h)
    portrait = icon(f'heroes/card:{hid}', rel) or icon(f'heroes/vertical:{hid}', rel) or hero_icon(hid, rel)
    mine = current_cards(cards, hid)
    chips = []
    state = h.get('state')
    if not h.get('alive'):
        chips.append(tag_badge('del', 'REMOVED'))
    elif state == 'EHeroDevState_PreRelease':
        chips.append('<span class="chip">pre-release</span>')
    elif state != 'EHeroDevState_Release':
        chips.append(f'<span class="chip dev">{mark("unreleased")}in development</span>')
    if table_row and table_row.get('type'):
        chips.append(f'<span class="chip">{esc(table_row["type"].rsplit("_", 1)[-1])}</span>')
    if 'base body' in cosmetics()['heroes'].get(hid, ()):
        # the body a skin is put on is in the files (pipeline/cosmetics.py): skins are being made — said so, not in
        # the files' words ("skin base in files" told a reader nothing; visual pass 2026-10-17, round 2)
        chips.append(f'<span class="chip">{SKIN_CHIP}</span>')
    from .text_rows import former_names
    was = former_names(by_ent, f'heroes.vdata:{hid}', name)
    if was:          # renamed in development (Slork → Fathom): the names its history uses
        chips.append(f'<span class="chip">was {esc(" · ".join(was))}</span>')
    weapon_card = next((c for c in mine if c.get('slot') == 'Weapon_Primary'), None)
    alt_card = next((c for c in mine if c.get('slot') == 'Weapon_Secondary'), None)
    gun = (weapon_card or {}).get('id') or (table_row or {}).get('weapon')
    if borrowed_gun(hid, gun, ents_by_id):
        # a hero in development fires another hero's gun as a stand-in (Violet, Baba, Nurse Harrow: Infernus'
        # Incendiary Remarks): no gun of its own — its name, last change and history are the other hero's
        weapon_card, alt_card, gun = None, None, None
        table_row = {**table_row, 'weapon': None, 'weapon_name': None} if table_row else None
    alts = alt_guns(hid, gun, ents_by_id) if gun else []
    # the guns are the weapon block (with a stats row its numbers, else its name): the ability grid holds the four
    # ability slots only, so the ultimate never sits alone on a second row (Viscous' empty "Alt weapon" card)
    weapon = (weapon_block(weapon_card, table_row if gun else None, cols, name, rel,
                           alt_card if alt_card and alt_card['id'] in alts else None, mine)
              if weapon_card or table_row else '')
    abil_cards = [ability_card(c, rel, SLOT_LABEL.get(c.get('slot', ''), c.get('slot', '')))
                  for c in mine if str(c.get('slot', '')).startswith('Signature_') and has_content(c)]
    abil = ('<h2 class="vh">Abilities</h2><div class="ability-grid">' + ''.join(abil_cards) + '</div>') if abil_cards else ''
    game_panels = bool(gun and table_row and table_row.get('panels'))
    if game_panels:
        # the game's panels show what the game shows; everything else from the files is in the same panels behind
        # their Advanced switch (owner 2026-10-22, hero_panels.adv_tiles), not in a Stats block under the abilities
        stats = weapon
    else:
        stats = weapon + (more_stats(table_row, cols, name, rel) if table_row else '')
    parents = sub_parents(hid, mine, ents_by_id)
    templates = gun_templates(hid, ents_by_id)
    keys = _owned_keys(hid, mine, ents_by_id, rel, skip=(set(alts) if gun else set()) | set(templates),
                       parents=parents, prerelease=prerelease_kit(hid, ents_by_id, by_ent))
    from .game_systems import name_of
    keys += [(f'misc.vdata:{e["id"]}', name_of(f'misc.vdata:{e["id"]}', e), entity_icon(e['file'], e['id'], '', rel))
             for e in sorted(pickups, key=lambda e: (e['id'].endswith('_base'), e.get('name') or ''))]
    hist_ents = drop_parent_rows(fold_alt(by_ent, gun, alts) if gun and alts else by_ent, parents)
    for tmpl, real in templates.items():
        hist_ents = fold_into(hist_ents, real, [tmpl])
    ults = frozenset(f'abilities.vdata:{c["id"]}' for c in mine if c.get('slot') == ULT_SLOT)
    from .dynamics_page import part_of
    areas = {f'heroes.vdata:{hid}': 'stats'}
    areas |= {f'abilities.vdata:{e["id"]}': part_of(e) for e in ents_by_id.values() if e.get('owner') == hid}
    areas |= {f'misc.vdata:{e["id"]}': 'abil' for e in pickups}
    gone = removed_parts(hid, mine, ents_by_id)
    chip_of = {f'abilities.vdata:{c}': f'abilities.vdata:{p}' for c, p in parents.items()}
    told: dict = {}
    hist = history_table(keys, [name], hist_ents, by_subject, rel, areas=areas, gone=gone,
                         in_dev=state not in ('EHeroDevState_Release', 'EHeroDevState_PreRelease'), ults=ults,
                         every_label='For all heroes', chip_of=chip_of, facts_out=told, rail=True)
    from .history_view import head_strip
    pic = (f'<img class="portrait px-frame" src="{esc(portrait)}" alt="{esc(name)}">' if portrait
           else img(None, name, 'portrait px-frame', 'hero'))
    from .common import section_tabs, slug
    own = slug(h['file'], hid).rpartition('/')[2]
    nav = section_tabs('heroes', '', rel, here=name, extra=hero_picker(name, own, list(peers)))
    # portrait and the name block are the head grid's own items: under 980px the portrait keeps the name beside it; a
    # hero in development whose only picture is its name (extract_icons.name_placeholder) shows the hero glyph
    head = (f'<div class="hero-head">{pic}'
            f'<div class="hh-id"><h1>{esc(name)}</h1><div class="chips">{"".join(chips)}</div>'
            f'{first_seen(h["first"])}</div>{head_counts(told)}{head_strip(told)}</div>')
    now = now_column(table_row, cols, name, game_panels)
    bar = told.get('bar') or ''
    side = f'<aside class="ep-filter ep-side"><h2>Filter</h2>{bar}</aside>' if bar else ''
    cls = 'ep' + ('' if now else ' no-now') + ('' if side else ' no-filter')
    tabs = page_tabs([('t-history', 'History', hist), ('t-stats', 'Stats', stats), ('t-abilities', 'Abilities', abil)])
    body = f'{nav}<div class="{cls}" data-open="t-history">{now}{head}{side}{tabs}</div>'
    return page(name, body, rel, 'heroes', description=f'Deadlock {name}: every change to its stats and abilities',
                cls='entity')
