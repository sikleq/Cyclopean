"""Shared page shell and helpers for every builder."""
from __future__ import annotations

import gzip
import hashlib
import html
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
SITE = ROOT / 'site'
ICONS = ROOT / 'icons'
DIST = ROOT / 'dist'
# the only sources of the site's styles and behaviour: their parts, joined in file-name order (NN-name) into
# dist/styles.css, dist/scripts.js and dist/map.js (the Map section's own script, only on its pages)
SITE_PARTS = {'styles.css': SITE / 'css', 'scripts.js': SITE / 'js', 'map.js': SITE / 'map'}


def site_parts(name: str) -> list[Path]:
    """The part files of 'styles.css' or 'scripts.js', in the order they are joined."""
    return sorted(SITE_PARTS[name].glob('*' + Path(name).suffix))


def site_source(name: str) -> bytes:
    """'styles.css' or 'scripts.js' as one file: its parts joined byte for byte."""
    return b''.join(p.read_bytes() for p in site_parts(name))


def site_text(name: str) -> str:
    """site_source as text, its line ends read the way open() reads a text file (CRLF and CR become LF)."""
    return site_source(name).decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')

# Jersey 20: headings, names, big numbers (unambiguous pixel digits); IBM Plex Sans: body text, labels, chips and table numbers
# (owner 2026-10-22: no small pixel font); Jacquard 24: the wordmark. Our own files (site/fonts, 01-tokens-type.css), asked for
# before the stylesheet is read
FONT_FILES = ('plex', 'jersey20', 'jacquard24')


def fonts_url(families: tuple[str, ...]) -> str:
    """ONE Google Fonts stylesheet for a page's own extra families (the shop's stand-ins)."""
    return 'https://fonts.googleapis.com/css2?' + '&'.join(f'family={f}' for f in families) + '&display=swap'

# the site is about what changed on each hero, item and unit (owner, 2026-10-03: "closer to Sloppy"):
# three sections; patches, builds, the calendar and Notes vs files are still built but live off the bar
NAV = (
    ('heroes', 'Heroes', 'heroes/index.html'),
    ('items', 'Items', 'items/index.html'),
    ('units', 'Units', 'units/index.html'),
    # everything that is not one hero, item or unit: the Soul Urn, crates, souls, respawn (coverage audit 2026-10-05)
    ('game', 'Game', 'game/index.html'),
    # the map from above and its objects, read from our map project's sites (owner 2026-12-29, builders/map_pages.py)
    ('map', 'Map', 'map/index.html'),
)
# a temporary tab after the sections (owner 2026-12-20: Valve developers' forum posts, builders/dev_posts_page.py),
# shown while its data file is there; to remove it, see that module's docstring
TEMP_NAV = (('valve', 'Valve replies', 'forum/valve.html', 'dev_posts.json'),)


def nav_tabs() -> tuple[tuple[str, str, str], ...]:
    return NAV + tuple((k, label, href) for k, label, href, data in TEMP_NAV if (DATA / data).exists())


# each section: its index, its stats table, its change matrix (Sloppy's Materials / Dynamics)
SECTION_TABS = {
    'heroes': (('index', 'Heroes', 'heroes/index.html'), ('stats', 'Hero Stats', 'tables/heroes.html'),
               ('changes', 'Hero changes', 'heroes/changes.html')),
    'items': (('index', 'Shop', 'items/index.html'), ('stats', 'Item Stats', 'tables/items.html'),
              ('changes', 'Item changes', 'items/changes.html')),
    'units': (('index', 'Units', 'units/index.html'), ('stats', 'Unit Stats', 'tables/units.html'),
              ('changes', 'Unit changes', 'units/changes.html')),
    'game': (('index', 'Game', 'game/index.html'), ('stats', 'Game rules', 'game/rules.html'),
             ('changes', 'Game changes', 'game/changes.html')),
    'map': (('index', 'Map', 'map/index.html'), ('stats', 'Map stats', 'map/stats.html')),
}


def section_tabs(section: str, active: str, rel: str = '../', here: str = '') -> str:
    """`here`: the page on screen when it is none of the section's own (a hero), named after the index."""
    links = [f'<a class="sec-tab{" on" if k == active else ""}" href="{rel}{href}">{esc(lbl)}</a>'
             for k, lbl, href in SECTION_TABS[section]]
    if here:
        links.insert(1, f'<span class="sec-tab on" aria-current="page">{esc(here)}</span>')
    return f'<div class="sec-tabs">{"".join(links)}</div>'

# The status marks' pixel shapes (16x16 paths). A page draws them as CSS masks — `.mark.<status>` in
# styles.css carries the shape (`--mk`), tests/test_perf.py keeps it in sync with these — so a mark is an
# empty span: inline SVGs were 150 KB of Nano's page (650 copies of 12 shapes, perf track 2026-10-05).
MARK_ART = {
    'eye': 'M5 2h6v1h-6zM3 3h10v1h-10zM2 4h4v1h-4zM10 4h4v1h-4zM1 5h3v1h-3zM6 5h4v1h-4zM12 5h3v1h-3z'
           'M0 6h3v1h-3zM5 6h2v1h-2zM9 6h2v1h-2zM13 6h3v1h-3zM0 7h2v1h-2zM5 7h1v1h-1zM8 7h3v1h-3z'
           'M14 7h2v1h-2zM0 8h2v1h-2zM5 8h6v1h-6zM14 8h2v1h-2zM0 9h3v1h-3zM5 9h6v1h-6zM13 9h3v1h-3z'
           'M1 10h3v1h-3zM6 10h4v1h-4zM12 10h3v1h-3zM2 11h4v1h-4zM10 11h4v1h-4zM3 12h10v1h-10zM5 13h6v1h-6z',
    'check': 'M13 3h2v2h-2zM11 5h2v2h-2zM9 7h2v2H9zM7 9h2v2H7zM3 7h2v2H3zM5 9h2v2H5z',
    'bang': 'M7 2h2v8H7zM7 12h2v2H7z',
    'tilde': 'M2 8h2v2H2zM4 6h3v2H4zM7 8h2v2H7zM9 8h3v2H9zM12 6h2v2h-2z',
    'wrench': 'M10 2h3v1h-3zM9 3h2v3H9zM13 3h1v3h-1zM11 6h2v1h-2zM8 6h2v2H8zM6 8h2v2H6zM4 10h2v2H4zM2 12h2v2H2z',
    'flask': 'M5 2h6v1H5zM6 3h1v4H6zM9 3h1v4H9zM5 7h1v1H5zM10 7h1v1h-1zM4 8h1v2H4zM11 8h1v2h-1zM3 10h1v3H3z'
             'M12 10h1v3h-1zM3 13h10v1H3zM4 11h8v2H4z',
    'na': 'M6 2h4v1H6zM4 3h2v1H4zM10 3h2v1h-2zM3 4h1v2H3zM12 4h1v2h-1zM2 6h1v4H2zM13 6h1v4h-1zM3 10h1v2H3z'
          'M12 10h1v2h-1zM4 12h2v1H4zM10 12h2v1h-2zM6 13h4v1H6zM10 5h1v1h-1zM9 6h1v1H9zM8 7h1v1H8zM7 8h1v1H7z'
          'M6 9h1v1H6zM5 10h1v1H5z',
    # "?": a patch-note line no change of the files was found for
    'question': 'M5 2h6v2H5zM4 3h1v2H4zM10 4h2v2h-2zM8 6h3v2H8zM7 8h2v2H7zM7 12h2v2H7z',
    # "</>": the change lives in the game's code, not in the data files compared here
    'code': 'M4 4h2v1H4zM3 5h2v1H3zM2 6h2v1H2zM1 7h2v2H1zM2 9h2v1H2zM3 10h2v1H3zM4 11h2v1H4z'
            'M10 4h2v1h-2zM11 5h2v1h-2zM12 6h2v1h-2zM13 7h2v2h-2zM12 9h2v1h-2zM11 10h2v1h-2zM10 11h2v1h-2z'
            'M9 2h1v3H9zM8 5h1v3H8zM7 8h1v3H7zM6 11h1v3H6z',
}

# the site's one term for what the patch notes left out (owner 2026-12-23; "not in patch notes" before): the filter's name,
# one row's, a count. An update without any notes keeps its own words, "no patch notes"
HIDDEN_WORDS = 'Hidden changes'
HIDDEN_ONE = 'Hidden change'


def hidden_count(n: int) -> str:
    """'1 hidden change', '12 hidden changes'."""
    return f'{n} hidden change{"" if n == 1 else "s"}'


# status -> (its shape in MARK_ART, the tooltip)
STATUS_MARK = {
    'code': ('code', "No game file of this changed in the update: the change is in the game's code, "
                     'which is not compared here'),
    'untracked': ('na', 'Sound, effects, interface or map: not part of the game data compared here'),
    'nodata': ('na', 'No game files survive for this date — nothing to compare with'),
    'repeated': ('tilde', 'The post was edited later: this line belongs to a later update'),
    'fix': ('wrench', 'Bug fix in the patch notes'),
    'hidden': ('eye', f'{HIDDEN_ONE} — found only in the game files'),
    'unreleased': ('flask', 'Hero still in development at this build — hidden change'),
    # ONE icon for a hidden change (render.NOT_IN_NOTES): an update without notes has the eye too — its rows wore
    # a document glyph next to the eyes of every other update (review 2026-10-17); the words say which it is
    'unannounced': ('eye', 'No patch notes for this update — found only in the game files'),
    'documented': ('check', 'Patch notes list these exact numbers'),
    'rounded': ('check', 'Patch notes list rounded numbers; exact values from the files are shown'),
    'described': ('tilde', 'Covered by a patch-note line without exact numbers'),
    'mismatch': ('bang', 'Patch notes give different numbers than the game files'),
    # a line the matcher linked to nothing: it said nothing at all (review 2026-10-05: "Tough Crates", "Buff
    # Containers", The Broker ×3 sat as plain lines while their changes carried the eye)
    'unmatched': ('question', "No change found in the game files for this line: it may live in the game's code, "
                              'or the comparison missed it'),
}
# the eye without a tooltip (a hover card or a label already says it)
EYE_MARK = '<span class="mark hidden"></span>'


def plural(n: int, word: str, many: str | None = None) -> str:
    """'1 build', '3 builds' — never '1 builds' (audit 2026-10-01: thousands of tooltips)."""
    return f'{n} {word if n == 1 else many or word + "s"}'


def esc(s) -> str:
    return html.escape('' if s is None else str(s), quote=True)


_LONG_ID = re.compile(r'[A-Za-z0-9]+(?:_[A-Za-z0-9]+)+')
WBR_MIN = 14              # an underscored name this long may break after its underscores


def wbr_ids(text_html: str) -> str:
    """Escaped text with a break chance (<wbr>) after each "_" of a long underscored name: a console variable on a
    phone broke mid-word, "citadel_movement_ter|locker_new" (overflow-wrap: anywhere; visual pass 2026-10-17)."""
    return _LONG_ID.sub(lambda m: m.group().replace('_', '_<wbr>') if len(m.group()) >= WBR_MIN else m.group(), text_html)


def json_attr(name: str, value) -> str:
    """ name='[…]': JSON in a single-quoted attribute, its double quotes left as they are (a value's
    history in a cell — Hero Stats carried ~60 KB of &quot;, 2026-10-03). Only & < > ' are escaped."""
    import json
    raw = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return f" {name}='{html.escape(raw, quote=False).replace(chr(39), '&#x27;')}'"


def mark(status: str, tip: str | None = None, href: str | None = None) -> str:
    """A status mark: the class draws its shape (styles.css `.mark.<status>`), the tooltip says it (`tip`: a
    row's own words — the build it came in, whether that was after the patch). `href`: the mark is a link
    to its proof (the eye opens the build page: evidence.row_evidence), in the tab order (review 2026-10-17: a row's
    eye was `tabindex="-1"`, the keyboard could not reach a row's proof); its words are written once, as its
    `aria-label` (the tooltip reads them there: an empty `data-tooltip`)."""
    if status not in STATUS_MARK:
        return '<span class="mark"></span>'       # e.g. a build page's change no patch covers: nothing to compare with
    words = esc(tip or STATUS_MARK[status][1])
    if href:
        return f'<a class="mark {status}" href="{esc(href)}" data-tooltip aria-label="{words}"></a>'
    return f'<span class="mark {status}" data-tooltip="{words}"></span>'


@lru_cache(maxsize=1)
def icon_manifest() -> dict[str, str]:
    p = ICONS / 'manifest.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


def icon(key: str, rel: str) -> str | None:
    """Icon URL for manifest key ('heroes:hero_haze', 'item:upgrade_x', 'ability:x', 'unit:x')."""
    path = icon_manifest().get(key)
    return f'{rel}icons/{path}' if path else None


def hero_icon(hid: str, rel: str) -> str | None:
    # heroes in development often ship only a minimap or card image
    return icon(f'heroes:{hid}', rel) or icon(f'heroes/minimap:{hid}', rel) or icon(f'heroes/card:{hid}', rel)


@lru_cache(maxsize=1)
def names_by_id() -> dict[str, str]:
    """lower-case entity id -> its latest localized name (only entities that have one)."""
    return {e['id'].lower(): e['name'] for e in load_json('entities.json')['entities']
            if e.get('name') and e['name'] != e['id']}


# lower-case only: 'CITADEL_ABILITY_BEHAVIOR_*' flags are not entity ids
# any citadel_ / npc_ id too: a neutral's attack ability 'citadel_neutral_attack_lobfire' sat raw on the
# Gutter Ghoul page (2026-10-03)
_ID_IN_TEXT = re.compile(r'\b(?:citadel_|ability_|upgrade_|hero_|npc_)[a-z0-9_]+\b')
# any other snake_case word is an id only if the catalog knows it: a hero in development names its
# abilities after itself ("Kit: Ultimate slork_ability_invis → fathom_reefdweller_harpoon", 2026-10-02)
_SNAKE_WORD = re.compile(r'\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b')


@lru_cache(maxsize=1)
def _catalog_owners() -> dict[str, str | None]:
    """lower-case id of every ability / hero / unit -> its owner hero (for a readable stand-in).
    Not a template: '_base: invis_base' names an engine class, not a thing a player sees."""
    return {e['id'].lower(): e.get('owner') for e in load_json('entities.json')['entities']
            if e['file'] in ('abilities.vdata', 'heroes.vdata', 'npc_units.vdata') and not e.get('template')}


@lru_cache(maxsize=1)
def _game_entry_names() -> dict[str, str]:
    """lower-case id of a map object, effect or loot table -> the Game section's name (game_systems.name_of): a
    crate's loot read "Pickup spirit_permanent_pickup → small_gold_pickup" on Game › Breakables (79 rows of ids on
    the Game pages, review 2026-10-05)."""
    from .game_systems import _config, name_of
    out: dict[str, str] = {}
    for e in load_json('entities.json')['entities']:
        if e['file'] in ('misc.vdata', 'modifiers.vdata', 'loot_tables.vdata') and not e.get('template'):
            out.setdefault(e['id'].lower(), name_of(f"{e['file']}:{e['id']}", e))
    # an ability the Game section names by hand ("Drop Soul Urn", "Zip Line")
    for key, name in _config().get('names', {}).items():
        file, _, eid = key.partition(':')
        if file == 'abilities.vdata':
            out.setdefault(eid.lower(), name)
    return out


# the second part of an ability (pipeline.classify._SUB_SUFFIX): its trigger, cancel, teleport or recast
_SUB_PART = re.compile(r'_(cancel_trigger|cancel|trigger|teleport|recast)$')


def sub_part_name(eid: str, names: dict[str, str] | None = None) -> str | None:
    """A nameless part of a named ability reads as that ability's: 'ability_artist_bamboogrove_trigger' is "Abstract
    Landscape · trigger" (the patch page said "Violet · Bamboogrove trigger", review 2026-10-17); None otherwise."""
    m = _SUB_PART.search(eid)
    if not m:
        return None
    parent = (names if names is not None else names_by_id()).get(eid[:m.start()].lower())
    return f'{parent} · {m.group(1).replace("_", " ")}' if parent else None


# ids_to_names memo, tied to the catalogs it read (a test that swaps names_by_id gets a fresh one): every value
# on every page goes through it — 577k calls on ~6k distinct strings a build (python audit 2026-10-04)
_IDS_MEMO: dict = {'src': None, 'out': {}}


def ids_to_names(s: str) -> str:
    """'ability_blood_bomb, ability_blood_shards' -> 'Blood Bomb, Blood Shards' in shown values; a map object's or
    an effect's id as the Game section names it ('spirit_permanent_pickup' -> 'Permanent buff: spirit power',
    'modifier_streetbrawl_trooper_overtime' -> 'Streetbrawl trooper overtime')."""
    names, known, game = names_by_id(), _catalog_owners(), _game_entry_names()
    memo = _IDS_MEMO
    src = memo['src']
    if src is None or src[0] is not names or src[1] is not known or src[2] is not game:
        memo['src'], memo['out'] = (names, known, game), {}     # holds the catalogs: their ids stay theirs
    out = memo['out'].get(s)
    if out is None:
        out = memo['out'][s] = _ids_to_names(s, names, known, game)
    return out


def _ids_to_names(s: str, names: dict[str, str], known: dict[str, str | None], game: dict[str, str]) -> str:
    # an unnamed ability reads as its group header does, its owner's code dropped ("Boho bouncyprojectile" in a value
    # beside the header "Bouncyprojectile"; review 2026-10-05); the Game section's hand name first: the movement
    # ability whose only text is a status message ("Kit: Zip Line Knocked off Zipline → Zip line", review 2026-10-17)
    s = _ID_IN_TEXT.sub(lambda m: game.get(m.group(0).lower()) or names.get(m.group(0).lower())
                        or sub_part_name(m.group(0), names) or pretty_id(m.group(0), known.get(m.group(0).lower())), s)

    def other(m: re.Match) -> str:
        w = m.group(0)
        if w in known:
            return names.get(w) or pretty_id(w, known[w])
        entry = game.get(w)
        if entry:
            return entry
        return pretty_id(w.removeprefix('modifier_')) if w.startswith('modifier_') else w
    return _SNAKE_WORD.sub(other, s)


_ID_PREFIX = re.compile(r'^(citadel_ability_|citadel_weapon_|citadel_|ability_|upgrade_|npc_)')
# how Valve files a gun's parts, never what a player calls it: "shotgun shared base", "… shared weapon info"
_WEAPON_PLUMBING = re.compile(r'_?shared(?:_base|_weapon_info)?$')


def display_name(e: dict) -> str:
    """An entity's localized name, else a readable stand-in — never its id ('hero_airheart' sat in an h1). An item,
    ability or unit's stand-in is in the game's Title Case like its real names ("Charged Bomb", not "Charged bomb";
    review 2026-10-05); the Game section's names are written by hand and keep theirs (game_systems.name_of)."""
    name = e.get('name')
    if name and name != e['id']:
        return name
    part = sub_part_name(e['id']) if e.get('file') == 'abilities.vdata' else None
    return part or pretty_id(e['id'], e.get('owner'), title=e.get('file') in ('abilities.vdata', 'npc_units.vdata'))


def pretty_id(eid: str, owner: str | None = None, title: bool = False) -> str:
    """A readable stand-in for an entity that has no localized name yet (heroes in
    development): internal ids are never shown. 'citadel_weapon_frank_set' -> 'Weapon',
    'ability_druid_sprout' -> 'Sprout', 'ability_doorman_ult' -> 'Ultimate'. `title`: every word capitalised
    ("Aoe wave" -> "AoE Wave"), as the game writes names."""
    s = _pretty_id(eid, owner)
    if title and s != eid:
        s = ' '.join(w[:1].upper() + w[1:] for w in s.split(' '))
    return re.sub(r'\bAoe\b', 'AoE', s)


def _pretty_id(eid: str, owner: str | None = None) -> str:
    if eid.startswith('citadel_weapon_'):
        if eid.endswith(('_alt', '_set2', '_set_2')):
            return 'Alt weapon'
        # a hero's other guns say what tells them apart: Holliday had five "Weapon" groups (hand cannon,
        # shotgun, shotgun backwards…; audit 2026-10-04). Only after the owner's own code: Atlas' gun is
        # citadel_weapon_bull_set, Krill's citadel_weapon_digger_set — "Weapon (bull set)" put the code
        # word on the hero matrix 58 times (review 2026-10-04)
        rest = eid.removeprefix('citadel_weapon_')
        code = (owner or '').removeprefix('hero_')
        if not code or not rest.startswith(code + '_'):
            return 'Weapon'
        rest = re.sub(r'^set(?:_|$)', '', rest[len(code) + 1:])
        rest = _WEAPON_PLUMBING.sub('', rest).replace('_', ' ').strip()
        return f'Weapon ({rest})' if rest else 'Weapon'
    if eid.startswith('m_'):                 # a game-rules block: 'm_RejuvParams' -> 'Rejuv Params'
        from pipeline.semantics import humanize
        return humanize(eid)
    if eid.startswith('hero_'):              # a hero with no name yet: 'hero_airheart' -> 'Airheart'
        return eid[5:].replace('_', ' ').title()
    s = _ID_PREFIX.sub('', eid)
    code = (owner or '').removeprefix('hero_')
    if code and s.startswith(code + '_'):
        s = _ID_PREFIX.sub('', s[len(code) + 1:])         # 'slork_ability_invis' -> 'invis'
    s = re.sub(r'^tier\dboss_', '', s)                    # a boss's own: 'tier2boss_aoe_wave' -> 'Aoe wave'
    s = re.sub(r'^ult(imate)?$', 'ultimate', s)
    s = re.sub(r'ability0?(\d)', r'ability \1', s).replace('_', ' ').strip()
    if s.isdigit():
        s = f'ability {s}'                                # 'thumper_ability_1' read as a group named "1"
    return s[:1].upper() + s[1:] if s else eid


def _ability_icon_key(eid: str) -> str | None:
    man = icon_manifest()
    return next((k for k in (f'item:{eid}', f'ability:{eid}') if k in man), None)


@lru_cache(maxsize=1)
def _icon_by_name() -> dict[tuple, str]:
    """(owner, lower-case name) -> manifest key of an ability that has art. Valve
    re-creates abilities under new ids (the same 'Seismic Impact' under two ids across
    patches); the id without art borrows its namesake's, never across owners."""
    out: dict[tuple, str] = {}
    for e in load_json('entities.json')['entities']:
        if e['file'] != 'abilities.vdata' or not e.get('name') or e['name'] == e['id']:
            continue
        key = _ability_icon_key(e['id'])
        if key:
            out.setdefault((e.get('owner'), e['name'].lower()), key)
    return out


def entity_icon(file: str, eid: str, kind: str, rel: str, name: str | None = None,
                owner: str | None = None) -> str | None:
    if file == 'heroes.vdata':
        return hero_icon(eid, rel)
    if file == 'abilities.vdata':
        key = _ability_icon_key(eid)
        if not key and name and name != eid:
            key = _icon_by_name().get((owner, name.lower()))
        return icon(key, rel) if key else None
    if file == 'npc_units.vdata':
        return icon(f'unit:{eid}', rel)
    if file == 'misc.vdata':
        return icon(f'misc:{eid}', rel)
    if file == 'modifiers.vdata':          # an effect the Game pages list: its art by data/overrides/game_icons.json
        return icon(f'modifier:{eid}', rel)
    return None


# Category glyphs (site UI, not game art) for rows that stand for a group or a rule,
# never for one entity: "All heroes (24)", game rules, map objects without art. Drawn as CSS masks
# (`.glyph.g-<name>` in styles.css, even-odd fill; tests/test_perf.py keeps them in sync); an unknown
# name draws 'rules' (the `.glyph` default).
GLYPHS = {
    'heroes': 'M6 2h4v4H6zM2 4h3v3H2zM11 4h3v3h-3zM5 7h6v7H5zM1 8h3v5H1zM12 8h3v5h-3z',
    'hero': 'M5 2h6v5H5zM3 8h10v6H3z',
    'abilities': 'M7 1h2v4H7zM7 11h2v4H7zM1 7h4v2H1zM11 7h4v2h-4zM6 6h4v4H6zM3 3h2v2H3zM11 3h2v2h-2zM3 11h2v2H3zM11 11h2v2h-2z',
    'units': 'M6 1h4v4H6zM4 6h8v5H4zM4 11h3v4H4zM9 11h3v4H9zM13 2h1v10h-1z',
    'map': 'M2 3h12v11H2zM3 4h10v9H3zM4 5h2v2H4zM6 7h2v2H6zM8 9h2v2H8zM10 11h2v1h-2z',
    'modifier': 'M7 1h2v1H7zM6 2h4v1H6zM5 3h6v1H5zM4 4h8v1H4zM3 5h10v1H3zM6 6h4v9H6z',
    # even-odd fill: shapes must not overlap, an inner rect punches a hole (gear axle, chest lock)
    'rules': 'M7 1h2v2H7zM7 13h2v2H7zM1 7h2v2H1zM13 7h2v2h-2zM3 3h2v2H3zM11 3h2v2h-2zM3 11h2v2H3zM11 11h2v2h-2z'
             'M5 4h6v1H5zM4 5h8v6H4zM5 11h6v1H5zM7 7h2v2H7z',
    'loot': 'M3 3h10v3H3zM2 6h12v8H2zM7 8h2v3H7z',
    # one unit or item the game has no art for (owner 2026-10-21, questions 11-12): a question mark, not its category
    'unknown': 'M5 2h6v2H5zM3 4h2v2H3zM11 4h2v3h-2zM9 7h2v2H9zM7 9h2v2H7zM7 12h2v2H7z',
}
_SHARED_GLYPH = {'heroes.vdata': 'heroes', 'abilities.vdata': 'abilities', 'npc_units.vdata': 'units',
                 'misc.vdata': 'map', 'modifiers.vdata': 'modifier'}


def glyph_for(file: str, eid: str, kind: str = '') -> str:
    if eid == '@shared':
        return _SHARED_GLYPH.get(file, 'rules')
    if file in ('npc_units.vdata', 'abilities.vdata'):
        return 'unknown'               # one unit, item or ability without game art: "?" (owner 2026-10-21)
    return {'heroes.vdata': 'hero', 'abilities.vdata': 'abilities', 'npc_units.vdata': 'units',
            'misc.vdata': 'map', 'modifiers.vdata': 'modifier', 'loot_tables.vdata': 'loot'}.get(file, 'rules')


def visual(src: str | None, glyph: str, cls: str = 'px') -> str:
    """The game's icon if there is one, else the category glyph in the same box."""
    if src:
        return f'<img class="{esc(cls)}" src="{esc(src)}" alt="" loading="lazy">'
    return f'<span class="{esc(cls)} glyph g-{esc(glyph)}"></span>'


def img(src: str | None, alt: str = '', cls: str = '', glyph: str | None = None) -> str:
    if not src:
        if glyph:
            return visual(None, glyph, cls or 'px')
        return f'<span class="{esc(cls)} noimg"></span>' if cls else ''
    c = f' class="{esc(cls)}"' if cls else ''
    return f'<img{c} src="{esc(src)}" alt="{esc(alt)}" loading="lazy">'


def hero_addresses(heroes: list[dict]) -> dict[str, str]:
    """{hero id: its page's name}: a hero a player can pick by the name in the game ("apollo", owner 2026-12-24), any other by
    the files' name ("fencer"), which stays as a pointer for the first kind (entities_pages.old_addresses)."""
    out: dict[str, str] = {}
    live = ('EHeroDevState_Release', 'EHeroDevState_PreRelease')
    for h in heroes:
        if h.get('alive') and h.get('state') in live:
            name = re.sub('[^a-z0-9]+', '-', display_name(h).lower()).strip('-')
            if not name or name in out.values():
                raise ValueError(f'no address of its own for {h["id"]}: {name!r}')
            out[h['id']] = name
    for h in heroes:
        if h['id'] not in out:
            code = h['id'].removeprefix('hero_')
            out[h['id']] = f'{code}-files' if code in out.values() else code      # the picked hero's name wins the address
    return out


@lru_cache(maxsize=1)
def _hero_addresses() -> dict[str, str]:
    return hero_addresses([e for e in load_json('entities.json')['entities'] if e['file'] == 'heroes.vdata'])


def slug(file: str, eid: str) -> str:
    if file == 'heroes.vdata':
        return 'heroes/' + (_hero_addresses().get(eid) or eid.removeprefix('hero_')) + '.html'
    if file == 'abilities.vdata' and eid.startswith('upgrade_'):
        return 'items/' + eid.removeprefix('upgrade_') + '.html'
    if file == 'npc_units.vdata':
        return 'units/' + eid + '.html'
    return ''


@lru_cache(maxsize=1)
def asset_version() -> str:
    h = hashlib.sha1()
    for name in SITE_PARTS:
        h.update(site_source(name))
    return h.hexdigest()[:10]


@lru_cache(maxsize=1)
def latest_build() -> dict | None:
    """The newest game build in the data (data/builds/index.json, the last one with a number): the build every page's
    site bar names."""
    rows = [r for r in load_json('builds/index.json') if r.get('build') is not None]
    return rows[-1] if rows else None


def build_badge(rel: str) -> str:
    """The site bar's build: ONE number from one source on every page, saying what it is and opening its build page —
    only the home page and the three stats tables showed one, and they differed (6793 against 6790: a table passed the
    build its data last changed in; review 2026-10-17)."""
    b = latest_build()
    if not b:
        return ''
    return f'<a class="nav-build" href="{esc(build_href(b["file"], rel))}">game build {b["build"]}</a>'


def page(title: str, body: str, rel: str = '', active: str = '', build: int | None = None,
         description: str = '', wide: bool = False, fonts: tuple[str, ...] = (), cls: str = '',
         scripts: tuple[str, ...] = (), body_cls: str = '') -> str:
    """`build`: no longer shown — every page's bar names the newest build in the data (`build_badge`); the stats tables
    still pass the build their data last changed in.
    `fonts`: more Google Fonts families for this page only (the shop's stand-ins), in the same request.
    `cls`: one more class on <main> — 'entity' gives a hero / item / unit page its one centred column (owner
    2026-10-04: the history sat pinned left under a full-width head).

    `scripts`: more of our scripts for this page, after scripts.js (map.js); `body_cls`: a class on <body>.

    The site's fonts are its own files, preloaded, so a reload never shows another font first. `fonts`: families only this
    page has; their stylesheet does not block the first paint: media="print" until scripts.js switches it on (`fonts`),
    <noscript> keeps it for pages without scripts."""
    main_cls = 'page' + (' wide' if wide else '') + (f' {cls}' if cls else '')
    tabs = ''.join(
        f'<a class="nav-tab{" active" if key == active else ""}" href="{rel}{href}">{label}</a>'
        for key, label, href in nav_tabs())
    ver = asset_version()
    more_js = ''.join(f'{chr(10)}<script src="{rel}{s}?v={ver}"></script>' for s in scripts)
    body_at = f' class="{body_cls}"' if body_cls else ''
    build_s = build_badge(rel)
    desc = f'<meta name="description" content="{esc(description)}">' if description else ''
    preload = '\n'.join(f'<link rel="preload" href="{rel}fonts/{f}.woff2" as="font" type="font/woff2" crossorigin>' for f in FONT_FILES)
    font_css = esc(fonts_url(fonts)) if fonts else ''
    extra = (f'''<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{font_css}" media="print" data-fonts>
<noscript><link rel="stylesheet" href="{font_css}"></noscript>
''' if fonts else '')
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Cyclopean</title>
{desc}
<link rel="icon" type="image/svg+xml" href="{rel}favicon.svg">
{preload}
{extra}<link rel="stylesheet" href="{rel}styles.css?v={ver}">
</head>
<body{body_at}>
<nav class="top-nav"><div class="nav-inner">
<a class="nav-brand" href="{rel}index.html"><img class="logo" src="{rel}logo.svg" width="40" height="32" alt=""><span class="nav-brand-text">Cyclopean</span></a>
<div class="nav-tabs">{tabs}</div>
{build_s}
</div></nav>
<main class="{main_cls}">
{body}
</main>
<script src="{rel}scripts.js?v={ver}"></script>{more_js}
</body>
</html>
'''


def write(rel_path: str, content: str) -> None:
    out = DIST / rel_path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding='utf-8')


def load_json(rel: str):
    p = DATA / rel
    if p.name.endswith('.gz'):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            rec = json.load(f)
        # a patch or build record's change labels as the pipeline writes them today (data/ is regenerated by the
        # pipeline only; the record is fresh here, before any cache shares it)
        return readable_labels(rec) if rel.startswith(('patches/', 'builds/')) else rec
    return json.loads(p.read_text(encoding='utf-8'))


def readable_labels(rec):
    """A patch / build record with its older labels rewritten (pipeline.semantics.readable_label: the Walker's
    "Weak point (joint_rear_left): health" is "Rear left leg weak point › Max Health"), in place — `load_json` calls it
    on a record nothing else holds yet."""
    from pipeline.semantics import readable_label
    for e in (rec.get('entities') or ()) if isinstance(rec, dict) else ():
        for c in e.get('changes') or ():
            path, lb = c.get('path'), c.get('label')
            if isinstance(path, str) and 'm_vecWeakPoints{' in path and isinstance(lb, str):
                c['label'] = readable_label(lb, path)
    return rec


@lru_cache(maxsize=1)
def cosmetics() -> dict:
    """data/cosmetics.json (pipeline/cosmetics.py): skin-system groundwork by build and by hero."""
    p = DATA / 'cosmetics.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {'events': [], 'heroes': {}}


COSMETIC_KINDS = {'base body': 'Base body (what a skin is put on)', 'cosmetic animation': 'Cosmetic animation',
                  'cosmetic sounds': 'Cosmetic sounds', 'cosmetic code': 'Cosmetic item code'}


@lru_cache(maxsize=1)
@lru_cache(maxsize=None)
def tech_only_files() -> frozenset[str]:
    """Build records with no game data, text, convar or file change: only the binaries' strings or the protocol."""
    return frozenset(r['file'] for r in load_json('builds/index.json')
                     if not (r.get('entities') or r.get('loc') or r.get('convars')
                             or any((r.get('assets') or {}).values())))


def build_pages() -> dict[str, str]:
    """{build record file name: page stem}. Stem = build number, '-2' etc. when a
    build number was committed more than once by the tracker. A commit that changed only the binaries' strings or
    protocol (records since 2026-10-24) is numbered after the ones with game data or files, so no page that existed
    before moved (6785's notes build stayed 6785.html, its strings-only commit is 6785-2)."""
    seen: dict[int, int] = {}
    out = {}
    rows = load_json('builds/index.json')
    tech_only = tech_only_files()
    for r in sorted(rows, key=lambda r: r['file'] in tech_only):     # stable: commit order inside each group
        if r['build'] is None:               # a tracker commit without a build number (texts only)
            out[r['file']] = 'text-' + r['file'].split('_', 1)[1].split('.', 1)[0]
            continue
        n = seen.get(r['build'], 0) + 1
        seen[r['build']] = n
        out[r['file']] = str(r['build']) if n == 1 else f'{r["build"]}-{n}'
    return out


def build_label(build: int | None) -> str:
    """'Build 6728', or 'Text update' for a tracker commit Valve shipped without a build number
    (2025-08-23: 498 texts; its page was 'Build None')."""
    return f'Build {build}' if build is not None else 'Text update'


def build_href(file_name: str, rel: str) -> str:
    return f'{rel}builds/{build_pages().get(file_name, file_name.split("_")[0])}.html'


def fmt_date(iso: str) -> str:
    return (iso or '')[:10]


def first_seen(first) -> str:
    """The page head's "First seen" line: the date only — a build number means nothing to a player
    (advisor, 2026-10-03). `first` is the entity's (build, date) pair."""
    return f'<div class="meta">First seen {esc(fmt_date(first[1]))}</div>' if first else ''


# ---- patch titles: the date once; a named update shows its name -------------------------
_TITLE_DATE = re.compile(r'\b\d{2}-\d{2}-\d{4}\b|\b\d{4}-\d{2}-\d{2}\b')
FOLLOW_UP = ' · follow-up '


def patch_name(title: str) -> str | None:
    """The update's own name without dates: 'City Never Sleeps · 09-29-2026' -> 'City Never Sleeps',
    'Gameplay Update - 03-06-2026' -> 'Gameplay Update'; '09-16-2026 Update' has none (its only
    name was the date, which the site shows anyway). A follow-up carries its parent's name."""
    base = title.split(FOLLOW_UP)[0]
    rest = _TITLE_DATE.sub(' ', base)
    rest = re.sub(r'[\s·\-–—]+', ' ', rest).strip()
    return None if rest.lower() in ('', 'update', 'patch', 'patch notes') else rest


def checks_notes(row: dict) -> bool:
    """The update has a post its rows are checked against: patch notes, or a hero release's announcement (its kit is
    "released with the hero", the rest of the build is hidden: pipeline.match.release_pass). Its rows not in the post
    carry the eye everywhere — the home icons, the patch list's bar, the patch page; only an update with no post at all
    says so once, "no patch notes" (review 2026-10-17, round 4: Violet's release showed Solomon's silent rework with
    no eye and 0% hidden). `row`: a patch index row (data/patches/index.json)."""
    return bool(row.get('has_notes', True) or row.get('release'))


def patch_parts(row: dict) -> tuple[str | None, str, bool]:
    """(name or None, ISO date, is a follow-up) for a patch index row."""
    return patch_name(row['title']), fmt_date(row['date']), FOLLOW_UP in row['title']


def patch_title_text(row: dict) -> str:
    """Plain text for tooltips and <title>: 'City Never Sleeps · 2026-09-29', '2026-09-16 update'."""
    name, date, follow = patch_parts(row)
    out = f'{name} · {date}' if name else f'{date} update'
    return out + (', follow-up' if follow else '')


def patch_title_html(row: dict) -> str:
    """A named update: its name highlighted, then the date; otherwise the date alone."""
    name, date, follow = patch_parts(row)
    fu = '<span class="pfu">follow-up</span>' if follow else ''
    if name:
        return f'<span class="pname">{esc(name)}</span><span class="pdate">{esc(date)}</span>{fu}'
    return f'<span class="pdate solo">{esc(date)}</span><span class="pkind">update</span>{fu}'


_UPDATE_WORD = re.compile(r'\s+update$', re.I)


def band_title_html(row: dict, before_release: bool = False) -> str:
    """An entity history band's title: ONE template — the date first, always in the same font and place, then the
    update's name (gold), without the word "Update", which every band is (owner 2026-12-28); `before_release`: work on
    an entity not in the game yet, "2024-08-01 / before release". A named band led with its name in pixel caps and an unnamed one with its date, so
    the dates jumped from band to band (visual pass 2026-10-17, round 2)."""
    name, date, follow = patch_parts(row)
    fu = '<span class="pfu">follow-up</span>' if follow else ''
    # gold is for an update with a name of its own; "Minor Update" is Valve's word for the rest
    plain = ' plain' if name and name.lower() == 'minor update' else ''
    what = f'<span class="pname{plain}">{esc(_UPDATE_WORD.sub("", name))}</span>' if name else ''
    dev = '<span class="pdev">Before release</span>' if before_release else ''
    return f'<span class="pdate">{esc(date)}</span>{what}{fu}{dev}'
