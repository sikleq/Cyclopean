"""Add human-readable fields to build records (in place).

History records are raw diffs. This pass adds, using the localization and
hero data OF THAT SAME BUILD:
  entity: name, kind, owner, owner_name
  change: label, old_s, new_s, dir, pct, grad
so the site builder never needs the tracker clone (CI builds from data/).

    python -m pipeline.enrich [--all]
"""
from __future__ import annotations

import argparse
import re

from . import cache, flags, jsonio, loc, semantics, tracker
from .classify import (ability_kind, category, decor_entity, hero_bound_abilities, shared_abilities,
                       unit_bound_abilities, unit_kind)
from .diff import VALUELESS_CATS
from .flatten import _id_case
from .history import OUT as BUILDS
from .history import reindex

ENRICH_VERSION = 51       # 50: what a percent gains is percent, projectile flags in words; 49: % and s on 135 rows the notes give one, game words; 48: Sticky Bomb's fuse; 44: penalties, waits and camps by Valve's words; 45: a channel that is the effect itself (semantics.TURNED); 43: a side for times until an effect, Street Brawl units, a renamed target bit; 42: a side for recoil / spread spans, pickups, objective souls, a resist under a threshold; 41: a ranked season's fields named (semantics.RANKED_FIELDS), no seconds; 40: a scaling T1-T3 bonus keyed by its property alone says so (scale_parts), a modifier's attributes are "<name> effect", "Gold" reads Souls, ping targets / shop filters / a trooper's boss-weapon key not gameplay; 39: Street Brawl ability values balance + their base, a light melee's attack and an exponent ("Power") no visual / length; 38: a notification's attributes sideless; 37: a target set compared bit by bit; 36: a trooper's resist vs one foe in %; 35: capped / modifier / killer-plane / sub-field speeds m/s, a growing value in its field's unit; 34: Spawn On Ground / a buff's value type technical; 33: looks / sounds / engine tuning out of gameplay, boss-tier and "Pct" labels, helpers UP / DOWN; 32: corrupted bonuses: tooltip token, m/s speeds, enemy-slow sign; 31: qualifier-only loc text is no label, a hero's signed base stat % with its sign; 30: modifier states a mechanic, flag rows (pipeline.flags), polarity rules, container words; 29: shared abilities ownerless, label_src / sign, enemy slows, -1 not metres; 28: game words, time "s", "Nm" speeds m/s; 27: id map keys as words; 26: typed fields without m_ named; 25: tier speeds m/s; 24: modifier values; 23: shares %


def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r'^\s*([-+]?\d*\.?\d+)\s*[a-z%]*\s*$', str(v), re.I)
    return float(m.group(1)) if m else None


def _display(v, meters):
    return semantics.display_raw(v, meters)


def drawbacks(data: dict | None) -> set[str]:
    """Properties the game marks as the holder's downside (m_bIsNegativeAttribute: drawn red)."""
    props = (data or {}).get('m_mapAbilityProperties') or {}
    return {p for p, d in props.items()
            if isinstance(d, dict) and str(d.get('m_bIsNegativeAttribute')).lower() in ('true', '1')}


def loc_tokens_of(data: dict | None) -> dict[str, str]:
    """{property: m_strLocTokenOverride} — the name the tooltip text and label use."""
    props = (data or {}).get('m_mapAbilityProperties') or {}
    return {p: str(d['m_strLocTokenOverride']) for p, d in props.items()
            if isinstance(d, dict) and d.get('m_strLocTokenOverride')}


def negative_props(data: dict | None) -> set[str]:
    """Properties whose base value is below zero: debuffs written as negatives (-50 dash slow)."""
    props = (data or {}).get('m_mapAbilityProperties') or {}
    out = set()
    for p, d in props.items():
        v = _num(d.get('m_strValue')) if isinstance(d, dict) else None
        if v is not None and v < 0:
            out.add(p)
    return out


_SB_VALUE = re.compile(r'^m_mapAbilityProperties\.([^.]+)\.(m_strStreetBrawlValue'
                       r'|m_subclassScaleFunction\.m_flStreetBrawlStatScale)$')


def street_brawl_base(data: dict | None, path: str) -> float | None:
    """An ability property's Street Brawl value replaces its value in that mode: the value it replaces, from the
    same build (Threadsap's Debuff Duration 22 for the mode's 14: "lasts 35% less"). The mode's own coefficient
    replaces the property's m_flStatScale (Graves' Ghoul health "+8 per boon" to the mode's "+6", 2026-12-19).
    Read from the build the change is in: a mode value that went leaves the mode on this normal value."""
    m = _SB_VALUE.match(path)
    if not m:
        return None
    prop = ((data or {}).get('m_mapAbilityProperties') or {}).get(m.group(1))
    if not isinstance(prop, dict):
        return None
    if m.group(2) == 'm_strStreetBrawlValue':
        v = prop.get('m_strValue')
        if _num(v) is not None and re.search(r'\dm\s*$', str(v)):
            return str(v).strip()       # "9.5m" stays metres: a bare 9.5 read as engine units was 0.24m
        return _num(v)
    sf = prop.get('m_subclassScaleFunction')
    return _num(sf.get('m_flStatScale')) if isinstance(sf, dict) else None


# the bonus itself — not its sibling fields (the upgrade type, the property name: plumbing rows)
_TIER_KEY = re.compile(r'^m_vecAbilityUpgrades\[(\d+)\]\.m_vecPropertyUpgrades\{([^}|]+)\}\.m_strBonus$')
SCALE_TYPES = ('EAddToScale', 'EMultiplyScale')


def tier_scaling(data: dict | None, path: str) -> list[str] | None:
    """[m_eUpgradeType, m_eScaleStatFilter] of a T1-T3 bonus keyed by its property alone that is a scaling bonus:
    flatten keys a tier's bonus by its property name, and adds the upgrade type only to tell two of one property
    apart, so Strix Salvo's T3 "+0.35 Damage (spirit scaling)" was "T3: Damage 0.225 → 0.35" (review 2026-10-17,
    round 4). None for another path or a flat bonus."""
    m = _TIER_KEY.match(path)
    ups = (data or {}).get('m_vecAbilityUpgrades') if m else None
    i = int(m.group(1)) if m else 0
    if not isinstance(ups, list) or i >= len(ups) or not isinstance(ups[i], dict):
        return None
    same = [u for u in map(_id_case, ups[i].get('m_vecPropertyUpgrades') or ())
            if isinstance(u, dict) and u.get('m_strPropertyName') == m.group(2)]
    # two bonuses to one property are keyed apart (flatten: "ImpactDamage" flat, "ImpactDamage|EAddToScale|…" the
    # scaling): the bare key is then the flat one
    if len(same) != 1 or same[0].get('m_eUpgradeType') not in SCALE_TYPES:
        return None
    return [str(same[0]['m_eUpgradeType']), str(same[0].get('m_eScaleStatFilter') or '')]


def enrich_record(rec: dict) -> dict:
    commit = rec['commit']
    tok = loc.tokens(commit)
    heroes = cache.vdata(commit, tracker.SCRIPTS + 'heroes.vdata')
    abilities = cache.vdata(commit, tracker.SCRIPTS + 'abilities.vdata')
    units = cache.vdata(commit, tracker.SCRIPTS + 'npc_units.vdata')
    prev_abilities = None
    owners = hero_bound_abilities(heroes, abilities)
    shared = shared_abilities(heroes)
    npc_bound = unit_bound_abilities(units, owners, shared)
    for e in rec['entities']:
        f, eid = e['file'], e['id']
        if f == 'heroes.vdata':
            e['kind'] = 'hero'
            e['name'] = loc.plain(loc.hero_name(tok, eid)) if eid != '@shared' else 'All heroes'
        elif f == 'abilities.vdata':
            data = abilities.get(eid)
            if data is None:   # removed entity: classify from the previous build
                if prev_abilities is None:
                    prev_abilities = cache.vdata(rec['prev_commit'], tracker.SCRIPTS + 'abilities.vdata')
                data = prev_abilities.get(eid, {})
            e['kind'] = ability_kind(eid, data, owners, shared) if eid != '@shared' else 'shared'
            e['name'] = (loc.plain(loc.entity_name(tok, eid, owners.get(eid))) if eid != '@shared'
                         else 'Many abilities & items')
        elif f == 'npc_units.vdata':
            data = units.get(eid, {})
            e['kind'] = unit_kind(eid, data) if eid != '@shared' else 'shared'
            e['name'] = loc.unit_name(tok, eid, data) if eid != '@shared' else 'Many units'
        else:
            e['kind'] = 'modifier' if f == 'modifiers.vdata' else 'global'
            e['name'] = eid if eid != '@shared' else f'Many entries ({f})'
        if eid in owners:
            e['owner'] = owners[eid]
            e['owner_name'] = loc.plain(loc.hero_name(tok, owners[eid]))
        downsides = drawbacks(data) if f == 'abilities.vdata' and eid != '@shared' else set()
        below_zero = negative_props(data) if f == 'abilities.vdata' and eid != '@shared' else set()
        tokens = loc_tokens_of(data) if f == 'abilities.vdata' and eid != '@shared' else {}
        # an NPC's ability (Walker's Stomp) moves like its unit: UP / DOWN, not a player's BUFF / NERF
        side = 'unit' if f == 'abilities.vdata' and eid in npc_bound or eid.startswith('citadel_neutral_') else e['kind']
        for c in e['changes']:
            # classification rules evolve: re-derive the category, but never move a
            # change whose values were dropped (cosmetic) into a category that shows values
            has_vals = 'old' in c or 'new' in c
            cat = category(c['path'], c.get('old'), c.get('new'))
            if f in ('misc.vdata', 'generic_data.vdata') and decor_entity(eid) and cat not in VALUELESS_CATS:
                cat = 'visual'              # scenery and presentation entries (classify.decor_entity)
            if has_vals or cat in VALUELESS_CATS:
                c['cat'] = cat
            # what the property's coefficient multiplies (boons, melee damage…): kept on the change so
            # match.window_changes labels it the same way (140 rows all said "spirit scaling")
            scaled = (semantics.scale_stat(data, semantics.property_name(c['path']))
                      if f == 'abilities.vdata' and eid != '@shared' and 'Scale' in c['path'] else None)
            if scaled is None and c.get('op') == 'remove' and f == 'abilities.vdata' and c['path'].endswith('.m_flStatScale'):
                # a coefficient that went is read where it still was: the build before
                if prev_abilities is None:
                    prev_abilities = cache.vdata(rec['prev_commit'], tracker.SCRIPTS + 'abilities.vdata')
                scaled = semantics.scale_stat(prev_abilities.get(eid), semantics.property_name(c['path']))
            if scaled and scaled != 'ETechPower':
                c['scaled_by'] = scaled
            token = tokens.get(semantics.property_name(c['path'])) if tokens else None
            if token:
                c['loc_token'] = token          # the tooltip's own name for the property
            base = street_brawl_base(data, c['path']) if f == 'abilities.vdata' and eid != '@shared' else None
            c.pop('base', None)
            if base is not None:
                c['base'] = base                # the value the mode's number replaces (match: "lasts 35% less")
            c.pop('scale_parts', None)
            parts = tier_scaling(data, c['path']) if f == 'abilities.vdata' and eid != '@shared' else None
            if parts is None and c.get('op') == 'remove' and f == 'abilities.vdata' and _TIER_KEY.match(c['path']):
                # a bonus that went is read where it still was: the build before
                if prev_abilities is None:
                    prev_abilities = cache.vdata(rec['prev_commit'], tracker.SCRIPTS + 'abilities.vdata')
                parts = tier_scaling(prev_abilities.get(eid), c['path'])
            if parts:
                c['scale_parts'] = parts        # a scaling T1-T3 bonus its path does not name (labels, match)
            d = semantics.describe(c['path'], tok, eid, e['kind'], c.get('scaled_by'), token, c.get('scale_parts'))
            # this build's own words; pipeline.labels picks one label / unit / sign per field from them
            for k in ('label_src', 'unit', 'sign'):
                c.pop(k, None)              # a re-enriched record keeps nothing of an older pass
            c['label'] = d['label']
            if d.get('src') == 'fallback':
                c['label_src'] = 'fallback'     # the field's name, not a label the game had
            if d.get('unit'):
                c['unit'] = d['unit']
            if d.get('sign') is not None:
                c['sign'] = d['sign']
            minus = d.get('sign') == '-'
            if minus and d.get('src') == 'loc':
                c['label'] = semantics.enemy_label(d['label'], semantics.property_name(c['path']))
            if 'old' in c or 'new' in c:
                shown = semantics.M_SPEED if d.get('speed_m') and not d['meters'] else d['meters']
                c['old_s'] = semantics.show(c.get('old'), shown, d.get('unit', ''), d.get('invert', False), minus)
                c['new_s'] = semantics.show(c.get('new'), shown, d.get('unit', ''), d.get('invert', False), minus)
                # the property itself, not a T1-T3 bonus to it (a bigger bonus there shrinks the downside)
                worse = c['path'].startswith('m_mapAbilityProperties.') and semantics.property_name(c['path']) in downsides
                if worse:
                    c['drawback'] = True        # match.change_json re-judges the window total with it
                # a T1-T3 / Enhanced bonus to a property whose value is negative (a debuff)
                neg = '.m_vecPropertyUpgrades' in c['path'] and semantics.property_name(c['path']) in below_zero
                if neg:
                    c['neg_base'] = True
                dirn, pct = semantics.direction(c['path'], _num(c.get('old')), _num(c.get('new')), side, worse, neg)
                if c.get('op') == 'change' and side not in semantics.SHARED_KINDS:
                    dirn = semantics.span_direction(c['path'], c.get('old'), c.get('new')) or dirn
                c.pop('flag', None)
                if flags.is_flag_field(c['path']):
                    c['flag'] = True            # a bit set / enum a player plays with (pipeline.flags)
                    if side not in semantics.SHARED_KINDS:
                        dirn = flags.direction(c['path'], c.get('old'), c.get('new')) or dirn
                c['dir'] = dirn = semantics.turned(eid, c['path'], dirn)
                c['pct'] = None if pct is None else round(pct, 1)
                c['grad'] = semantics.gradient(pct)
                if semantics.reencoded(c.get('old'), c.get('new'), c['path']):
                    c['same'] = True            # the same value written another way: cards.is_noop drops it
    rec['enriched'] = ENRICH_VERSION
    return rec


def run(all_records: bool = False) -> None:
    n = 0
    for p in sorted(BUILDS.glob('*_*.json.gz')):
        rec = jsonio.load(p)
        if not all_records and rec.get('enriched') == ENRICH_VERSION:
            continue
        if not rec['entities']:
            rec['enriched'] = ENRICH_VERSION
        else:
            enrich_record(rec)
        jsonio.dump(p, rec)
        n += 1
    reindex()
    print(f'enriched {n} build records')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true')
    run(ap.parse_args().all)
