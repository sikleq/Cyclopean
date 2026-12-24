"""Which of the site's sentences still stand on proof (owner 2026-12-24).

The proof is a fact of the mechanics base, kept elsewhere. data/mechanics.json is its public list: per fact, whether it
still holds on the base's build and a print of its wording, nothing else. data/overrides/mechanics_seen.json holds the
print each fact had when the sentence was checked against it. A sentence whose fact went stale, was rewritten or is gone
is not shown until someone reads the fact again (tools/import_mechanics.py --accept). Numbers the site computes by a
fact (FORMULAS) stay and are only named in the build log."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data'
LIST, SEEN = DATA / 'mechanics.json', DATA / 'overrides' / 'mechanics_seen.json'
OK, STALE = 'ok', 'stale'
_FACT = re.compile(r'[a-z_]+ F\d+')
_PRINT = re.compile(r'[0-9a-f]{12}')

# what the site counts by a fact: the place in the code and its facts
FORMULAS = {
    'pipeline/hero_table.py full_spin_cycle': 'weapon_damage F53',
    'pipeline/hero_table.py bullets_per_sec': 'weapon_damage F52 F56',
    'pipeline/hero_table.py headshot': 'crit_headshot F8 F14 F28 F33',
    'pipeline/hero_table.py spirit_growth': 'spirit_scaling F35',
    'builders/tables_pages.py spirit growth of shots per second': 'spirit_scaling F54 F55',
    'builders/tables_pages.py heavy melee per boon': 'melee_parry F5',
}


def refs(text: str) -> list[str]:
    """'weapon_damage F3 F39; melee_parry F5' -> ['weapon_damage F3', 'weapon_damage F39', 'melee_parry F5']."""
    out = []
    for part in filter(None, (p.split() for p in text.split(';'))):
        topic, ids = part[0], part[1:]
        if not ids or not all(_FACT.fullmatch(f'{topic} {i}') for i in ids):
            raise ValueError(f'not a list of facts: {text!r}')
        out += [f'{topic} {i}' for i in ids]
    return out


def checked_list(data: dict) -> dict:
    """The list as it came, or an error: an empty one would take every sentence off, one with more in it than names,
    states and prints must not get into a public repository."""
    facts = data.get('facts')
    if set(data) != {'build', 'facts'} or not str(data['build']).isdigit() or not isinstance(facts, dict) or not facts:
        raise ValueError('mechanics list: a build and its facts, nothing else')
    for ref, row in facts.items():
        if not (_FACT.fullmatch(ref) and isinstance(row, list) and len(row) == 2 and row[0] in (OK, STALE)
                and isinstance(row[1], str) and _PRINT.fullmatch(row[1])):
            raise ValueError(f'mechanics list: {ref!r}: {row!r}')
    return data


def why_not(ref: str, listed: dict, seen: dict) -> str:
    """'' when the fact holds and says what it said when the site's words were checked against it."""
    if ref not in listed:
        return 'is not in the base'
    state, now = listed[ref]
    if state != OK:
        return 'went stale'
    if ref not in seen:
        return 'was never checked against the words here'
    return '' if seen[ref] == now else 'was rewritten'


@lru_cache(maxsize=1)
def _lists() -> tuple[dict, dict]:
    return (checked_list(json.loads(LIST.read_text(encoding='utf-8')))['facts'],
            json.loads(SEEN.read_text(encoding='utf-8'))['facts'])


@lru_cache(maxsize=None)
def holds(facts: str, what: str) -> bool:
    """Whether every fact holds; what does not is said once in the build log. No facts named = nothing to doubt."""
    bad = [f'{r} {why}' for r in refs(facts) if (why := why_not(r, *_lists()))]
    if bad:
        print(f'WARN: mechanics: {what}: {"; ".join(bad)}')
    return not bad


def used() -> dict[str, list[str]]:
    """{fact: where the site stands on it}."""
    from .stat_heads import HEADS
    from .value_notes import load
    out: dict[str, list[str]] = {}
    places = [(f'Hero Stats {k}', h.facts) for k, h in HEADS.items()]
    places += [(f'value note {o} {k}', n['facts']) for (o, k), n in load().items()]
    for where, facts in [*places, *FORMULAS.items()]:
        for r in refs(facts):
            out.setdefault(r, []).append(where)
    return out


def check_formulas() -> None:
    """Said in the build log: a number counted by a fact that no longer holds."""
    for where, facts in FORMULAS.items():
        holds(facts, where)
