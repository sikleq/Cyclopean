"""Two last looks at a window's ties, after every line has been read (Fable's audit 2026-12-24, 700 findings):

- `stated_values`: a change still hidden whose numbers and property a line of its own entity states becomes that line's
  ("Rapid Recharge: Now gains +12% Weapon Damage (T1 Extra Charge gives +6%)" left Weapon Damage 12% hidden);
- `own_line_only`: a change whose numbers one of its lines gives keeps no line that gives others ("Vindicta: Assassinate
  T2 reduced from +120 to +110" also carried "All objectives now take 50% less damage", 499 such ties in the archive);
- `drop_looks`: a line about a sound, an effect, an animation or a panel holds no numbers of the game;
- `untie`: what no rule can tell, one by one (data/overrides/line_fixes.json, not_this_line)."""
from __future__ import annotations

import re
from dataclasses import replace

from . import match_rules as rules
from .classify import GAMEPLAY_CATS, STREET_BRAWL_VALUE
from .match_score import INLINE_NAME_MIN, ent_key, label_words, names_whole_property, pct_close, verb_sign
from .match_values import (GENERIC_WORDS, _BY_RE, _PARENS, _PCT_LESS, MChange, _tokens, exact_pair, expand_words, num, parse_pairs,
                           value_matches, words)

# the numbers a line gives ("T2" and "150/2.0" too: the first is no number, the second is two)
_NUMBER = re.compile(r'(?<![\w.])[-+]?\d*\.?\d+')
_THOUSANDS = re.compile(r'(?<![\d,])(\d{1,3}),(\d{3})(?![\d,])')
_TIER_OF_LABEL = re.compile(r'^T([1-3]):')
_TIER_ON_LINE = re.compile(r'\bT([1-3])\b')
# whose stat it is: "Damage Resist vs Walker" is not a line about Guardians
_WHOSE = {'guardian', 'walker', 'patron', 'shrine', 'trooper', 'neutral', 'objective'}
# label words that name no property alone
_LOOSE_WORDS = {'bonus', 'bonu', 'value', 'amount', 'per', 'max', 'min'}
_ENHANCED = re.compile(r'\benhanced\b', re.I)
_CLOSED = ('heading', 'repeated')


def body(text: str) -> str:
    """The line after its subject's colon."""
    return text.split(':', 1)[1] if ':' in text[:48] else text


def _numbers(text: str) -> list[float]:
    """The line's numbers, without the percent it moves something BY ("hitbox reduced by 10%" states no value 10)."""
    rest = _THOUSANDS.sub(r'\1\2', body(text))
    for rx in (_BY_RE, _PCT_LESS):
        rest = rx.sub(' ', rest)
    return [abs(float(x)) for x in _NUMBER.findall(rest)]


def states(c: MChange, text: str) -> bool:
    """The line gives every number of the change: both sides of a move, the value of a field that came or went (a zero
    side is ours: "no longer", "now has")."""
    sides = [None if c.op == 'add' else num(c.old), None if c.op == 'remove' else num(c.new)]
    values = [v for v in sides if v]
    if not values or (c.op == 'change' and None in sides):
        return False
    said = _numbers(text)
    return all(any(value_matches(v, x, c) for x in said) for v in values)


def _property_named(c: MChange, text: str) -> bool:
    """Every word of the property is on the line, and the unit it is against."""
    rest = body(text)
    lw = expand_words(words(rest)) | words(text) & _WHOSE
    whose = _tokens(c.label or '') & _WHOSE
    prop = (c.label or '').rpartition('›')[2]
    own = _tokens(re.sub(r'^T[1-3]:', '', prop)) - _LOOSE_WORDS
    said = rules.expand_label_words(_tokens(rest))
    if 'resistance' in said:
        said |= {'resist'}
    if 'resist' in own and re.search(r'\bdamage resist', rest, re.I):
        said |= {'bullet', 'spirit'}        # "80% Damage Resistance" is the bullet's and the spirit's
    if not own - GENERIC_WORDS and not own <= said:
        return False                        # "Bullet Resist" has no word of its own: all of them
    return (bool(own) and names_whole_property(replace(c, label=prop), lw) and whose <= rules.expand_label_words(_tokens(text))
            and bool(label_words(c) & lw or own <= said))


def _tier_fits(c: MChange, text: str) -> bool:
    """A tier's bonus on a line that names the tier; the base value on a line that names none (or says "base")."""
    t = _TIER_OF_LABEL.match(c.label or '')
    said = set(_TIER_ON_LINE.findall(text))
    if t:
        return t.group(1) in said
    return not said or c.kind == 'item' or bool(re.search(r'\bbase\b', _PARENS.sub(' ', text), re.I))


def _bare_small(c: MChange) -> bool:
    """A field that came with 1, 2 or 3 is on any line with such a count ("Joker Weight 1")."""
    v = num(c.new if c.op != 'remove' else c.old)
    return c.op != 'change' and v is not None and abs(v) <= 3 and float(v).is_integer() and not c.unit


def _named(text: str, names: dict[str, list[str]]) -> set[str]:
    """The entities whose own name the line writes out (a name inside a longer one is not named)."""
    low = text.lower()
    found = [n for n in names if len(n) >= INLINE_NAME_MIN and n in low and re.search(rf'\b{re.escape(n)}\b', low)]
    found = [n for n in found if not any(n != m and n in m for m in found)]
    return {k for n in found for k in names[n]}


def stated_values(sections: list[dict], changes: list[MChange], idx: dict[str, list[str]], mode_of) -> int:
    """Hidden changes a line of their own entity states, number and property. `mode_of(line)`: a Street Brawl line, the
    only ones that speak of the mode's values. Returns how many."""
    hidden: dict[str, list[MChange]] = {}
    for c in changes:
        if c.status == 'hidden' and c.cat in GAMEPLAY_CATS and c.file != 'convars':
            hidden.setdefault(ent_key(c), []).append(c)
    names = {n: ks for n, ks in idx.items() if any(k in hidden for k in ks)}
    n = 0
    for ln in (x for s in sections for x in s['lines']):
        if ln['status'] in _CLOSED or not _NUMBER.search(ln['text']):
            continue
        text = ln['text']
        keys = _named(text, names) | (rules.alias_keys(text) & hidden.keys())
        # a unit's aside is no news of it: "Walker ally aura (grants +15% Bullet and Spirit Resist) range reduced"
        for c in (c for k in sorted(keys) for c in hidden.get(k, ())):
            text = ln['text'] if c.file == 'abilities.vdata' or c.file == 'heroes.vdata' else _PARENS.sub(' ', ln['text'])
            if (c.status != 'hidden' or bool(STREET_BRAWL_VALUE.search(c.path)) != mode_of(ln)
                    or bool(_ENHANCED.search(c.label or '')) != bool(_ENHANCED.search(text))
                    or _bare_small(c) or not _tier_fits(c, text) or not states(c, text) or not _property_named(c, text)):
                continue
            c.status = 'documented'
            c.lines.append(ln['text'])
            if c.key not in ln['changes']:
                ln['changes'].append(c.key)
            if ln['status'] in ('unmatched', 'untracked'):
                ln['status'] = 'documented'
                ln.pop('topic', None)
            n += 1
    return n


def gives_numbers(c: MChange, text: str) -> bool:
    """The line has the change's own pair or values."""
    return bool(exact_pair(c, parse_pairs(body(text)))) or states(c, text)


def fits(c: MChange, text: str) -> bool:
    """The change's numbers are the line's: its pair, its values or the percent it moved by."""
    if gives_numbers(c, text):
        return True
    rest = body(text)
    m = _BY_RE.search(rest) or _PCT_LESS.search(rest)
    return bool(m) and pct_close(c, float(m.group('p')), verb_sign(text), True, True)


def closest(c: MChange, good: list[str], names: dict[str, list[str]]) -> list[str]:
    """Of the lines that give a change's numbers, those that write out its entity's name, then those that name its whole
    property: "Rejuv duration reduced from 4 to 3 minutes" is not Metal Skin's 4s -> 3s, "Bullet Shield increased from 200
    to 250" not the Spirit Shield's."""
    key = ent_key(c)
    prop = _tokens((c.label or '').rpartition('›')[2]) - _LOOSE_WORDS
    for own in (lambda t: key in _named(t, names) or key in rules.alias_keys(t), lambda t: _property_named(c, t),
                lambda t: prop <= rules.expand_label_words(_tokens(body(t)))):
        kept = [t for t in good if own(t)]
        good = kept or good
    if len(good) > 1 and c.op == 'change':      # a value that came may stand on both lines: the aura that went, the runner's own resist
        # "Bullet Shield …" and "Spirit Shield increased from 200 to 250" for Spirit Shield Health: most of its words
        name = _tokens((c.label or '').rpartition('›')[2])
        said = [len(name & rules.expand_label_words(_tokens(body(t)))) for t in good]
        good = [t for t, k in zip(good, said) if k == max(said)]
    return good


# work on how the game sounds, looks and reads ("New in-air looping sound …", "Updated animation set", "Effects revision",
# "Boon rewards now list …"): its words name abilities, its line changes no number of theirs
_LOOKS = re.compile(r'\bplays? an? (\w+ )?sound\b|\blooping sound\b|\banimation set\b|\beffects? revisions?\b|\bcamera modifier\b|'
                    r'\bsuccess sound\b|\badded an? (ui )?highlight\b|\bstats panel now shows\b|\brewards now list\b', re.I)


def _same(kept: str, text: str) -> bool:
    """A change keeps its line with the heading it stood under ("Restorative Locket: Now plays a sound …")."""
    return kept == text or kept.endswith(': ' + text)


def _release(sections: list[dict], c: MChange, texts: set[str]) -> int:
    """Takes a change off the lines with these texts; a line left with nothing is open again. Returns the ties taken."""
    n = 0
    for ln in (x for s in sections for x in s['lines'] if c.key in x['changes'] and any(_same(t, x['text']) for t in texts)):
        ln['changes'] = [k for k in ln['changes'] if k != c.key]
        n += 1
        if not ln['changes'] and ln['status'] not in ('fix', 'heading'):
            ln['status'] = 'unmatched'
            ln.pop('data', None)
    return n


def _let_go(sections: list[dict], c: MChange, texts: set[str]) -> int:
    """`_release`, and the change is hidden when no line is left to it."""
    gone = {t for t in c.lines if any(_same(t, x) for x in texts)}
    if not gone:
        return 0
    n = _release(sections, c, gone)
    c.lines = [t for t in c.lines if t not in gone]
    if not c.lines and c.status in ('documented', 'described'):
        c.status = 'hidden'
    return n


def drop_looks(sections: list[dict], changes: list[MChange]) -> int:
    """Gameplay changes leave the lines about sounds, effects, animations and panels ("Now plays a sound every time a stack
    is gained" held Heal Per Stack 30 -> 20, which nobody announced)."""
    looks = {x['text'] for s in sections for x in s['lines'] if _LOOKS.search(x['text']) and not parse_pairs(body(x['text']))}
    n = sum(_let_go(sections, c, looks) for c in changes if c.cat in GAMEPLAY_CATS) if looks else 0
    for ln in (x for s in sections for x in s['lines'] if x['text'] in looks and x['status'] == 'unmatched'):
        ln['status'] = 'untracked'
        ln['topic'] = 'sound' if 'sound' in ln['text'].lower() else 'visual' if re.search(
            r'effect|animation|camera', ln['text'], re.I) else 'interface'
    return n


def untie(pid: str, sections: list[dict], changes: list[MChange], fixes: list[dict], in_scope) -> int:
    """The ties read as wrong one by one: `fixes` = line_fixes.json's not_this_line, `in_scope(scope, change)`."""
    n = 0
    for f in (f for f in fixes if f['patch'] == pid):
        texts = {x['text'] for s in sections for x in s['lines'] if f['line'].lower() in x['text'].lower()}
        for c in changes:
            if any(in_scope(m, c) for m in f['match']):
                n += _let_go(sections, c, texts)
    return n


def own_line_only(sections: list[dict], changes: list[MChange], idx: dict[str, list[str]] | None = None) -> int:
    """Takes a change off the lines that give other numbers (or none) when one of its lines gives its own. A line left
    with nothing keeps its state only if it is a fix. Returns the ties taken."""
    n = 0
    for c in changes:
        texts = list(dict.fromkeys(c.lines))
        if len(texts) < 2 or c.cat not in GAMEPLAY_CATS:
            continue
        # its numbers first: "cost of stay damage reduced from 150 to 75" is no "pierces at 50% reduced damage"
        good = [t for t in texts if gives_numbers(c, t)] or [t for t in texts if fits(c, t)]
        good = closest(c, good, idx or {})
        if not good or len(good) == len(texts):
            continue
        c.lines = good
        n += _release(sections, c, set(texts) - set(good))
    return n

