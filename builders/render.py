"""Rendering of change records shared by patch, build and entity pages."""
from __future__ import annotations

import re
from functools import lru_cache

from pipeline import flags as flag_rules
from pipeline.field_labels import game_words
from pipeline.semantics import SHOP_SLOT

from .common import esc, glyph_for, ids_to_names, visual

# THE tag set, the same six on every page and in every filter (owner 2026-12-23, variant A of two: eleven tags mixed
# four questions, and MECH / CHANGED / UP / DOWN all said "it moved, no side"). The order of a list and of a filter.
# The percentage is NOT in the badge: the value cell already shows it.
TAG_ORDER = {'new': 0, 'rework': 1, 'buff': 2, 'nerf': 3, 'del': 4, 'changed': 5}
KIND_LABEL = {
    'hero': 'Hero', 'ability': 'Ability', 'weapon': 'Weapon', 'melee': 'Melee', 'item': 'Item',
    'ability_other': 'Ability', 'trooper': 'Trooper', 'building': 'Building', 'neutral': 'Neutral',
    'unit': 'Unit', 'helper': 'Helper', 'modifier': 'Modifier', 'global': 'Game rules',
}
# availability fields where a truthy value means "switched OFF" ('Disabled', 'In Development');
# for the rest ('Player Selectable', 'Enabled') truthy means ON
_OFF_WHEN_TRUE = re.compile(r'disabled|in development|prerelease|pre-release', re.I)
_TRUE = ('true', '1', 'yes')
_FALSE = ('false', '0', 'no')
_GONE = ('', 'none', '—')


def _switched_on(c: dict) -> bool | None:
    """An availability change: True = open to players now, False = closed, None = neither."""
    new = str(c.get('new_s', c.get('new'))).lower()
    if 'release' in new:              # EHeroDevState_Release / _PreRelease
        return 'pre' not in new
    off_when_true = _OFF_WHEN_TRUE.search(str(c.get('label', '')) + str(c.get('path', '')))
    truthy = True if new in _TRUE else False if new in _FALSE else None
    if truthy is None:                # a field that went away: "Disabled: yes -> (nothing)" is open again
        old = str(c.get('old_s', c.get('old'))).lower()
        if new not in _GONE or old not in _TRUE + _FALSE:
            return None
        truthy = False
    return not truthy if off_when_true else truthy


def _availability_tag(c: dict) -> str:
    """NEW = players got it, DEL = it was taken from them, CHANGED = closed for some heroes only, or a switch on
    something nobody can play yet."""
    where = str(c.get('label', '')) + str(c.get('path', ''))
    if 'DisabledOnHeroes' in where or 'Disabled On Heroes' in where or c.get('status') == 'unreleased':
        return 'changed'
    on = _switched_on(c)
    if on is None:
        return 'changed'
    if not on and re.search(r'prerelease|pre-release', where + str(c.get('new_s', c.get('new'))), re.I):
        return 'new'                  # announced: "coming soon" is the hero's first sight (The Doorman 2025-08-18)
    return 'new' if on else 'del'


def _tag(c: dict) -> str:
    op, d = c.get('op'), c.get('dir')
    if op == 'rework' or c.get('rebuilt'):
        return 'rework'
    if c.get('cat') == 'availability':
        return _availability_tag(c)
    if c.get('flag') and d in ('buff', 'nerf'):
        # a bit set gaining its first bit is not a new field: "Can target: + neutrals" is a BUFF
        return d
    if op == 'add':
        return 'new'
    if op == 'remove':
        return 'del'
    if d in ('buff', 'nerf'):
        return d
    if str(c.get('path') or '').startswith('m_mapBoundAbilities.'):
        return 'rework'               # another ability in the hero's slot
    return 'changed'                  # moved, no side provable (a unit's `dir` still says up / down for its % sign)


def tag_of(c: dict) -> tuple[str, str]:
    """(css class, badge text) for one change dict (from data/patches or build pages): one of TAG_ORDER."""
    t = _tag(c)
    return t, t.upper()


def tag_badge(cls: str, text: str, el: str = 'span', attrs: str = '') -> str:
    """THE tag badge — every BUFF / NERF / NEW / REMOVED on the site is this one markup, drawn as a square with the tag's
    icon (owner 2026-12-24: "the tags take a lot of room"); its word stays in the markup for a screen reader and the hover
    (scripts.js `tooltip`), and shows on the filter buttons and in a head's facts. One fill
    (the size of a change is the % beside it, not the badge; owner 2026-10-04: two chips per row both shaded
    by size, and nine hand-made badges without the icon). The tag's pixel icon is the badge's CSS ::before
    (pixel_icons.tag_mask): an inline SVG per badge was ~600 copies of ten shapes on a hero page."""
    return f'<{el} class="tag {esc(cls)}"{attrs}>{esc(text)}</{el}>'


def filter_tag(t: str, n: int, attr: str, more: str = '') -> str:
    """THE tag button of a filter (a page's history, the change matrices, a patch's changes): the button every
    bar has, in the tag's colour (`t-<tag>`), its icon and word. How many rows it finds rides in `data-n`, not printed (owner 2026-12-23: "extra numbers at the tags"); at 0
    it fades (`n0`), since another filter or "Older patches" may bring some."""
    return (f'<button class="px-btn rl t-{t}{"" if n else " n0"}" {attr}="{t}"{more} data-n="{n}" aria-pressed="false">'
            f'{tag_badge(t, t.capitalize())}</button>')


def clear_button() -> str:
    """Out of sight until a filter is on (scripts.js)."""
    return '<button class="px-btn hf-clear" hidden>Clear</button>'


def tag_html(c: dict) -> str:
    cls, txt = tag_of(c)
    return tag_badge(cls, txt)


def note_badge(word: str) -> str:
    """A neutral badge for a row that is no counted change: TEXT on a name / description change (text_rows), NOTE on a
    patch-note line the files cannot back (history_view: status `code`). The tag column of those rows was blank, so
    they read as rows that had lost their tag (low items, review 2026-10-06); no filter or counter takes this class."""
    return tag_badge('note-tag', word)


def sort_changes(changes: list[dict]) -> list[dict]:
    return sorted(changes, key=lambda c: (TAG_ORDER.get(tag_of(c)[0], 9), c.get('label', '')))


# ---- grouping: one header per entity, tier swaps folded into REWORK rows ----

_TIER = re.compile(r'^T(\d): (.+)$')
# which status the folded row takes: the least documented one wins, so "Only hidden" keeps it
_STATUS_WEIGHT = {'mismatch': 0, 'unreleased': 1, 'unannounced': 2, 'hidden': 3, 'described': 4,
                  'rounded': 5, 'documented': 6, 'fix': 7}
HIDDEN_LIKE = ('hidden', 'unreleased', 'unannounced')
# "hidden change" — the eye — is ONE status everywhere: a row's eye stripe and the "Hidden changes" /
# "Only hidden" filters, every counter of it (bands, strip tiles, the home feed, the patch pages and list:
# `builders/patch_counts.py`): what Valve did not write down — hidden, and every change of an update that had no
# notes at all (unannounced: Rat King's release in build 6736 lost its eye and dropped out of the eye filter,
# review 2026-10-05). Work on a hero still in development (unreleased: "Before release") is not it (coverage audit
# 2026-10-05: City Never Sleeps read 1232, 620 and 212 in three places; the eye filter kept 1024 rows under 776).
NOT_IN_NOTES = ('hidden', 'unannounced')


def same_change(c: dict) -> tuple:
    """What makes rows of several entities ONE change — the label and the values: one edit over a unit family or a
    Game system's entries counts once (twelve breakable props). An entity that came or went is a change of its own:
    four new sketch pickups were "1 change" on the home page and their Game page (review 2026-10-17). THE signature of
    every counter that folds members (patch_counts, the home icons, the bands, the change matrix, the Game index)."""
    sig = (c.get('label'), c.get('old_s'), c.get('new_s'))
    return sig + (c.get('key'),) if str(c.get('path') or '').startswith('@') else sig


def not_in_notes(c: dict) -> bool:
    return c.get('status') in NOT_IN_NOTES


def fold_tier_swaps(changes: list[dict]) -> list[dict]:
    """An upgrade tier whose bonuses were both removed and added in one patch was
    replaced, not tweaked: 'T2: Buff Duration DEL, T2: Stun Duration NEW' becomes one
    REWORK row 'T2 upgrade: Buff Duration 25, … → Stun Duration 0.6'."""
    by_tier: dict[str, list[dict]] = {}
    for c in changes:
        m = _TIER.match(str(c.get('label', '')))
        if m:
            by_tier.setdefault(m.group(1), []).append(c)
    swapped = {t for t, cs in by_tier.items()
               if any(c.get('op') == 'add' for c in cs) and any(c.get('op') == 'remove' for c in cs)}
    if not swapped:
        return changes
    out, done = [], set()
    for c in changes:
        m = _TIER.match(str(c.get('label', '')))
        if not m or m.group(1) not in swapped:
            out.append(c)
            continue
        t = m.group(1)
        if t in done:
            continue
        done.add(t)
        cs = by_tier[t]

        def part(x: dict, side: str) -> str:
            return f'{_TIER.match(x["label"]).group(2)} {x.get(side) or ""}'.strip()
        old = ', '.join(part(x, 'old_s') for x in cs if x.get('op') != 'add')
        new = ', '.join(part(x, 'new_s') for x in cs if x.get('op') != 'remove')
        status = min((x.get('status', 'hidden') for x in cs), key=lambda s: _STATUS_WEIGHT.get(s, 9))
        out.append({'op': 'rework', 'cat': cs[0].get('cat'), 'label': f'T{t} upgrade', 'old_s': old,
                    'new_s': new, 'status': status, 'grad': 8, 'folded': len(cs), **folded_source(cs)})
    return out


def folded_source(rows: list[dict]) -> dict:
    """Where a row folded from several came from: the builds of all of them and its entity's key (`src_key`), so
    its eye still names and opens the build (evidence.row_evidence; a REWORK row had none)."""
    builds = sorted({b for c in rows for b in c.get('builds') or () if isinstance(b, int)})
    return {'builds': builds, 'src_key': rows[0].get('key') or rows[0].get('src_key')} if builds else {}


CORRUPTED = 'm_CorruptedItemInfo'
CORRUPTED_MIN = 3


def _signed(v) -> str:
    s = str(v or '')
    return f'+{s}' if re.match(r'^\d', s) else s


EXCLUDED = 'm_vecExcludedPenalties'


@lru_cache(maxsize=1)
def _penalty_names() -> dict[str, str]:
    from .common import load_json
    try:
        return load_json('abilities.json').get('penalties') or {}
    except FileNotFoundError:
        return {}


def penalty_words(v) -> str:
    """'TechDuration, MoveSpeed' -> 'Ability Duration, Move Speed': a Corrupted item's penalties by the game's own
    names (pipeline.abilities.corrupted_penalties; engine names sat on 38 rows, review 2026-10-05)."""
    names = _penalty_names()
    parts = [p.strip() for p in str(v or '').split(',') if p.strip()]
    return ', '.join(names.get(p, re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', p)) for p in parts)


def _fold_version(changes: list[dict], mine: list[dict], prefix: str, label: str, path: str) -> list[dict]:
    """Bonus rows of an item's other version that all appear (or all go) at once -> ONE row "<label>: A +1, B +2"
    and one change for every counter (fold_corrupted, fold_enhanced). Two bonuses under one label with one value
    are one ("Incoming Healing -25%, Incoming Healing -25%"), namesakes with other values say which is which
    (cards.disambiguate: "Debuff Resist · innate +8%, Debuff Resist +15%"); the penalties a Corrupted version
    never rolls close the list on their own ("· never rolls: Fire Rate, Move Speed"), not as a bonus."""
    from .cards import disambiguate
    ops = {c.get('op') for c in mine}
    if len(mine) < CORRUPTED_MIN or len(ops) != 1 or ops & {'change'}:
        return changes
    op = ops.pop()
    side = 'new_s' if op == 'add' else 'old_s'
    # sub-fields ("… › Fixed Corrupted Bonus") are how the bonus rolls, not a bonus
    bonuses = [c for c in mine if '›' not in str(c.get('label', '')) and not str(c.get('path', '')).endswith(EXCLUDED)]
    excluded = [c for c in mine if str(c.get('path', '')).endswith(EXCLUDED)]
    parts: list[str] = []
    for c in disambiguate(bonuses):
        part = f'{str(c.get("label", "")).removeprefix(prefix)} {_signed(c.get(side))}'.strip()
        if part not in parts:
            parts.append(part)
    text = ', '.join(parts)
    never = penalty_words(', '.join(str(c.get(side) or '') for c in excluded))
    if never:
        text += f' · never rolls: {never}'
    status = min((c.get('status', 'hidden') for c in mine), key=lambda s: _STATUS_WEIGHT.get(s, 9))
    first = changes.index(mine[0])
    # the version is the item's own: one bonus another 9 items share made the whole row "shared ×10 items"
    head = {k: v for k, v in mine[0].items() if not k.startswith('shared')}
    row = {**head, 'op': op, 'cat': 'balance', 'label': label, 'path': path,
           'old_s': text if op == 'remove' else '', 'new_s': text if op == 'add' else '',
           'status': status, 'dir': 'changed', 'pct': None, 'folded': len(mine), 'bonus_list': True,
           'shared': all(c.get('shared') for c in mine), **folded_source(mine)}
    folded = {id(c) for c in mine}
    rest = [c for c in changes if id(c) not in folded]
    return rest[:first] + [row] + rest[first:]     # where the first bonus row was


def fold_corrupted(changes: list[dict]) -> list[dict]:
    """City Never Sleeps gave 97 items a Corrupted version (the Broker trades it for the item:
    bonuses plus random penalties, m_CorruptedItemInfo): ~5 bonus rows an item, 474 NEW rows in all.
    An item whose corrupted bonuses all appear (or all go) at once is ONE row — "Corrupted version:
    Cooldown -4, Base Health +10" — and one change for the counters; a later tweak of a few bonuses
    stays row by row with its own direction."""
    mine = [c for c in changes if str(c.get('path') or '').startswith(CORRUPTED)]
    return _fold_version(changes, mine, 'Corrupted: ', 'Corrupted version', CORRUPTED)


ENHANCED = 'm_vecAbilityUpgrades[0].'
ENHANCED_PREFIX = 'Enhanced: '


def _enhanced(c: dict) -> bool:
    """A bonus of an item's Enhanced version (its upgrade entry: "Enhanced: …"; an item page files them in their
    own group with the prefix taken off, so the item id and the path say it there)."""
    if str(c.get('label') or '').startswith(ENHANCED_PREFIX):
        return True
    key = str(c.get('key') or '')
    return str(c.get('path') or '').startswith(ENHANCED) and ':upgrade_' in key


def fold_enhanced(changes: list[dict]) -> list[dict]:
    """Old Gods, New Blood gave the shop items an Enhanced version: ~3 bonus rows an item, 452 NEW rows that
    one line of the notes announced. Like the Corrupted version, an Enhanced version whose bonuses all appear
    (or all go) at once is ONE row "Enhanced version: Max Ammo +10%, Fire Rate +15%" and one change for every
    counter (hidden-story review 2026-10-05: Old Gods read 902 not in the notes); a later tweak of a few bonuses
    (2026-03-21) stays row by row. On the item page, inside its "Enhanced version" group, the row is "Bonuses"."""
    mine = [c for c in changes if _enhanced(c)]
    if not mine:
        return changes
    prefixed = str(mine[0].get('label') or '').startswith(ENHANCED_PREFIX)
    return _fold_version(changes, mine, ENHANCED_PREFIX, 'Enhanced version' if prefixed else 'Bonuses',
                         ENHANCED.rstrip('.'))


def fold_versions(changes: list[dict]) -> list[dict]:
    """An item's Corrupted and Enhanced versions, each one row when they come or go whole."""
    return fold_enhanced(fold_corrupted(changes))


# the counters' icons are the site's own pixel art (builders/pixel_icons.py), not font glyphs;
# tooltips (plain text) use words
TAG_WORDS = {'new': 'new', 'rework': 'reworked', 'buff': 'buffs', 'nerf': 'nerfs', 'del': 'removed', 'changed': 'changed'}
TAG_WORD_ONE = {'buff': 'buff', 'nerf': 'nerf'}      # "1 buff", not "1 buffs"


def tag_word(tag: str, n: int) -> str:
    return TAG_WORD_ONE.get(tag, TAG_WORDS.get(tag, tag)) if n == 1 else TAG_WORDS.get(tag, tag)


def pip(cls: str, n: int | str = '') -> str:
    """One counter: the tag's pixel icon (CSS, `.pip.<tag>::before`, the badge's mask) and a number, in the tag
    colour."""
    return f'<span class="pip {cls}">{n}</span>'


def counts_text(counts: dict[str, int]) -> str:
    """'9 new, 8 buffs, 9 nerfs' for a tooltip, in the tag order."""
    return ', '.join(f'{n} {tag_word(k, n)}' for k, n in sorted(counts.items(), key=lambda kv: TAG_ORDER.get(kv[0], 9)))


def tag_summary(changes: list[dict]) -> str:
    """Counters for an entity header in the index's glyph grammar: '▲3 ▼1 ✦2' (no zeros)."""
    counts: dict[str, int] = {}
    for c in changes:
        cls = tag_of(c)[0]
        counts[cls] = counts.get(cls, 0) + 1
    return '<span class="tsum">' + ''.join(
        pip(cls, n) for cls, n in sorted(counts.items(), key=lambda kv: TAG_ORDER.get(kv[0], 9))) + '</span>'


def key_change_rows(rows: list[dict], rel: str, owner_names: dict[str, str] | None = None) -> str:
    """'Biggest changes' table rows: icon + entity (+ its hero, dimmed) | tag | label | values."""
    from .common import entity_icon, pretty_id
    out = []
    for r in rows:
        file, _, eid = r['entity'].partition(':')
        ic = entity_icon(file, eid, r.get('kind') or '', rel, r.get('name'), r.get('owner'))
        pic = visual(ic, glyph_for(file, eid, r.get('kind') or ''))
        name = r['name'] if r.get('name') and r['name'] != eid else pretty_id(eid, r.get('owner'))
        who = (owner_names or {}).get(r.get('owner') or '')
        who = f'<span class="own">{esc(who)}</span>' if who and who != name else ''
        c = r['change']
        out.append(f'<tr class="ch"><td class="sc">{pic}{esc(name)}{who}</td><td class="tg">{tag_html(c)}</td>'
                   f'<td>{esc(c["label"])}</td><td class="ov">{vals_html(c)}</td></tr>')
    return ''.join(out)


_FLAG_PREFIX = re.compile(r'^(CITADEL_UNIT_TARGET_|CITADEL_ABILITY_BEHAVIOR_|CITADEL_|MODIFIER_STATE_|MODIFIER_VALUE_|'
                          r'EAbility|E[A-Z][a-z]+_|DOTA_)')
LONG_VALUE = 60


_NUMBERISH = re.compile(r'^[-+]?(\d+\.?\d*|\.\d+)[a-z%/]*$')
# flags Valve also writes without spaces: "CITADEL_ABILITY_BEHAVIOR_CHANNELLED|CITADEL_…" (2026-10-02)
_PIPED = re.compile(r'^[A-Z][A-Z0-9_]+(?:\s*\|\s*[A-Z][A-Z0-9_]+)+$')


def _flags(s) -> list[str] | None:
    """'A | B' bit flags or 'a, b, c' id lists -> items; None for plain values. Numbers are
    never flags: a recoil range "-0.1, 0.1" read "+-0.1 +0.1" on 314 rows (audit 2026-10-02) —
    a pair, a vector or prices by tier keep their order and repeats."""
    if not isinstance(s, str):
        return None
    if ' | ' in s or _PIPED.match(s):
        return [f.strip() for f in s.split('|') if f.strip()]
    parts = [f.strip() for f in s.split(', ')]
    if len(parts) > 1 and all(p and ' ' not in p for p in parts) and not any(_NUMBERISH.match(p) for p in parts):
        return parts
    return None


def _short_flag(f: str) -> str:
    named = ids_to_names(f)
    if named != f:
        return named
    if f.startswith('PBF_'):                    # an unlisted projectile flag: "pbf disabletouchonhit" until 2026-12-24
        return _CAMEL.sub(' ', f.removeprefix('PBF_')).lower()
    return _FLAG_PREFIX.sub('', f).replace('_', ' ').lower()


_SIDE_CLASS = {1: 'good', -1: 'bad', 0: 'even'}
# what a target means for an item that is no aimed ability: Restorative Shot's modifier has m_bProcOnFriendlyBulletHits
# (6711) and the item gained allied heroes in 6790, read raw as "Can target +allied heroes" (leftover of 2026-10-17)
ALLY_PROC_WORDS = {'abilities.vdata:upgrade_medic_bullets:m_nAbilityTargetTypes':
                   {'allied heroes': 'allied heroes (its shots proc on them)'}}


_ENUM_VALUE = re.compile(r'^E[A-Z][A-Za-z0-9]*?_([A-Za-z0-9_]+)$')            # EHeroDevState_PreRelease
_CAPS_VALUE = re.compile(r'^[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+$')                 # CITADEL_UNIT_TARGET_NEUTRAL
_CAPS_PREFIX = re.compile(r'^(CITADEL_UNIT_TARGET_|CITADEL_ABILITY_BEHAVIOR_|CITADEL_|MODIFIER_STATE_|MODIFIER_VALUE_|DOTA_)')
_FILE_VALUE = re.compile(r'^file://\{[a-z]+\}/(?:.*/)?([^/]+?)(?:\.[a-z0-9]+)?$', re.I)
_CAMEL = re.compile(r'(?<=[a-z0-9])(?=[A-Z])|_')


@lru_cache(maxsize=None)
def readable_value(s: str) -> str:
    """Engine spellings a player cannot read, as words: 'EHeroDevState_PreRelease' -> 'Pre Release',
    'CITADEL_UNIT_TARGET_NEUTRAL' -> 'Neutral', 'file://{images}/…/sticker_baba.psd' -> 'sticker_baba'.
    Numbers and ordinary text pass through; a 'A | B' flag list word by word (171 raw
    CITADEL_ABILITY_BEHAVIOR_* in the notes' "described" lists, 2026-10-02)."""
    if ' | ' in s or _PIPED.match(s):
        return ' | '.join(readable_value(p.strip()) for p in s.split('|') if p.strip())
    m = _ENUM_VALUE.match(s)
    if m:
        if s.startswith('EItemSlotType_') and m.group(1) in SHOP_SLOT:
            return SHOP_SLOT[m.group(1)]        # the shop's words: "Tech" is Spirit, "Armor" Vitality
        return ' '.join(w for w in _CAMEL.split(m.group(1)) if w)
    if _CAPS_VALUE.match(s):
        return game_words(_CAPS_PREFIX.sub('', s).replace('_', ' ').title())
    if s.startswith('PBF_'):
        return _short_flag(s)
    m = _FILE_VALUE.match(s)
    if m:
        return m.group(1)
    return s


# 9999 / 99999 is how the game writes "no limit" (Channel Move Speed 50 -> 9999, Max Stacks 99 -> 9999)
_NO_LIMIT = re.compile(r'^(?:9999|99999)(?:\.0+)?[a-z%/]*$')
# one wording for both of the game's spellings (9999 and -1): "∞ → no limit" read as a change on 4 rows
# (Rabbit Hex's Channel Move Speed, audit 2026-10-04)
NO_LIMIT = 'no limit'


def shown_value(s) -> str:
    """A value as the page prints it: ids as names, engine enums as words, 9999 as "no limit"."""
    if s is None:
        return ''
    s = str(s)
    return NO_LIMIT if _NO_LIMIT.match(s.strip()) else readable_value(ids_to_names(s))


def _clip(s) -> str:
    s = shown_value(s)
    return s if len(s) <= LONG_VALUE else s[:LONG_VALUE - 1] + '…'


PCT_PAD = '<span class="pct-pad"></span>'
PCT_STEPS = (5, 15, 30, 60)      # |%| boundaries of the pill's 5 colour strengths (scripts.js pctGrade mirrors them)


def pct_grade(pct: float) -> int:
    """1 (a nudge, faint pill) .. 5 (60%+, full colour)."""
    a = abs(pct)
    return 1 + sum(a >= s for s in PCT_STEPS)


_MINUS_ONE = re.compile(r'^[-−]1(?:\.0+)?(?:m|s|m/s)?$')       # not "-1%": a real one-percent penalty
_UNIT_TAIL = re.compile(r'^([-−+]?\d+(?:\.\d+)?)(m/s|m|s|%)$')
_BARE_NUM = re.compile(r'^[-−+]?\d+(?:\.\d+)?$')


_BONUS_PATH = re.compile(r'\.m_strBonus$')
_NEG_NUM = re.compile(r'^[-−](\d+(?:\.\d+)?)')


def _sentinel(s: str, c: dict | None = None, other: str | None = None) -> str:
    """The game's "-1" (no cap, no charge limit, the default) and an empty value, as a reader says them
    (advisor round 3: "Channel Move Speed 8m → −1" on 29 rows, "Weapon Damage 20% →"). Not a T1-T3 /
    Enhanced / Corrupted bonus (`c`'s path ends .m_strBonus: "−1s" there is a second off the cooldown,
    Djinn's Mark T3 −0.75s → −1s read "no limit"), nor a value whose other side is another negative
    number (Sharpshooter's move speed penalty −0.5 → −1 m/s; python audit 2026-10-04)."""
    if s is None or str(s).strip() == '':
        return '—'
    if not _MINUS_ONE.match(str(s).strip()):
        return s
    if c is not None and _BONUS_PATH.search(str(c.get('path') or '')):
        return s
    m = _NEG_NUM.match(str(other or '').strip())
    if m and float(m.group(1)) != 1.0:
        return s
    path = str((c or {}).get('path') or '')
    return next((w for rx, w in _SENTINEL_WORDS if rx.search(path)), NO_LIMIT)


# what -1 means where it is not "no limit": a charge delay, a weapon's spin-up or spread decay "as the
# ability's default" (16 Venator rows read "Charge Delay 0s → no limit", audit 2026-10-04), a buff that
# never runs out
_SENTINEL_WORDS = ((re.compile(r'AbilityCooldownBetweenCharge|m_fl(?:BuildUpRate|MaxSpinCycleTime|'
                               r'ShootSpreadPenaltyDecayDelay)$'), 'default'),
                   (re.compile(r'(?:^|\.)m_flDuration$'), 'permanent'))


def _same_unit(old: str, new: str) -> tuple[str, str]:
    """"50 → 20m" reads as two kinds of number: the unit goes on both sides."""
    mo, mn = _UNIT_TAIL.match(str(old)), _UNIT_TAIL.match(str(new))
    if mn and not mo and _BARE_NUM.match(str(old)):
        return f'{old}{mn.group(2)}', new
    if mo and not mn and _BARE_NUM.match(str(new)):
        return old, f'{new}{mo.group(2)}'
    return old, new


_LIST_NUM = re.compile(r'^[-+]?(?:\d+\.?\d*|\.\d+)(?:m|s|%|m/s)?$')
# a [min, max] pair (review 2026-10-05: "Aiming Move Spread Penalty 0, 0.15 → —", "Horizontal Recoil -0.4, 0.4 → 0, 0")
_RANGE_PAIR = re.compile(r'(Range|SpreadPenalty|Spread|Recoil|EnableTime|AimingSpread)\w*$', re.I)


def _numbers(v) -> list[str] | None:
    if not isinstance(v, str) or ', ' not in v:
        return None
    parts = [p.strip() for p in v.split(', ')]
    return parts if len(parts) > 1 and all(_LIST_NUM.match(p) for p in parts) else None


def _range_text(parts: list[str]) -> str:
    a, b = parts
    x, y = (float(re.sub(r'[^\d.+-]', '', v)) for v in (a, b))
    if x == y == 0:
        return 'none'
    if x == -y:
        return f'±{b.lstrip("+-")}'
    return f'{a}–{b}'


def number_lists(path: str, old, new) -> tuple | None:
    """A field whose value is a list of numbers (229 rows read "0, 0.15 → —", "0, 500, 1250, 3000, 6000 → 0, 800, …";
    review 2026-10-05): a [min, max] pair as a range ("0–0.15", "±0.4 → none"), equal lists by the positions that
    moved ("#2 500 → 800 · #3 1250 → 1600"); ('steps', text) or ('pair', old, new), None for anything else."""
    a, b = _numbers(old), _numbers(new)
    if a is None and b is None:
        return None
    pair = _RANGE_PAIR.search(path.rsplit('.', 1)[-1] if '.' in path else path)
    if pair and all(x is None or len(x) == 2 for x in (a, b)):
        return ('pair', _range_text(a) if a else old, _range_text(b) if b else new)
    if a is not None and b is not None and len(a) == len(b):
        moved = [f'#{i + 1} {x} → {y}' for i, (x, y) in enumerate(zip(a, b)) if x != y]
        if moved:
            return ('steps', ' · '.join(moved))
    if a is not None and b is not None and len(b) > len(a) and b[:len(a)] == a:
        return ('steps', ' · '.join(f'new #{i + 1} {y}' for i, y in enumerate(b) if i >= len(a)))
    return None


# a yes / no field whose name says what holds: "Can Proc From Items", "Is Hidden", "Should Apply Ability Cooldown",
# "Uses Flight Controls", "Reduced by CC diminishing returns" (#22: "yes → no" said nothing a player reads)
_PREDICATE = re.compile(r'^(?:can|is|are|has|have|should|does|do|uses?|requires?|ignores?|applies|apply|allows?|'
                        r'blocks?|shows?|counts?|pierces?|breaks?|interrupts?|triggers?|reveals?|drops?|scales?|'
                        r'affects?|disables?|prevents?|keeps?|reduced|chases?|returns?)\b', re.I)


def _yes_no(v) -> bool | None:
    """yes / no only: "Drops 1 → 0" of a counting field is a number, not "no longer"."""
    s = str(v).strip().lower() if v is not None else ''
    return True if s in ('yes', 'true') else False if s in ('no', 'false') else None


def bool_move(c: dict, old_s, new_s) -> str | None:
    """'now' / 'no longer' for a yes / no field whose label reads as what holds ("Can Proc From Items · no longer",
    "Uses Flight Controls · now"); None for any other field or a label that names a thing ("yes → no" stays)."""
    if not _PREDICATE.match(str(c.get('label') or '').rsplit(' › ', 1)[-1]):
        return None
    o, n, op = _yes_no(old_s), _yes_no(new_s), c.get('op')
    if op == 'change' and o is not None and n is not None and o != n:
        return 'now' if n else 'no longer'
    if op == 'add' and n:
        return 'now'
    if op == 'remove' and o:
        return 'no longer'
    return None


def shown_pair(c: dict) -> tuple:
    """A row's values as the page prints them — ONE function for the rows (vals_html), the hover cards (vals_text)
    and the change matrices' cards (dynamics_page._sample_values); review 2026-10-05: three hand copies disagreed
    on 840 rows ("no limit → −20s" where the row said "−1s → −20s", "castable while busy" for "castable during
    other actions"). Returns ('none',), ('list', old, new) for a folded bonus list or tier swap, ('flags',
    [(text, side class or '')]) for a flag set's moves, else ('pair', old, new)."""
    if c.get('came_with'):
        return ('list', '', c['came_with'])     # a new entity's numbers on its arrival row (builders/arrivals.py)
    if c.get('cat') in ('visual', 'audio', 'ui') or str(c.get('path', '')).startswith('@'):
        return ('none',)
    op = c.get('op')
    old_s, new_s = c.get('old_s', c.get('old')), c.get('new_s', c.get('new'))
    if op == 'rework' or c.get('bonus_list'):
        return ('list', old_s or '', new_s or '')
    path = str(c.get('path') or '')
    if path.endswith(EXCLUDED):          # a Corrupted item's penalties by the game's names
        old_s, new_s = (penalty_words(v) if v not in (None, '', '—') else v for v in (old_s, new_s))
    d = flag_rules.diff(path, old_s, new_s) if path else None
    if d is not None and (d[0] or d[1]):
        return ('flags', [(f'+{ALLY_PROC_WORDS.get(c.get("key"), {}).get(w, w)}', _SIDE_CLASS[s]) for w, s in d[0]]
                + [(f'−{w}', _SIDE_CLASS[-s]) for w, s in d[1]])
    a, b = _flags(old_s), _flags(new_s)
    if a is not None or b is not None:
        none = ('', '—', None)                    # an absent side is no flag ("−—" on 41 rows)
        a = set(a or ([old_s] if old_s not in none else []))
        b = set(b or ([new_s] if new_s not in none else []))
        return ('flags', [(f'+{_short_flag(f)}', 'add') for f in sorted(b - a)]
                + [(f'−{_short_flag(f)}', 'rem') for f in sorted(a - b)])
    lists = number_lists(path, old_s, new_s)
    if lists:
        return lists
    moved = bool_move(c, old_s, new_s)
    if moved:
        return ('steps', moved)
    # "EItemSlotType_Tech → EItemSlotType_Armor" is the item moving from the Spirit to the Vitality shop; the
    # sentinels judge each side against the other's value BEFORE either is replaced
    old_s, new_s = (flag_rules.enum_words(path, v) or ('—' if flag_rules.enum_none(path, v) else v)
                    for v in (old_s, new_s))
    old_s, new_s = _clip(old_s), _clip(new_s)
    old_s, new_s = _sentinel(old_s, c, new_s), _sentinel(new_s, c, old_s)
    if not c.get('unit_switch'):     # "30% → 2": Valve dropped the unit, the old one is not the new one's
        old_s, new_s = _same_unit(old_s, new_s)
    return ('pair', old_s, new_s)


def pct_words(p: float) -> str:
    """"+3.5%", "+17%", "-40%": a tenth says something under 10% only (0.6s → 0.7s is +17%, not +16.7%); halves away from
    zero, as scripts.js `pctText` rounds them."""
    if abs(p) < 9.95:
        return f'{p:+.1f}%'
    return f'{"+" if p > 0 else "-"}{int(abs(p) + .5)}%'


def vals_html(c: dict) -> str:
    op = c.get('op')
    if c.get('cat') in ('visual', 'audio', 'ui'):
        return f'<span class="vals muted">{esc(op)}</span>'
    v = shown_pair(c)
    if v[0] == 'none':
        return ''                 # "Added to the game files": the event itself, no value (it read "· —")
    if v[0] == 'list':
        if op == 'rework':        # folded tier swap: bonus lists, may wrap
            return (f'<span class="vals wrap"><span class="old">{esc(v[1])}</span><span class="arrow">→</span>'
                    f'<span class="new">{esc(v[2])}</span></span>')
        # folded Corrupted / Enhanced version: one list of bonuses, may wrap
        return f'<span class="vals wrap"><span class="{"new" if op == "add" else "old"}">{esc(v[2] or v[1])}</span></span>'
    if v[0] == 'steps' and v[1] in ('now', 'no longer'):      # a yes / no field: in the was → now columns like any value
        now = v[1] == 'now'
        v = ('pair', '' if op == 'add' else 'no' if now else 'yes', 'yes' if now else 'no')
    if v[0] == 'steps':            # a list by the positions that moved (number_lists)
        return f'<span class="vals wrap"><span class="new">{esc(v[1])}</span></span>'
    if v[0] == 'flags':
        # a listed bit's chip takes the colour of the side it moved the owner to (pipeline.flags)
        return '<span class="vals flags">' + ''.join(
            f'<span class="flag {"add" if w.startswith("+") else "rem"}{"" if s in ("add", "rem") else " " + s}">'
            f'{esc(w)}</span>' for w, s in v[1]) + '</span>'
    old_s, new_s = v[1], v[2]
    # rows without a % pill keep its slot (.pct-pad, shown only in change rows), so the new
    # values of every row end on one vertical line
    if op == 'add':
        return f'<span class="vals"><span class="new">{esc(new_s)}</span>{PCT_PAD}</span>'
    if op == 'remove':
        return (f'<span class="vals gone"><span class="old">{esc(old_s)}</span><span class="arrow">→</span>'
                f'<span class="new dash">—</span>{PCT_PAD}</span>')
    d = c.get('dir', 'changed')
    pct = c.get('pct')
    pct_s = (f'<span class="pct dir-{esc(d)}" data-g="{pct_grade(pct)}">{pct_words(pct)}</span>'
             if isinstance(pct, (int, float)) else PCT_PAD)
    return (f'<span class="vals"><span class="old">{esc(old_s)}</span><span class="arrow">→</span>'
            f'<span class="new dir-{esc(d)}">{esc(new_s)}</span>{pct_s}</span>')


def vals_text(c: dict) -> tuple[str, str]:
    """(old, new) as plain text the way vals_html prints them (`shown_pair`) — names for ids, "no limit", the unit
    on both sides, a flag list as its +added / −removed — for the hover cards (scripts.js renders them)."""
    v = shown_pair(c)
    if v[0] == 'none':
        return '', ''
    if v[0] == 'list':
        return _clip(v[1]) if v[1] else '', _clip(v[2]) if v[2] else ''
    if v[0] == 'steps':
        return '', v[1] if len(v[1]) <= LONG_VALUE else v[1][:LONG_VALUE - 1] + '…'
    if v[0] == 'flags':
        text = ' '.join(w for w, _ in v[1])
        return '', text if len(text) <= LONG_VALUE else text[:LONG_VALUE - 1] + '…'
    op = c.get('op')
    if op == 'add':
        return '', v[2]
    if op == 'remove':
        return v[1], ''
    return v[1], v[2]
