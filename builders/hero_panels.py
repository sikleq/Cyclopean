"""The Hero Stats columns of the files' numbers no other column holds (pipeline/hero_panels.advanced), each named by the
game's StatDesc word or by its own field read as words."""
from __future__ import annotations

from functools import lru_cache
import re

from .common import load_json


@lru_cache(maxsize=1)
def _labels() -> dict:
    return load_json('tables/heroes.json').get('panel_labels') or {}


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
