"""Which lines of the patch notes stand on an entity's own page, in Valve's words (`history_view.history_table`).

The rows of a history are what the files changed. A line the files could not back has always stood beside them
(`TEXT_STATUSES`). Two kinds were missing, found by comparing every history with deadlock.wiki's (2026-12-29):

- a line in words that the matcher tied to some field (status `described`): Vindicta's page had "Interrupted by: controls
  locked" and nowhere "Flight now allows parry to be used". It stands there unless its numbers are the rows' own
  (`told_by_rows`);
- a line without a "Name:" in front that is about an objective or a trooper ("Parrying a trooper now stuns the trooper"):
  it stood on no page but the patch's. `about` reads whom it speaks of; `history_table` asks for `mention(name)`."""
from __future__ import annotations

import re
from functools import lru_cache

# lines the files could not back: changes in the game's code (the files did not move), bug fixes, and 'unmatched', 'nodata'
# (before mid-2024's files), 'untracked' (sounds / looks / hitboxes): the concept audit of 2026-11-13 found 400 such lines
# naming a hero, item or unit on no page but the patch's ("Mid-Boss: Bounty reduced from 3000 to 1500")
TEXT_STATUSES = ('code', 'fix', 'unmatched', 'nodata', 'untracked')
MENTION = 'about:'
# a longer line is a release post's prose about a new hero (2025-08-18, "Mina is a glass cannon that …"), not a change
PROSE_MIN = 300

# whom a line without a subject can be about: the page's name -> how the notes write it
_ABOUT = tuple((name, re.compile(rf'\b(?:{rx})\b', re.I)) for name, rx in (
    ('Walker', r'walkers?'),
    ('Base Guardian', r'base guardians?'),
    ('Guardian', r'(?<!base )guardians?(?! ward)'),
    ('Patron', r'patrons?'),
    ('Shrine', r'shrines?'),
    ('Medic Trooper', r'medic troopers?'),
    ('Trooper', r'(?<!medic )(?<!hero clone )troopers?'),
    ('Mid-Boss', r'mid[ -]?boss'),
    ('Urn', r'(?:soul )?urn'),
    ('Unstable Rift', r'unstable rift'),
    ('Rejuvenator', r'rejuv(?:enator)?'),
))
# what a line is about stands before its verb: "Shrines are now invulnerable until one pair of Base Guardians …" is the
# Shrine's alone. Work on the map and the looks ("Added cover in front of the Amber Guardian") is about the map
_VERB = re.compile(r'\b(?:now|no longer|will|can|cannot|is|are|was|has|have|had|gets?|grants?|gives?|gains?|deals?|takes?|starts?|'
                   r'spawns?|increas\w+|reduc\w+|decreas\w+|rescaled|changed|adjusted|improved|removed|moved|from|not|when|'
                   r'if|while|until|after|grows?|scales?|attack no)\b', re.I)
_MAP_WORK = re.compile(r'^(?:added|removed|moved|updated|new|adding|adjusted|replaced|started|extended|widened|turned)\b', re.I)
_LEAD = re.compile(r'^(?:fixed|fix|increased|decreased|reduced)\b(?:\s+(?:a|an|the|some|bugs?|issues?|with|where|that|causing|cases?|of)\b)*\s*',
                   re.I)
_FIX = re.compile(r'^fix', re.I)
FIX_HEAD = 45           # "Fixed Guardian trying to shoot people …": no verb of the list, its first words say of whom
# the rows show a replaced tier whole (REWORK, both bonus sets)
_TIER_SWAP = re.compile(r'\bT[1-4] changed from\b', re.I)
_NUMBER = re.compile(r'(?<![A-Za-z\d.])\d+(?:\.\d+)?')


def mention(name: str) -> str:
    """The key under which `by_subject` keeps the lines about `name` that do not start with it."""
    return MENTION + name.strip().lower()


def about(text: str) -> list[str]:
    """The objectives and troopers a line without a subject is about: those named before its verb."""
    if _MAP_WORK.match(text):
        return []
    body = _LEAD.sub('', text)
    verb = _VERB.search(body)
    head = body[:verb.start()] if verb else body[:FIX_HEAD] if _FIX.match(text) else ''
    return [name for name, rx in _ABOUT if rx.search(head)]


@lru_cache(maxsize=None)
def subject_key(subject: str) -> str:
    """The name a line's subject is kept under, lower case: "Doorman" is The Doorman's (22 lines were on no page)."""
    from .notes_view import _by_name
    key = subject.strip().lower()
    e = _by_name().get(key)
    full = ((e or {}).get('name') or '').strip().lower()
    return full if full == f'the {key}' else key


def short_names(names: list[str]) -> list[str]:
    """`names` with "Doorman" for "The Doorman", so its lines drop the name whichever way they write it."""
    return names + [n[4:] for n in names if n.lower().startswith('the ')]


def _numbers(text: str) -> set[float]:
    return {float(x) for x in _NUMBER.findall(text or '')}


def told_by_rows(text: str, changes: list[dict]) -> bool:
    """Every number of the line is a value of the rows beside it (a share may be written 0.35 there, or 0.65 of the whole,
    and 35% in the line), or the line is a tier's swap. A line without numbers, or with one the files do not have ("T2
    increased from +90 to +120", the files 108), says more."""
    if _TIER_SWAP.search(text):
        return True
    said = _numbers(text)
    if not said:
        return False
    have = {v for c in changes for k in ('old_s', 'new_s') for v in _numbers(str(c.get(k) or ''))}
    have |= {v * 100 for v in have} | {abs(1 - v) * 100 for v in have}
    return all(any(abs(n - v) <= max(.03 * abs(n), .005) for v in have) for n in said)


def shown_line(ln: dict, key_set: set[str], changes_of: dict[str, list[dict]], unit: bool = False) -> bool:
    """Whether a note line stands on the page of `key_set`; `changes_of`: the page's rows of this patch, by key.
    `unit`: a unit's page, where a line the files back stands too when its row is on another page."""
    st = ln['status']
    if st in TEXT_STATUSES:
        return True
    if len(ln['text']) >= PROSE_MIN:
        return False
    if st == 'described':
        # its own rows only: "pulls cards out of a 2 deck stack" was held back by a 2 in another ability's row
        own = set(ln.get('changes', []))
        return not told_by_rows(ln['text'], [c for ch in changes_of.values() for c in ch if c.get('key') in own])
    # "Walker bounty reduced from 4000 to 3500" is a field of the objectives' bounties: its row is on Souls & economy
    here = any(':'.join(ck.split(':', 2)[:2]) in key_set for ck in ln.get('changes', []))
    return unit and st in ('documented', 'rounded', 'mismatch') and not here
