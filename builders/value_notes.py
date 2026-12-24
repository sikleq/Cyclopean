"""The icon beside a value whose number in the files is not what the game does with it (owner 2026-12-22): the
Guardian's 50.8 m range (it fights heroes to 25.4 m), the Walker's unused melee damage. The number stays the file's;
data/overrides/value_notes.json holds the words and the proof. Unit Stats, a unit's page, Game rules and a system's
"now" block draw it alike."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import mechanics
from .common import esc

OVERRIDE = Path(__file__).resolve().parent.parent / 'data' / 'overrides' / 'value_notes.json'
CONVAR = 'convar'           # `of` of a console variable's note: its `key` is the variable's name
MARKS = ('info', 'off')
UNREAD = 'unread'           # the value's class when the game does not use it: a dimmed number
_FIELDS = ('of', 'key', 'value', 'mark', 'text', 'facts', 'proof')


def load(path: Path = OVERRIDE) -> dict[tuple[str, str], dict]:
    """{(unit id or 'convar', column key or variable): note}; a note without one of its fields is an error."""
    out = {}
    for n in json.loads(path.read_text(encoding='utf-8'))['notes']:
        missing = [k for k in _FIELDS if n.get(k) in (None, '', [])]
        if missing or n['mark'] not in MARKS:
            raise ValueError(f'{path.name}: a note lacks {", ".join(missing) or "a known mark"}: {n}')
        for owner in n['of']:
            out[(owner, n['key'])] = n
    return out


_notes = lru_cache(maxsize=1)(load)


@lru_cache(maxsize=None)
def _warn(owner: str, key: str, was, now) -> None:
    print(f'WARN: value_notes: {owner} {key} is {now}, its note was proved at {was}: no icon until it is read again')


def note_of(owner: str, key: str, value) -> dict | None:
    """The value's note; None when it has none, its number moved since the proof or the fact behind it no longer holds
    (said once in the build log)."""
    n = _notes().get((owner, key))
    if n is None or value is None:
        return None
    try:
        same = abs(float(value) - float(n['value'])) < 0.005
    except (TypeError, ValueError):
        same = False
    if not same:
        _warn(owner, key, n['value'], value)
        return None
    return n if mechanics.holds(n['facts'], f'value note {owner} {key}') else None


def note_parts(owner: str, key: str, value) -> tuple[str, str]:
    """(class for the value's cell, the icon's HTML), both '' without a note."""
    n = note_of(owner, key, value)
    if n is None:
        return '', ''
    text = esc(n['text'])
    return (UNREAD if n['mark'] == 'off' else '',
            f'<span class="val-note {n["mark"]}" role="img" aria-label="{text}" data-tooltip="{text}"></span>')
