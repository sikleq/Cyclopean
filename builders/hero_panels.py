"""The hero page's stats as the game's own panels (owner 2026-10-22: "like the game's", in place of the stat tiles):
Weapon / Vitality / Spirit Stats — the hero card of the shop (panorama citadel_hero_stats_{weapon,armor,tech}_panel)
— and the Boon Rewards card. What each panel lists, in what order and under which name is the game's
(pipeline/hero_panels.py); a value a Hero Stats column holds keeps that column's history on hover, like the tiles did.

The look follows the game's stylesheets (citadel_hero_stats_panels_shared.css): the category paper behind each panel,
a two-column grid of dark tiles, a stat at its neutral value at half opacity (.isZeroValue), a stat that grows with
Spirit Power in a spirit frame with its "× scale" badge (citadel_stat_scaling_label.css), the gun's name, tags, DPS
and falloff range in the weapon panel's head (no gun picture: owner 2026-10-22)."""
from __future__ import annotations

from functools import lru_cache
import re

from .common import esc, icon, load_json

# the game prints these to a set precision (Warden: "17.3 Bullet Damage" for 17.34, "290m/s", "66 DPS"); the rest
# with two decimals at most, trailing zeros dropped ("3.81", "4.5s", "2")
DIGITS = {'EBulletDamage': 1, 'EBulletSpeed': 0, 'EMaxHealth': 0, 'EWeaponDPS': 0, 'EClipSize': 0, 'EStamina': 0}
# a stat most heroes do not start with: the game's panel prints 0%
STARTS_AT_ZERO = frozenset({'EBulletArmorDamageReduction', 'ETechArmorDamageReduction', 'EMeleeResist', 'EDebuffResist',
                            'EBulletLifesteal'})
BOONS_COL = {'key': 'boons', 'label': 'Boons', 'digits': 0, 'pol': 1}


@lru_cache(maxsize=1)
def _labels() -> dict:
    return load_json('tables/heroes.json').get('panel_labels') or {}


def text(key: str) -> str:
    return (_labels().get('text') or {}).get(key) or ''


def stat_label(stat: str) -> str:
    from pipeline.hero_panels import loc_key
    return (_labels().get('stats') or {}).get(stat) or loc_key(stat).removeprefix('StatDesc_')


def _num(v: float, stat: str) -> str:
    from pipeline.hero_panels import PERCENT
    from .tables_pages import _fmt
    digits = 0 if stat in PERCENT else DIGITS.get(stat, 2)
    return _fmt(round(v, 6), digits)


def _unit(stat: str) -> str:
    from pipeline.hero_panels import PERCENT, UNIT
    u = '%' if stat in PERCENT else UNIT.get(stat, '')
    return f'<span class="u">{esc(u)}</span>' if u else ''


def _scale_badge(row: dict, stat: str, rel: str) -> str:
    """The game's "× 0.008" under a spirit arrow: what one Spirit Power adds to the stat (m_mapScalingStats)."""
    s = (row.get('scaling') or {}).get(stat)
    if not s:
        return ''
    return (f'<span class="gp-sc"><img src="{rel}icons/shop/scale_spirit.webp" alt="" loading="lazy">'
            f'<span>× {esc(f"{s:g}")}</span></span>')


def value_of(row: dict, stat: str) -> float | None:
    from pipeline.hero_panels import COLUMN
    if stat in COLUMN:
        v = (row.get('values') or {}).get(COLUMN[stat])
        return 0.0 if v is None and stat in STARTS_AT_ZERO else v            # no base resist: the game's 0%
    return (row.get('panel_values') or {}).get(stat)


def tile(row: dict, stat: str, cols: dict[str, dict], name: str, rel: str) -> str:
    """One stat: "17.3 Bullet Damage", at half opacity at its neutral value, framed when it grows with Spirit Power;
    a stat a Hero Stats column holds carries that column's history (the tile it replaces did)."""
    from pipeline.hero_panels import COLUMN
    from .hero_page import _hist_attrs
    v = value_of(row, stat)
    if v is None:
        return ''
    cls, attrs = ['gp-tile'], ''
    if v == 0:
        cls.append('zero')
    col = cols.get(COLUMN.get(stat, ''))
    if col:
        hcls, attrs = _hist_attrs(row, col, name)
        cls += [c for c in hcls.split() if c != 'spirit']
    if (row.get('scaling') or {}).get(stat):
        cls.append('spirit')
    return (f'<div class="{" ".join(cls)}"{attrs}><span class="v">{_num(v, stat)}{_unit(stat)}</span>'
            f'<span class="l">{esc(stat_label(stat))}</span>{_scale_badge(row, stat, rel)}</div>')


def _grid(row: dict, stats: list[str], cols: dict, name: str, rel: str, extra: str = '') -> str:
    tiles = ''.join(tile(row, s, cols, name, rel) for s in stats)
    return f'<div class="gp-grid{extra}">{tiles}</div>' if tiles else ''


def _attrs(row: dict) -> str:
    names = _labels().get('attrs') or {}
    chips = [f'<span class="gp-attr">{esc(names.get(a) or a.rsplit("_", 1)[-1])}</span>'
             for a in (row.get('gun') or {}).get('attrs') or []]
    return f'<div class="gp-attrs">{"".join(chips)}</div>' if chips else ''


def _falloff(row: dict, cols: dict, name: str) -> str:
    from .hero_page import _hist_attrs
    vals = row.get('values') or {}
    parts = []
    for k in ('falloff_start', 'falloff_end'):
        v, c = vals.get(k), cols.get(k)
        if v is None or not c:
            return ''
        hcls, attrs = _hist_attrs(row, c, name)
        # whole metres, like the game's "18m → 47m" (Viscous' 19.99 is its "20m")
        parts.append(f'<b class="{hcls}"{attrs}>{_num(v, "EWeaponDPS")}<span class="u">m</span></b>')
    return (f'<div class="gp-fall"><span class="gp-fall-l">{esc(text("CitadelHeroStats_Weapon_Falloff"))}</span>'
            f'<span class="gp-fall-v">{parts[0]}<span class="gp-arrow">→</span>{parts[1]}</span></div>')


def _dps(row: dict, cols: dict, name: str) -> str:
    from .hero_page import _hist_attrs
    v, c = (row.get('values') or {}).get('dps'), cols.get('dps')
    if v is None or not c:
        return ''
    hcls, attrs = _hist_attrs(row, c, name)
    return (f'<div class="gp-dps {hcls}"{attrs}><b>{_num(v, "EWeaponDPS")}</b>'
            f'<span>{esc(stat_label("EWeaponDPS"))}</span></div>')


def weapon_panel(row: dict, cols: dict, name: str, rel: str, gun_name: str, links: str, alt: str) -> str:
    p = (row.get('panels') or {}).get('weapon') or {}
    # no gun picture (owner 2026-10-22: "not needed for anyone"): the name and tags on the left, DPS over the falloff
    # range on the right, one row high (the picture's empty space is gone)
    head = (f'<div class="gp-head"><div class="gp-id"><div class="gp-t">{esc(text("CitadelHeroStats_Weapon"))}</div>'
            f'{gun_name}{links}{_attrs(row)}</div>'
            f'<div class="gp-side">{_dps(row, cols, name)}{_falloff(row, cols, name)}</div></div>')
    return (f'<section class="gpanel w" id="weapon">{head}'
            f'<div class="gp-body">{_grid(row, p.get("stats") or [], cols, name, rel)}'
            f'{alt}</div>'
            f'{_grid(row, p.get("other") or [], cols, name, rel, " other")}</section>')


def vitality_panel(row: dict, cols: dict, name: str, rel: str) -> str:
    p = (row.get('panels') or {}).get('vitality') or {}
    return (f'<section class="gpanel v"><div class="gp-body"><div class="gp-t">{esc(text("CitadelHeroStats_Vitality"))}'
            f'</div>{_grid(row, p.get("stats") or [], cols, name, rel)}</div>'
            f'{_grid(row, p.get("other") or [], cols, name, rel, " other")}</section>')


def impact_rows(row: dict, cards: list[dict], rel: str) -> list[str]:
    """Spirit Power Impact (CitadelModifiedAbilities): what Spirit Power raises — the gun's stats that scale with it,
    then every ability property that does (Warden: Bullets per sec, Fire Rate, Damage 60, Barrier 125, Damage 110,
    DPS 70), with its icon and today's value."""
    from pipeline.hero_panels import LOC
    from .hero_page import prop_src
    out = []
    for stat in row.get('scaling') or {}:
        v = value_of(row, stat)
        if v is None:
            continue
        src = icon(f'StatDesc:{LOC.get(stat, stat[1:])}', rel)
        out.append((src, stat_label(stat), f'{_num(v, stat)}{_unit(stat)}'))
    for c in sorted(cards, key=lambda c: c.get('slot') or ''):
        if not str(c.get('slot') or '').startswith('Signature_'):
            continue
        for p in (c.get('header') or []) + (c.get('important') or []) + (c.get('basic') or []):
            if p.get('scale') and not p.get('scale_by'):
                out.append((prop_src(p.get('css'), rel), p['label'], esc(p['value'])))
    rows = []
    for src, label, val in out:
        pic = f'<img src="{esc(src)}" alt="" loading="lazy">' if src else '<span></span>'
        rows.append(f'<div class="gp-imp">{pic}<span class="l">{esc(label)}</span><span class="v">{val}</span></div>')
    return rows


def spirit_panel(row: dict, cols: dict, name: str, rel: str, cards: list[dict]) -> str:
    p = (row.get('panels') or {}).get('spirit') or {}
    imp = impact_rows(row, cards, rel)
    sp = (f'<div class="gp-spirit"><div class="gp-sp-l"><div class="gp-t">{esc(text("CitadelHeroStats_SpiritPower_Impact"))}'
          f'</div><div class="gp-sp-n"><b>0</b> {esc(text("StatDesc_TechPower"))}</div>'
          f'<p>{esc(text("CitadelHeroStats_SpiritPower_Desc"))}</p></div>'
          f'<div class="gp-imps">{"".join(imp)}</div></div>') if imp else ''
    return (f'<section class="gpanel s"><div class="gp-body"><div class="gp-t">{esc(text("CitadelHeroStats_Spirit"))}'
            f'</div>{_grid(row, p.get("stats") or [], cols, name, rel)}</div>'
            f'{sp}</section>')


# Boon Rewards: each gain's icon (icons/shop/boon_*.svg, ability_property_icons.css) — a game-washed one is a CSS mask
# in its wash colour (.gb-ic.<name>), the others keep their own colours
BOON_ICON = {'bullet_dmg_lvl': 'bullet', 'melee_lvl': 'melee', 'spirit_lvl': 'spirit', 'hp_lvl': 'health',
             'bullet_resist_lvl': 'bullet_resist', 'spirit_resist_lvl': 'spirit_resist', 'range_lvl': 'range'}
WASHED = {'melee', 'health', 'unlock', 'ap'}


def _boon_icon(name: str, rel: str) -> str:
    if name in WASHED:
        return f'<span class="gb-ic {name}"></span>'
    return f'<img class="gb-ic" src="{rel}icons/shop/boon_{name}.svg" alt="" loading="lazy">'


def _ap_line() -> str:
    """"Ability Unlock or AP" with its two names bold, as the game's .boldText spans set them."""
    parts = text('Citadel_Player_Level_AP_Rewards').split(' or ')
    return ' or '.join(f'<b>{esc(p)}</b>' for p in parts)


def boon_card(row: dict, cols: dict, name: str, rel: str) -> str:
    """Boon Rewards (citadel_ui_player_level_bonus_display.xml #RewardsContainer, the tooltip of the game's boon bar):
    what a threshold grants, then what one boon adds to this hero (m_mapStandardLevelUpUpgrades, the gains that are
    not 0) and the boon its stat rewards stop at — the game's text says a fixed "35"; here it is that build's boon
    count, with its history (Haze 11 in 2024-08, 35 today)."""
    from pipeline.hero_panels import BOON_ROWS
    from .hero_page import _hist_attrs
    from .tables_pages import _fmt
    vals = row.get('values') or {}
    gains = []
    for _, label_key, key in BOON_ROWS:
        v, c = vals.get(key), cols.get(key)
        if not v or not c:
            continue
        hcls, attrs = _hist_attrs(row, c, name)
        unit = 'm' if key == 'range_lvl' else '%' if key.endswith('resist_lvl') else ''
        # one decimal at most for the small gains, like the game's "+1.6 Base Melee Damage" for 1.58
        digits = 2 if abs(v) < 1 else 1
        gains.append(f'<div class="gb-gain {hcls}"{attrs}><div class="gb-gv">{_boon_icon(BOON_ICON[key], rel)}'
                     f'<b>+{_fmt(v, digits)}{esc(unit)}</b></div><span>{esc(text(label_key))}</span></div>')
    n = vals.get('boons')
    hcls, attrs = _hist_attrs(row, BOONS_COL, name)
    most = (re.sub(r'\d+\s*$', f'<b class="{hcls}"{attrs}>{n}</b>', esc(text('Citadel_Player_Level_StatMax')))
            if n else '')
    sub = esc(text('Citadel_Player_Level_RewardsSubhead')).replace('{s:hero_name}', esc(name))
    return (f'<section class="gboons"><div class="gb-top"><div class="gb-t">{esc(text("Citadel_Player_Level_RewardsTitle"))}'
            f'</div><div class="gb-sub">{sub}</div><div class="gb-ap"><div class="gb-icons">{_boon_icon("unlock", rel)}'
            f'<span class="gb-or">or</span>{_boon_icon("ap", rel)}</div><div><div class="gb-name">{_ap_line()}</div>'
            f'<div class="gb-note">{esc(text("Citadel_Player_Level_AP_Rewards_UnlockNote"))}</div></div></div></div>'
            f'<div class="gb-stats"><div class="gb-t2">{esc(text("Citadel_Player_Level_StatIncreases"))}</div>'
            f'<div class="gb-max">{most}</div><div class="gb-gains">{"".join(gains)}</div></div></section>')


_FIELD = re.compile(r'^m_(?:fl|i|n|b|f|e|v|un)?(?=[A-Z])')
_CAMEL = re.compile(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])')


def adv_label(key: str) -> str:
    """'h.EMoveAcceleration' -> the game's StatDesc name when it has one, else "Move Acceleration";
    'g.m_flShootMoveSpeedPercent' -> "Shoot Move Speed Percent" (a field name read as words, never shown raw)."""
    kind, field = key.split('.', 1)
    if kind == 'h':
        named = (_labels().get('stats') or {}).get(field)
        if named:
            return named
        field = field[1:]
    words = _CAMEL.sub(' ', _FIELD.sub('', field)).replace('_', ' ')
    words = re.sub(r'\bFov\b', 'FOV', words.strip()).replace('NP Cs', 'NPCs')
    return words.replace('In Meters', '').strip()


def adv_columns(heroes: list[dict]) -> list[dict]:
    """The Hero Stats table's columns for the files' numbers no column holds (pipeline/hero_panels.advanced): the
    gun's fields and the hero's starting stats, named as words, distances in metres; stat_heads groups them under
    Details. One that says nothing (one number for every hero, ever: stat_heads.is_constant) is left out."""
    from .stat_heads import DETAILS, is_constant
    keys = sorted({k for h in heroes for k in (h.get('values') or {}) if k[:2] in ('g.', 'h.')})
    out = []
    for key in keys:
        if is_constant(key, heroes):
            continue
        label = adv_label(key)
        metres = re.search(r'(?:Range|Distance|InMeters)$', key)
        out.append({'key': key, 'label': label + (' (m)' if metres else ''), 'short': label,
                    'group': DETAILS, 'pol': 0, 'digits': 3, 'note': 'From the game files: no game panel shows it.'})
    return out


def adv_link(row: dict, rel: str) -> str:
    """"Advanced": every characteristic of every hero is the Hero Stats table (owner 2026-10-22: the panels grew too
    tall with them), so the switch is a link there, its Details open and this hero's row in view (scripts.js
    `stats-link`)."""
    slug = esc(str(row.get('id') or '').removeprefix('hero_'))
    return (f'<div class="gp-bar"><a class="px-btn adv-link" href="{rel}tables/heroes.html#details&amp;hero={slug}">'
            'Advanced</a></div>')


def panels(row: dict, cols: list[dict], name: str, rel: str, cards: list[dict], gun_name: str, links: str,
           alt: str) -> str:
    by_key = {c['key']: c for c in cols}
    return (f'{adv_link(row, rel)}<div class="gpanels">{weapon_panel(row, by_key, name, rel, gun_name, links, alt)}'
            f'{vitality_panel(row, by_key, name, rel)}{spirit_panel(row, by_key, name, rel, cards)}</div>'
            f'{boon_card(row, by_key, name, rel)}')