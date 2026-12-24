"""Matching rules learned from the audit of 'hidden' changes.

tests/fixtures/audit_verdicts.jsonl holds ~1000 judged changes; each rule
here closes one recurring miss (see docs/matching.md).
Score the effect with `python tools/audit_score.py`.
"""
from __future__ import annotations

import re

# ---- 4. words the notes use for units / objectives / rules that have internal ids ----
# note word -> [(file, entity id)]
ALIASES: dict[str, list[tuple[str, str]]] = {}


def _alias(words: tuple[str, ...], keys: list[tuple[str, str]]) -> None:
    for w in words:
        ALIASES[w] = keys


_alias(('guardian', 'guardians'), [('npc_units.vdata', 'npc_boss_tier1'), ('npc_units.vdata', 'alt_npc_boss_tier1'),
                                    ('generic_data.vdata', 'm_ObjectiveParams')])
_alias(('walker', 'walkers'), [('npc_units.vdata', 'npc_boss_tier2'), ('npc_units.vdata', 'alt_npc_boss_tier2'),
                                ('npc_units.vdata', 'npc_boss_tier2_weak'), ('npc_units.vdata', 'alt_npc_boss_tier2_weak'),
                                ('generic_data.vdata', 'm_ObjectiveParams'),
                                ('abilities.vdata', 'citadel_ability_tier2boss_stomp'),
                                ('abilities.vdata', 'citadel_ability_tier2boss_laser_beam'),
                                ('abilities.vdata', 'citadel_ability_tier2boss_rocket_barrage')])
_alias(('patron', 'patrons'), [('npc_units.vdata', 'npc_boss_tier3'), ('npc_units.vdata', 'alt_npc_boss_tier3')])
_alias(('base guardian', 'base guardians'), [('npc_units.vdata', 'npc_barrack_boss'),
                                              ('npc_units.vdata', 'npc_barrack_boss_amber'),
                                              ('npc_units.vdata', 'npc_barrack_boss_sapphire')])
_alias(('shrine', 'shrines'), [('npc_units.vdata', 'destroyable_building'), ('generic_data.vdata', 'm_ObjectiveParams')])
# … and the Rejuvenator it drops ("Mid-Boss: Rejuvenator crystal drop time increased from 6s to 7.5s", 2026-10-30)
_alias(('mid boss', 'midboss', 'mid-boss'), [('npc_units.vdata', 'npc_super_neutral'),
                                             ('generic_data.vdata', 'm_RejuvParams')])
# the vault is a unit, its spawn timers live on the camp ("Sinner's Sacrifice spawn/respawn time 8/4 -> 10/5")
_alias(("sinner's sacrifice", 'sinners sacrifice', 'sinner sacrifice', 'vault', 'vaults'),
       [('npc_units.vdata', 'neutral_sinners_sacrifice'), ('npc_units.vdata', 'neutral_vault'),
        ('misc.vdata', 'neutral_camp_vaults')])
_alias(('trooper', 'troopers'), [('npc_units.vdata', 'trooper_normal'), ('npc_units.vdata', 'trooper_medic'),
                                  ('npc_units.vdata', 'trooper_melee')])
# … and the aura that claims it ("Mid Boss Rejuv claim time reduced from 2.5s to 1.5s" is its Pickup Timer)
_alias(('rejuvenator', 'rejuv'), [('generic_data.vdata', 'm_RejuvParams'), ('misc.vdata', 'citadel_item_pickup_rejuv'),
                                  ('npc_units.vdata', 'citadel_item_pickup_rejuv'),
                                  ('modifiers.vdata', 'modifier_rejuv_pickup_aura'),
                                  ('modifiers.vdata', 'modifier_rejuv_pickup_punchable')])
_alias(('soul urn', 'urn'), [('generic_data.vdata', 'm_IdolParams'), ('abilities.vdata', 'ability_golden_idol'),
                              ('misc.vdata', 'citadel_idol_cashin'), ('misc.vdata', 'citadel_item_pickup_idol'),
                              ('misc.vdata', 'xp_orb_idol_dropoff')])
_alias(('neutral', 'neutrals', 'camps', 'jungle'), [('npc_units.vdata', 'neutral_trooper_weak'),
                                                    ('npc_units.vdata', 'neutral_trooper_normal'),
                                                    ('npc_units.vdata', 'neutral_trooper_strong'),
                                                    ('misc.vdata', 'neutral_camp_weak'),
                                                    ('misc.vdata', 'neutral_camp_medium'),
                                                    ('misc.vdata', 'neutral_camp_strong')])
# the statue's bonuses, and the containers that hold its timers ("Golden Statues bonuses upgrade time
# changed from 15 min to 10 min" is Match Time For Level2 Pickups on the item container)
_alias(('golden statue', 'golden statues', 'statue', 'statues'),
       [('misc.vdata', f'{kind}_permanent_pickup{lv}') for kind in ('hp', 'cd', 'ammo', 'bulletresist', 'techresist',
                                                                    'spirit', 'weapon', 'firerate', 'movespeed')
        for lv in ('', '_lv2', '_lv3')]
       + [('misc.vdata', 'citadel_breakable_item_container'), ('misc.vdata', 'citadel_breakable_prop_drop_powerups')])
# things on the ground (2026-11-26: "Soul orb and healing orbs … 7% reduced pickup range", "Floating health snacks
# pickup range increased from 3m to 3.5m"); the medic trooper drops the healing orb, one per team
_alias(('soul orb', 'soul orbs'), [('misc.vdata', 'dropped_soul_orb')])
_alias(('healing orb', 'healing orbs'), [('misc.vdata', 'medic_trooper_aoe_health_pickup_amber'),
                                         ('misc.vdata', 'medic_trooper_aoe_health_pickup_sapphire')])
_alias(('health snack', 'health snacks'), [('misc.vdata', 'citadel_pickup_health_float_in_world'),
                                           ('misc.vdata', 'citadel_pickup_floating_health')])
# the Unstable Rift event is the King of the Hill mode's parameters ("trailing bonuses … 20% net worth deficit")
_alias(('unstable rift', 'rift'), [('generic_data.vdata', 'm_KothParams')])
_alias(('dash', 'dashes'), [('abilities.vdata', 'citadel_ability_dash')])
_alias(('jump', 'dash jump'), [('abilities.vdata', 'citadel_ability_jump')])
_alias(('slide', 'sliding'), [('abilities.vdata', 'citadel_ability_slide')])
_alias(('melee', 'parry'), [('abilities.vdata', 'citadel_ability_melee_parry')])


def alias_keys(text: str, longer: tuple[str, ...] = ()) -> set[str]:
    """Entities a line names by a common word ('walkers'). `longer`: names the line uses that contain
    such a word ("veil walker") — then the word is part of that name, not an alias."""
    low = text.lower()
    out = set()
    for word, keys in ALIASES.items():
        # a word INSIDE a longer name is not the alias; the alias that IS the name stays ("Base Guardian
        # Health increased by 20%" lost both and matched every +20% field of the patch, 2026-10-02)
        if re.search(rf'\b{re.escape(word)}\b', low) and not any(word in n and word != n for n in longer):
            out |= {f'{f}:{i}' for f, i in keys} | {f'{f}:{i}_herotest' for f, i in keys}
    return out


# ---- an entity that came or went, named by a line of its window ----
# "Haunts (new neutral camps): Specimen, Gutter Ghouls, Barrel Mimics…" names the camps, not "Barrel Mimic II":
# a tier numeral is dropped and the last word may be plural (hidden-story review 2026-10-05: ~40 camp events of
# City Never Sleeps carried the eye). Entries the files give no name, or that the notes call otherwise, by key:
EVENT_ALIASES: dict[str, tuple[str, ...]] = {
    'misc.vdata:citadel_breakable_prop_tough_crate': ('tough crate',),        # "Tough Crates: … require a Heavy Melee"
    'misc.vdata:citadel_breakable_bell_chinatown': ('bell tower', 'chinatown bell'),   # "Bell Tower: Ascend …"
}
# … and by name without the tier: the notes' word for a family ("Shrooms" is the Slum Shroom)
EVENT_NAME_ALIASES: dict[str, tuple[str, ...]] = {
    'slum shroom': ('shroom',),
}
_TIER_NUMERAL = re.compile(r'\s+(?:i{1,3}|iv|v)$', re.I)
EVENT_NAME_MIN = 4


def event_phrases(key: str, name: str | None) -> list[str]:
    """What a line may call an entity that came or went: its name without a tier numeral (and without "The"),
    the aliases of its key and of that name."""
    out: list[str] = list(EVENT_ALIASES.get(key, ()))
    eid = key.split(':', 1)[1] if ':' in key else key
    if name and name != eid:
        base = _TIER_NUMERAL.sub('', name.strip().lower())
        for n in {base, base[4:] if base.startswith('the ') else base}:
            if len(n) >= EVENT_NAME_MIN:
                out.append(n)
        out += EVENT_NAME_ALIASES.get(base, ())
    return list(dict.fromkeys(out))


def names_event(text: str, phrases: list[str]) -> bool:
    """A line names the entity: one of its phrases as whole words, the last word singular or plural
    ("Barrel Mimics" names Barrel Mimic I-III; "Overseer" is not in that line, so the Overseer stays hidden)."""
    low = text.lower()
    for ph in phrases:
        ws = ph.split()
        pat = r'\b' + r'\s+'.join(re.escape(w) for w in ws) + r'(?:s|es)?\b'
        if re.search(pat, low):
            return True
    return False


def name_variants(name: str) -> set[str]:
    """'The Doorman' / 'Doorman', 'Mo & Krill' / 'Mo and Krill'."""
    n = name.strip().lower()
    out = {n, n.replace('&', 'and'), n.replace(' and ', ' & ')}
    if n.startswith('the '):
        out.add(n[4:])
    return {x for x in out if x}


# ---- 5. label synonyms: words the notes use for a property ----
LABEL_SYNONYMS = {
    # a projectile's "collision size" / "hitbox" is its radius (Serrated Knives -10% tied with its velocity)
    'resist': {'armor', 'resistance'}, 'armor': {'resist'},
    'radius': {'range', 'aoe', 'area', 'size', 'collision', 'hitbox'}, 'health': {'hp'},
    # a passive item's cooldown is its "chargeup time" in the notes (Mystic Burst, Tankbuster, Quicksilver
    # Reload 2025-05-19: "Chargeup time increased from 8s to 12s" left the cooldown hidden)
    'range': {'radius'}, 'multiplier': {'range'}, 'chargeup': {'cooldown'}, 'cooldown': {'cd', 'chargeup'},
    'shock': {'chain'}, 'lifesteal': {'heal', 'healing'}, 'heal': {'healing', 'lifesteal'},
    'duration': {'time'}, 'charges': {'charge'}, 'barrier': {'shield'}, 'speed': {'velocity'},
    'velocity': {'speed'}, 'souls': {'bounty', 'gold'}, 'gold': {'souls', 'bounty'},
    # the notes' "objectives" are the bosses a damage scale names ("Vexing Bolt - Now does half damage to objectives"
    # is its Boss Damage Scale 100% → 50%, review 2026-10-17)
    'boss': {'objective', 'objectives'},
    # damage per second is damage: "Haunts HP and Damage output increased by 10%" is their Beam DPS 25 → 27.5 too
    # (2026-10-30)
    'dps': {'damage'},
}


# a stat's growth is how much it gains per boon / per minute / with spirit: "Bullet damage growth",
# "Health growth". A phrase, not the word "boon" ("Level 21: gives a boon" grows nothing)
GROWTH_LABEL = re.compile(r'per (boon|minute)|\((boon|spirit) scaling\)|growth', re.I)


def stem(w: str) -> str:
    """The plural cut match.words applies ('radius' -> 'radiu', 'charges' -> 'charge')."""
    return w[:-1] if len(w) > 4 and w.endswith('s') and not w.endswith('ss') else w


# the words of the aliases ("guardian", "urn", "neutral"…): a line's subject, never the property it names
ALIAS_WORDS = {stem(w) for phrase in ALIASES for w in re.findall(r'[a-z]{3,}', phrase)} - {
    'dash', 'dashe', 'jump', 'slide', 'sliding', 'melee', 'parry', 'base'}     # these name a property too


def stemmed_synonyms(table: dict[str, set[str]]) -> dict[str, set[str]]:
    """Keys and words as match.words writes them: 'radius' and 'souls' never fired until 2026-10-02."""
    out: dict[str, set[str]] = {}
    for k, vs in table.items():
        out.setdefault(stem(k), set()).update(stem(v) for v in vs)
    return out


_LABEL_SYNONYMS = stemmed_synonyms(LABEL_SYNONYMS)


def expand_label_words(ws: set[str]) -> set[str]:
    out = set(ws)
    for w in ws:
        out |= _LABEL_SYNONYMS.get(w, set())
    return out


# ---- 1. global lines: "All ultimates' cooldowns increased by 15%" ----
GROUND_DASH = re.compile(r'GroundDash|EnemyDashSlow', re.I)
_GUN_DAMAGE = r'\b(gun|weapon|bullet) (base )?damage\b'
_NEUTRAL_SOULS = re.compile(r'^\W*(all )?neutral(s|\s+creeps?)?\b(?!.*\b(small|medium|large|easy|hard)\b).*\b(bounty|souls?)\b')
PROP_FAMILIES: tuple[tuple[re.Pattern, re.Pattern, bool], ...] = (
    # (line pattern, field path pattern, needs "all/global/every")
    (re.compile(r'dash slows?|ground dash'), GROUND_DASH, True),
    (re.compile(r'\bslows?\b'), re.compile(r'Slow|MoveSpeed(Reduction|Penalty)', re.I), True),
    (re.compile(r'health per boon|hp per boon'), re.compile(r'BASE_HEALTH_FROM_LEVEL'), False),
    # "Base gun damage and gun damage growth increased by 10%" is global without saying "all"
    (re.compile(_GUN_DAMAGE), re.compile(r'm_flBulletDamage|BULLET_DAMAGE_FROM_LEVEL'), False),
    (re.compile(r'\b(spirit|ability|ap) (base |bonus )?damage\b'), re.compile(r'Damage|DPS|LifeDrainPerSecond|DotHealthPercent', re.I), True),
    (re.compile(r'\bammo\b'), re.compile(r'm_iClipSize$'), True),
    (re.compile(r'\breload time\b'), re.compile(r'm_reloadDuration$'), True),
    # "Neutrals soul values reduced by 15%" took three camps of ten (audit 2026-12-24); a size names its own camps
    (_NEUTRAL_SOULS, re.compile(r'^m_flGoldReward$|^m_nMaxHealth$|^m_iSpawnIntervalInSeconds$'), False),
    (re.compile(r'\bcooldowns?\b'), re.compile(r'Cooldown(?!BetweenCharge)|ChargeUpTime', re.I), True),
    (re.compile(r'\bdurations?\b'), re.compile(r'Duration', re.I), True),
    (re.compile(r'investment'), re.compile(r'm_MapModCostBonuses'), False),
    (re.compile(r'\b(boon|level)s? at\b|\bextra (boon|level)\b|\blevels? (at|to)\b'), re.compile(r'm_mapLevelInfo'), False),
    (re.compile(r'\bbount(y|ies)\b'), re.compile(r'^(?!m_mapLevelInfo).*(?:Gold|Bounty|Reward|Souls)', re.I), True),
    (re.compile(r'respawn'), re.compile(r'spawn_time|Respawn', re.I), False),
)
# families whose words turn up in lines about something else: they cover a line with a number only
NUMBER_FAMILIES = {f[0] for f in PROP_FAMILIES if f[0].pattern in (_GUN_DAMAGE, 'respawn') or f[0] is _NEUTRAL_SOULS}
SCOPES: tuple[tuple[re.Pattern, object], ...] = (
    # scope(entity, change) -> bool; the first matching pattern wins.
    # "AP upgrades" are the ability-point tier upgrades (T1-T3), not shop items.
    (re.compile(r'\bap\b.{0,20}\bupgrades?\b|\babilit(y|ies) upgrades?\b|\btier upgrades?\b'),
     lambda e, c: 'm_vecAbilityUpgrades' in c.path),
    (_NEUTRAL_SOULS, lambda e, c: e.get('kind') == 'neutral' or c.eid.startswith('neutral_camp')),
    # "All ability and item cooldowns increased by 6% globally": both (it was the items alone)
    (re.compile(r'\babilit(y|ies) (and|&) items?\b|\bitems? (and|&) abilit(y|ies)\b'), lambda e, c: e.get('kind') in ('ability', 'item')),
    (re.compile(r'\bultimates?\b'), lambda e, c: e.get('ability_slot') == 'Signature_4'),
    (re.compile(r'\b(items?|upgrades?)\b'), lambda e, c: e.get('kind') == 'item'),
    (re.compile(r'\babilit(y|ies)\b'), lambda e, c: e.get('kind') in ('ability', 'ability_other')),
    # every hero's jump / dash / slide (kind 'shared' since 2026-10-04) is a hero thing too
    (re.compile(r'\bheroes\b'), lambda e, c: e.get('kind') in ('hero', 'ability', 'weapon', 'shared')),
)
_PCT = re.compile(r'(increased|reduced|decreased|lowered|raised|by)\D{0,12}?~?(\d+(?:\.\d+)?)\s*%', re.I)
# … and a line that starts with a whole class: "Ultimate cooldowns increased by 10%", "Ability base damage … by ~8%"
_GLOBAL = re.compile(r'\b(all|every|global(ly)?|across the board)\b|^\W*(ultimate cooldowns|ability base damage|base ammo)\b', re.I)
_PCT_OF_SOULS = re.compile(r'(?P<p>\d+(?:\.\d+)?)\s*%\s+(?P<w>less|more|fewer)\b', re.I)
# whole small numbers are rounded either way: "Base ammo increased by 5%" is 8 -> 9 and 30 -> 31
CLIP_UNIT = 2.0
_HEALTH_WORD = re.compile(r'\b(hp|health)\b')


_ROUNDING = re.compile(r'nearest (multiple of )?(\d+(?:\.\d+)?)', re.I)


def hero_of(c, cat: dict) -> str | None:
    """The hero a change belongs to: itself, or the owner of the ability / gun."""
    return c.eid if c.file == 'heroes.vdata' else (cat.get(f'{c.file}:{c.eid}') or {}).get('owner')


def ratio_ok(old, new, pct: float, sign: int, num, unit: float = 1.0, approx: bool = False) -> bool:
    o, n = num(old), num(new)
    if o in (None, 0) or n is None:
        return False
    r = abs(n) / abs(o)
    targets = [1 + pct / 100, 1 - pct / 100] if sign == 0 else [1 + sign * pct / 100]
    # "~20%" and rounded values: 3.5 points, or half a rounding unit ("nearest multiple of 5")
    if approx and abs(n) >= 10 and abs(n) % 5 == 0:
        unit = max(unit, 5.0)        # "by ~8%": 40 -> 35 is 36.8 rounded to a five
    tol = max(0.035, (unit / 2 + 0.01) / abs(o))
    return any(abs(r - t) <= tol for t in targets)


# "Reduced bullet damage growth by 10% for the following heroes: Bebop, Pocket, Vyper": these heroes and no other
_THESE_HEROES = re.compile(r'\bfor (?:the following heroes|these heroes)\s*:\s*(.+)$', re.I)


def listed_heroes(text: str, cat: dict) -> set[str] | None:
    """The ids of the heroes a line lists, None when it lists none. Audit 2026-12-24: of 2026-04-30's three lists each was
    on all six heroes, Apollo's raise under "Reduced … Bebop, Pocket, Vyper"."""
    m = _THESE_HEROES.search(text)
    if not m:
        return None
    said = {w.strip(' .').lower() for w in m.group(1).split(',')}
    return {e['id'] for e in cat.values() if e.get('kind') == 'hero' and str(e.get('name') or '').lower() in said} or None


# a shop investment line names its tree: "Vitality Investment bonus …" is no Weapon or Spirit step
_TREES = ((re.compile(r'\bvitality\b'), 'EItemSlotType_Armor'), (re.compile(r'\bspirit\b'), 'EItemSlotType_Tech'),
          (re.compile(r'\bweapon\b'), 'EItemSlotType_WeaponMod'))


def _investment(low: str, path: str) -> bool:
    slots = [slot for rx, slot in _TREES if rx.search(low)]
    return not slots or any(f'.{slot}{{' in path for slot in slots)


def global_line(text: str, changes: list, cat: dict, num) -> list | None:
    """Changes covered by a global line, or None when the line is not global."""
    low = text.lower()
    heroes = listed_heroes(text, cat)
    for line_re, path_re, needs_global in PROP_FAMILIES:
        if not line_re.search(low):
            continue
        if needs_global and not _GLOBAL.search(low):
            return None
        invest = 'investment' in low
        if invest and line_re.pattern != 'investment':
            continue          # "Weapon Investment Bonuses: Now grants an additional +20% Weapon Damage" is no gun's damage
        if line_re in NUMBER_FAMILIES and not _DIGIT.search(low):
            # respawn / gun damage words are everywhere: such a line needs a number ("Lowered volumes for
            # UI death notification sounds and respawn music" claimed every respawn field, P12 2026-10-02)
            continue
        scope = next((f for rx, f in SCOPES if rx.search(low)), None)
        m = _PCT.search(low)
        pct = float(m.group(2)) if m else None
        verb = m.group(1).lower() if m else ''
        sign = 1 if verb in ('increased', 'raised') else -1 if verb in ('reduced', 'decreased', 'lowered') else 0
        rm = _ROUNDING.search(low)
        unit = float(rm.group(2)) if rm else CLIP_UNIT if 'ClipSize' in path_re.pattern else 1.0
        less = _PCT_OF_SOULS.search(low) if m is None and line_re is _NEUTRAL_SOULS else None
        if less:
            pct, sign = float(less.group('p')), 1 if less.group('w') == 'more' else -1
        elif pct is None and line_re is _NEUTRAL_SOULS:
            continue
        not_growth = 'not growth' in low
        out = []
        for c in changes:
            if c.cat != 'balance' or not path_re.search(c.path) or not_growth and 'FROM_LEVEL' in c.path:
                continue
            if (c.path == 'm_nMaxHealth' and not _HEALTH_WORD.search(low)
                    or c.path == 'm_iSpawnIntervalInSeconds' and 'respawn' not in low):
                continue        # "Neutral respawn times, hp, and bounty reduced by 30%" is both, a bounty line one
            if path_re.pattern.startswith('Slow') and GROUND_DASH.search(c.path):
                continue
            if invest and not _investment(low, c.path):
                continue
            if heroes is not None and hero_of(c, cat) not in heroes:
                continue
            if scope is not None and not scope(cat.get(f'{c.file}:{c.eid}', {}), c):
                continue
            if pct is not None and not any(ratio_ok(o, n, pct, sign, num, unit, '~' in low) for o, n in c.steps()):
                continue
            out.append(c)
        return out or None
    return None


# ---- 1b. global lines with an amount: "Base HP reduced by 10 for all heroes" ----
# The same edit applied to every hero (or every gun, every item…) arrives as dozens of
# "hidden" changes unless the line is read as a rule: field family + "by N" / "by N%".
# 2026-05-22: Max Health -10 on 27 heroes; 2025-12-16: move speed -0.1 on 13; 2025-07-04:
# fire interval +5% on 32 guns; 2025-05-11: spirit scaling -7% on 40+ abilities.
DELTA_FAMILIES: tuple[tuple[re.Pattern, re.Pattern, object], ...] = (
    # (line pattern, field path pattern, entity filter)
    (re.compile(r'\b(hp|health) (per boon|growth)|\bhealth growth|\bgrowth per boon|\b(hp|health)\b.*\bgrowth\b'),
     re.compile(r'BASE_HEALTH_FROM_LEVEL'), lambda e: e.get('kind') == 'hero'),
    (re.compile(r'\bsprint( speed)?\b'), re.compile(r'm_mapStartingStats\.ESprintSpeed'), lambda e: e.get('kind') == 'hero'),
    (re.compile(r'\bmove ?speed\b'), re.compile(r'm_mapStartingStats\.EMaxMoveSpeed'), lambda e: e.get('kind') == 'hero'),
    (re.compile(r'(?<!bonus )\b(base )?(hp|health)\b(?! (per|growth|regen))'),
     re.compile(r'm_mapStartingStats\.EMaxHealth$'), lambda e: e.get('kind') == 'hero'),
    # "Light melee base damage reduced by 20% (except for Viscous, Calico and Bebop)": 50 heroes (hero audit #11)
    (re.compile(r'\blight melee\b|\bmelee damage\b'), re.compile(r'm_mapStartingStats\.ELightMeleeDamage$'),
     lambda e: e.get('kind') == 'hero'),
    (re.compile(r'\bheavy melee\b|\bmelee damage\b'), re.compile(r'm_mapStartingStats\.EHeavyMeleeDamage$'),
     lambda e: e.get('kind') == 'hero'),
    (re.compile(r'\b(bullet )?cycle time|\bfire interval'), re.compile(r'm_fl(IntraBurst)?CycleTime$'),
     lambda e: e.get('kind') == 'weapon'),
    (re.compile(r'\bspirit (power )?scaling'),
     re.compile(r'm_subclassScaleFunction\.m_flStatScale$|\|EAddToScale\|ETechPower\}'),
     lambda e: e.get('kind') in ('ability', 'ability_other', 'weapon', 'item')),
    (re.compile(r'\bbonus health\b.*\bitems?\b|\bitems?\b.*\bbonus health\b'),
     re.compile(r'\.BonusHealth\.m_strValue$'), lambda e: e.get('kind') == 'item'),
    (re.compile(r'\btrooper bounty\b'), re.compile(r'm_flGoldReward$'), lambda e: e.get('kind') == 'trooper'),
)
_DELTA = re.compile(r'\b(increased|reduced|decreased|lowered|raised)\s+(?:growth\s+)?by\s+(~)?([+-]?\d+(?:\.\d+)?)\s*(%)?',
                    re.I)
DELTA_MIN = 3          # one hero is a hero line, not a rule
# "Hero health growth increased by +3 and 4%": new = old * (1 + 4%) + 3, game values rounded
_COMBINED = re.compile(r'\bby\s+\+?(\d+(?:\.\d+)?)\s+and\s+\+?(\d+(?:\.\d+)?)\s*%', re.I)


def combined_ok(old, new, add: float, pct: float, sign: int, num) -> bool:
    o, n = num(old), num(new)
    if o is None or n is None or o == n or (n > o) != (sign > 0):
        return False
    candidates = (o * (1 + sign * pct / 100) + sign * add, (o + sign * add) * (1 + sign * pct / 100))
    # whole numbers in the files are rounded (46 * 1.04 + 3 = 50.8 -> 51); small fields are not
    return any(abs(n - c) <= (1.0 if abs(o) >= 10 else 0.03 * abs(c)) for c in candidates)


def delta_ok(old, new, amount: float, pct: bool, approx: bool, sign: int, num) -> bool:
    o, n = num(old), num(new)
    if o is None or n is None or o == n:
        return False
    d = n - o
    if sign and (d > 0) != (sign > 0):
        return False          # an "increased" line never covers a decrease
    if pct:
        # unit=0: no rounding allowance, so 0.5 -> 0.3 is not "+5%" on a small value
        return ratio_ok(o, n, amount, sign, num, unit=0.0)
    tol = abs(amount) * 0.3 if approx else max(abs(amount) * 0.005, 1e-6)
    return abs(abs(d) - abs(amount)) <= tol


def global_delta_line(text: str, changes: list, cat: dict, num) -> list | None:
    """Changes covered by a line that moves one stat of many entities by the same amount."""
    low = text.lower()
    m = _DELTA.search(low)
    if not m:
        return None
    verb, approx, amount, pct = m.group(1), bool(m.group(2)), abs(float(m.group(3))), bool(m.group(4))
    sign = 1 if verb in ('increased', 'raised') else -1
    # the stat is named before the number: "Hero health increased growth by +4 and 8%"
    head = low[:m.start(3)]
    cm = _COMBINED.search(low, m.start())
    if cm:
        add, cpct = float(cm.group(1)), float(cm.group(2))

        def moved(o, n):
            return combined_ok(o, n, add, cpct, sign, num)
    else:
        def moved(o, n):
            return delta_ok(o, n, amount, pct, approx, sign, num)
    # every family the words fit counts ("Move speed and sprint speed reduced by 0.1" is two
    # stats); a family joins only with DELTA_MIN entities of its own, so one coincidence never does
    out: list = []
    heroes = listed_heroes(text, cat)
    for line_re, path_re, keep in DELTA_FAMILIES:
        if not line_re.search(head):
            continue
        hit = [c for c in changes
               if c.cat == 'balance' and path_re.search(c.path) and keep(cat.get(f'{c.file}:{c.eid}', {}))
               and any(moved(o, n) for o, n in c.steps()) and (heroes is None or hero_of(c, cat) in heroes)]
        if len(hit) >= (DELTA_MIN if heroes is None else 1):
            out += [c for c in hit if c not in out]
    return out or None


# ---- 1c. boon rescales: a patch that changes how many boons there are rescales every per-boon value ----
# 2024-09-26: "Boon count increased from 11 to 14" + "Non-Health boon bonuses rescaled over the 14 levels
# (same total as before)" — the hero lines quote growth in the OLD scale: "Kelvin: Bullet damage growth
# reduced from 1.2 to 0.9" is 0.9 * 11/14 = 0.707 in the files. 2025-06-17: "total stat levels increased
# from 20 to 32 (but rescaled in value …)": Wraith "-18%" is 0.351 * 0.82 * 20/32 = 0.18.
_BOON_COUNT = re.compile(r'boon count (?:increased|reduced|decreased|changed) from (\d+) to (\d+)', re.I)
_STAT_LEVELS = re.compile(r'total stat levels (?:increased|reduced|decreased|changed) from (\d+) to (\d+)', re.I)
BOON_FIELD = re.compile(r'^m_mapStandardLevelUpUpgrades\.')


def boon_rescale(text: str) -> tuple[float, bool] | None:
    """(old count / new count, health left out?) when the notes rescale per-boon values, else None."""
    m = _BOON_COUNT.search(text)
    if m:
        return int(m.group(1)) / int(m.group(2)), bool(re.search(r'non-health', text, re.I))
    m = _STAT_LEVELS.search(text)
    if m and re.search(r'rescal', text, re.I):
        return int(m.group(1)) / int(m.group(2)), False
    return None


def rescaled_field(c, rescale: tuple[float, bool] | None) -> bool:
    return bool(rescale) and bool(BOON_FIELD.match(c.path)) and not (rescale[1] and 'HEALTH' in c.path)


def boon_lines(text: str, changes: list, rescale: tuple[float, bool] | None, num) -> list | None:
    """The patch-wide boon lines themselves: the boon count (the levels that give one) and the rescale
    (every per-boon value moved by old / new count)."""
    low = text.lower()
    if 'boon' not in low:
        return None
    out = []
    if _BOON_COUNT.search(text) or re.search(r'boons are distributed|extra boon', low):
        out += [c for c in changes if c.path.startswith('m_mapLevelInfo.')]
    if rescale and re.search(r'rescal', low):
        f = rescale[0]
        out += [c for c in changes if rescaled_field(c, rescale) and c not in out
                and any(num(o) and num(n) is not None and abs(num(n) / num(o) - f) <= 0.03 * f for o, n in c.steps())]
    return out or None


# ---- 2. components: "Now builds from Sprint Boots" ----
# "Headhunter: Now requires Headshot Booster", "Fortitude: Now upgrades from Extra Health" (2026-10-03)
COMPONENT_RE = re.compile(r'builds? (from|into)|no longer builds|component|\brequires\b|\bupgrades? (from|into)\b', re.I)
AFFECTS_UPGRADES_RE = re.compile(r'affects? (its )?upgrades', re.I)

# ---- 8. lines the compared data cannot carry ----
# Sound, effects, client UI, map geometry, bots, forum links: these live in sound
# events, particles, panorama and map files, not in the vdata we diff. Such a line
# is 'untracked' (with a topic), not a matcher failure. Lines with numbers are never
# untracked: "Side Walkers HP increased from 5,175 to 7,000" is data we should find.
_LINK = re.compile(r'^\s*inspired by\b|\(?(thanks to )?https?://\S+\)?', re.I)
# work on sounds and looks names itself by its verb (audit 2026-12-24: "Updated bounce pad sound", "Remastered weapon
# fire for Paradox", "Added new effects for Knockdown" stood as "not found in the data", ~300 lines)
_WORKED_ON = (r'^\W*(?:(?:added|adding|updated|removed|revised|adjusted|improved|increased|reduced|lowered|elevated|refined|'
              r'cleaned? up|remastered|new|custom|cleaner)\b)')
UNTRACKED_TOPICS = (
    ('sound', re.compile(_WORKED_ON + r'.*\b(sounds?|sound loops?|volume|voice content|ambience|vo|weapon fire)\b'
                         r'|\bsounds? (will|added|occluded|no longer|now)\b|\bvolume (falloff|attenuation)\b', re.I)),
    ('visual', re.compile(_WORKED_ON + r'(?!.*\b(effect duration|status effects?|slow effect|now appl|when hit)).*\beffects?\b'
                          r'|\bbrightness\b|\beffects? (improvement|colou?rs?)\b|\bhas new effects\b', re.I)),
    # 'sounds' as a noun of sound work only: "the sounds of the outside world fade away along with your
    # stamina" (Sunken Plaza) describes gameplay
    ('sound', re.compile(r'\b(sfx|sound ?effects?|sound design|sound (is|are|now|no longer|cues?|volume|mix)|'
                         r'(new|updated|improved|adjusted|reduced|lowered|increased|added|louder|quieter|missing)'
                         r'(\s\w+)? sounds?|sounds? (for|when|on|of (the|an?) (ability|hero|item|weapon))|'
                         r'audio|music|vo|voice ?lines?|voiceover|whizby|footsteps?|pings?|'
                         # "Updated McGinnis weapon sounds", "Haze's sounds" (audit 2026-10-01)
                         r"(weapon|ability|item|hero|impact|reload|gun)\s+sounds?|\w+'s\s+sounds?)\b", re.I)),
    # 'effects' alone is gameplay ("removes movement effects"): only the visual kinds
    ('visual', re.compile(r'\b(visuals?|vfx|(visual|particle|impact|cast|trail|ambient|preview|screen|hit|updated)'
                          r' effects?|effects? revisions?|particles?|animations?|models?|lighting|textures?|art|'
                          r'muzzle flash|tracers?|glow|cosmetics?|skins?|outline|silhouette|ragdoll)\b', re.I)),
    # never bare 'setting' (a verb: "rather than setting it to a low cap"), 'hotkey', 'indicator'
    ('interface', re.compile(r'\b(ui|hud|interface|scoreboard|tooltips?|icons?|menus?|dashboard|leaderboards?|'
                             r'build (browser|authoring|editor)|builds? browser|quickbuy|settings (menu|page|panel)|'
                             r'(in|to) (the )?settings|keybinds?|replays?|spectat\w*|dialog|minimap|crosshair|'
                             r'kill ?feed|chat|party|friends?|invites?|matchmaking|queue|lobby|profile|localization|'
                             r'translations?|sandbox|hero labs?|tutorial|camera|mouse|controller|damage report|'
                             r'default builds?|suggested|hud message|voice chat|text chat|mute|report(ing)? players?|'
                             r'settings? options?|options? (menu|to (show|hide|toggle))|'
                             # 2026-11-26: "next to the stamina meter", "Weapon Stats panel now shows…", "new graphs
                             # to the post-match player graph list", "loads the incoming hero's saved build"
                             r'stamina meter|stats? panel|graphs?|post-?(match|game)|saved builds?|'
                             # 2026-12-24: "Hovering items in the shop will now highlight…", "Added a setting to let you…"
                             r'highlights?|displays?(?! of)|displayed|health ?bars?|drag-?(and-?)?drop|hotkeys?|stats? screen|'
                             r'(added|new) (a |an )?(\w+ )?(setting|slider|option|console command)|steam input|toasts?|'
                             r'builds (now|drop ?down|that)|hero builds|builds? (tags?|categor(y|ies))|quick ?cast|top bar)\b',
                             re.I)),
    # map geometry only: "walls"/"cover"/"zipline"/"bounce pad"/"geometry" appear in gameplay
    # lines ("can be cast through walls", "no longer prevents zipline usage", Holliday's Bounce Pad)
    ('map', re.compile(r'\b(map|rooftops?|veils? (to|at|in|on|near|around)|terrain|garage|night ?club|courtyard|'
                       r'traversal|navigat\w*|spawn area|fountain|stairs|ledges?|balcon(y|ies)|alley|juke|'
                       r'building (across|just|next)|(new|low|reworked) (\w+ ){0,2}building|catwalk|roof|bridge|'
                       # level geometry words of the map notes (audit 2026-10-01: ~300 unmatched lines)
                       r'hallways?|alcoves?|tunnels?|corridors?|signage|street ?lights|buildings)\b', re.I)),
    ('bots', re.compile(r'\bbots?\b', re.I)),
    ('performance', re.compile(r'\b(performance|optimi[sz]\w*|fps|memory|crash(es)?|stability|servers?|network\w*|'
                               r'netcode|tick ?rate|latency|hitch\w*|stutter\w*|loading|shaders?|dlss|fsr\d?|'
                               r'reflex|anti-?lag|upscal\w*|anti-?aliasing|vulkan|directx|dx1[12]|gpu|cpu|'
                               r'preload\w*|vram)\b', re.I)),
)
# engine vocabulary that is never balance data, even with numbers ("tick rate from 60hz to
# 64hz"); 'server' / 'latency' are not in it ("Soul Orbs have a 90ms buffer to allow the server")
_ENGINE_WITH_DIGITS = re.compile(r'\b(tick ?rate|fps|\d+ ?hz|shaders?|dlss|fsr\d?|reflex|anti-?lag|upscal\w*|'
                                 r'anti-?aliasing|vulkan|directx|dx1[12]|gpu|cpu|vram)\b', re.I)
# a line about a hero or an ability can only be untracked for its sound or looks:
# "Holliday: Bounce Pad now provides air control" is gameplay whatever the words
SUBJECT_TOPICS = ('sound', 'visual')
# … or for what it shows on screen and nothing else (2026-11-26): "Scourge: Now shows the instant cast target
# indicator on the targeted ally", "Baba: Baba's Brew - Brew bar segments are now always colored and show an icon"
_SUBJECT_UI = re.compile(r'\bshows? (the |an? )?[\w ]{0,30}?\b(indicator|icon)s?\b|\bbar segments?\b|'
                         r'\b(updated|new) (ability |item )?icon\b|\btooltips?\b|(?<!reveal on the )\bminimap\b|\bui element\b|\bhealth ?bars?\b|'
                         r'\bcast bar\b|\bpreview\b', re.I)
SECTION_TOPICS = (
    ('sound', re.compile(r'sound|music|\bvo\b|audio', re.I)),
    ('visual', re.compile(r'visual|art|cosmetic', re.I)),
    ('interface', re.compile(r'interface|\bui\b|build authoring|localization|social|client|spectat', re.I)),
    ('map', re.compile(r'\bmap\b', re.I)),
)
_DIGIT = re.compile(r'\d')


def untracked_topic(text: str, section: str = '', has_subject: bool = False) -> str | None:
    rest = _LINK.sub(' ', text).strip()
    if not rest.strip(' .:-') or (_LINK.search(text) and not _DIGIT.search(rest) and len(rest) < 40):
        return 'link'           # "Inspired by: https://…" — a numbered line with a link stays gameplay
    has_digit = bool(_DIGIT.search(rest))
    if has_digit:
        if not has_subject and _ENGINE_WITH_DIGITS.search(rest):
            return 'performance'
        return None
    if has_subject and _SUBJECT_UI.search(rest):
        return 'interface'
    for topic, rx in UNTRACKED_TOPICS:
        if has_subject and topic not in SUBJECT_TOPICS:
            continue
        if rx.search(rest):
            return topic
    if has_subject:
        return None
    for topic, rx in SECTION_TOPICS:
        if rx.search(section or ''):
            return topic
    return None


# ---- 7. one line = one feature = many fields ----
_CAMEL = re.compile(r'^m_[a-z]*((?:[A-Z][a-z0-9]+){1,3})')


def cluster_root(path: str) -> str:
    """Fields that belong to one feature: same top-level block, or for top-level
    scalars the same leading words (m_flParryCancelAirGlideDuration -> ParryCancelAir)."""
    first = path.split('.', 1)[0]
    if first == 'm_mapAbilityProperties':
        return '.'.join(path.split('.')[:2])
    if '.' in path or '{' in first or '[' in first:
        return re.sub(r'[\[{].*$', '', first)
    m = _CAMEL.match(path)
    return m.group(1) if m else path
