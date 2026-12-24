"""Hero stats table with per-cell change history.

Columns follow the user's original Google Sheet (Damage / Melee / Vitality /
Mobility) plus Spirit and a few fields the sheet lacked. Every column is a
pure function of (hero, weapon, level info) evaluated on EVERY build that
changed heroes.vdata or abilities.vdata, so computed columns (DPS, max bullet
damage) get a history too.

    python -m pipeline.hero_table   ->  data/tables/heroes.json
"""
from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from typing import Callable

from . import cache, hero_panels, loc, tracker
from .semantics import UNITS_PER_METER

OUT = tracker.ROOT / 'data' / 'tables' / 'heroes.json'
WATCH = (tracker.SCRIPTS + 'heroes.vdata', tracker.SCRIPTS + 'abilities.vdata')
PLAYABLE_STATES = ('EHeroDevState_Release', 'EHeroDevState_PreRelease')


@dataclass(frozen=True)
class Col:
    key: str
    label: str
    group: str
    fn: Callable
    pol: int = 1            # +1 higher is better, -1 lower is better, 0 neutral
    digits: int = 2
    unit: str = ''
    note: str = ''
    scaling_stat: str = ''  # E-stat name: the cell prints what one Spirit Power adds to it (m_mapScalingStats)

    @property
    def path(self) -> str | None:
        """The game field the column reads (None for a computed one: DPS, reload, bullet speed …): the
        Hero Stats tooltip takes that field's direction from semantics.direction, as the hero page's tags."""
        return getattr(self.fn, 'path', None)

    @property
    def reads(self) -> tuple[str, ...]:
        """Every field whose change moves the column: its `path` first, then the ones it is multiplied by (`also`:
        a headshot is the gun's number and the hero's own scale) — the eye looks for any of them (stat_eyes)."""
        return tuple(p for p in (self.path, *getattr(self.fn, 'also', ())) if p)


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(str(v).rstrip('m%s'))
    except ValueError:
        return None


def _stat(name, scale=1.0, default=None):
    """A starting stat; `scale`: 100 for a share of 1 shown as a percent; `default`: what a hero without the stat has
    (the lifesteal scales are 1 before build 5554 wrote them for everyone: not 44 "added" steps)."""
    def f(h, w, g):
        v = _num((h.get('m_mapStartingStats') or {}).get(name))
        v = default if v is None else v
        return v * scale if v is not None else None
    f.path = f'm_mapStartingStats.{name}'
    return f


def _lvl(*names, meters=False):
    """A per-boon gain; the first key the hero has (Valve renames them: TECH_ARMOR_DAMAGE_RESIST is
    TECH_RESIST since build 6541 — the column read "—" after it); engine units as metres if asked."""
    def f(h, w, g):
        ups = h.get('m_mapStandardLevelUpUpgrades') or {}
        v = next((_num(ups[n]) for n in names if n in ups), None)
        return v / UNITS_PER_METER if v is not None and meters else v
    f.path = f'm_mapStandardLevelUpUpgrades.{names[-1]}'
    return f


def alt_growth(h, w, g):
    """What a boon adds to a bullet of the alternate fire; the 0 the files write for every other hero is no number."""
    return _num((h.get('m_mapStandardLevelUpUpgrades') or {}).get(ALT_GROWTH)) or None


ALT_GROWTH = 'MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL_ALT_FIRE'
alt_growth.path = f'm_mapStandardLevelUpUpgrades.{ALT_GROWTH}'


def _bound(h: dict, abilities: dict, slot: str):
    """The ability a hero binds to `slot`; MISSING when the build's files lack it (an unrevealed hero's cut kit)."""
    ab = (abilities or {}).get((h.get('m_mapBoundAbilities') or {}).get(slot))
    return ab if isinstance(ab, dict) else MISSING


def _prop(slot, name, meters=False):
    """A number among the properties of the ability bound to `slot` (the melee's angle, the jump's speed)."""
    def f(h, w, abilities):
        ab = _bound(h, abilities, slot)
        if ab == MISSING:
            return MISSING
        p = (ab.get('m_mapAbilityProperties') or {}).get(name)
        v = _num(p.get('m_strValue')) if isinstance(p, dict) else None
        return v / UNITS_PER_METER if v is not None and meters else v
    f.path = f'm_mapAbilityProperties.{name}'
    return f


def light_every(h, w, abilities):
    """Seconds from one light melee hit to the next. The attacks have had their own block since build 4330: no block is
    no data, not "none" (25 heroes read "added 0.75")."""
    ab = _bound(h, abilities, MELEE_SLOT)
    light = (ab.get('m_mapAttacks') or {}).get('EAttackType_Light') if ab != MISSING else None
    return _num(light.get('m_flCooldownOnHit')) if isinstance(light, dict) else MISSING


light_every.path = 'm_mapAttacks.EAttackType_Light.m_flCooldownOnHit'


def hero_gravity(h, w, abilities):
    """What the hero's own gravity is changed by, in percent: a modifier their gun carries (Celeste -25, Ivy -10)."""
    ab = _bound(h, abilities, PRIMARY_SLOT)
    if ab == MISSING:
        return MISSING
    mods = ab.get('m_AutoIntrinsicModifiers')
    return next((_num(m.get('m_flGravityChange')) for m in (mods if isinstance(mods, list) else ())
                 if isinstance(m, dict) and m.get('_class') == 'modifier_hero_gravity'), None)


hero_gravity.path = 'm_AutoIntrinsicModifiers.modifier_hero_gravity.m_flGravityChange'


def _own(name):
    """A yes / no or a number the hero itself carries."""
    def f(h, w, g):
        return hero_panels._scalar(h.get(name)) if h.get(name) is not None else None
    f.path = name
    return f


def _wf(name, meters=False):
    def f(h, w, g):
        v = _num(w.get(name)) if w else None
        return v / UNITS_PER_METER if (v is not None and meters) else v
    f.path = f'm_WeaponInfo.{name}'
    return f


def bullet_speed(h, w, g):
    """m/s. Before build 5747 the speed was a curve (m_BulletSpeedCurve) whose points were all equal;
    since then m_flBulletSpeed (audit 2026-10-01: 18 changes of 12 heroes were invisible). Before 5747
    a flat curve wins over a field beside it (Haze: field 8000, curve 30000, and 30000 after 5747);
    after it the field wins — new guns carry a placeholder curve of 22500 (Graves, Silver, Apollo read
    571.5 m/s instead of 635 / 813 / 127)."""
    if not w:
        return None
    field = _num(w.get('m_flBulletSpeed'))
    spline = (w.get('m_BulletSpeedCurve') or {}).get('m_spline') or []
    ys = [_num(pt.get('y')) for pt in spline if isinstance(pt, dict)]
    curve = ys[0] if ys and None not in ys and max(ys) == min(ys) else None
    old_build = _BUILD[0] is not None and _BUILD[0] < CURVE_ERA_END
    v = (curve if curve is not None else field) if old_build or field is None else field
    return v / UNITS_PER_METER if v is not None else None


CURVE_ERA_END = 5747        # the build that replaced m_BulletSpeedCurve with m_flBulletSpeed
_BUILD: list = [None]       # the build evaluate() is looking at (bullet_speed reads it)


def burst_cycle(h, w, g):
    """An omitted m_flIntraBurstCycleTime is 0 (the game's default; build 6711 started writing it)."""
    return (_num(w.get('m_flIntraBurstCycleTime')) or 0.0) if w else None


def _dash(stat: str, ability_prop: str):
    """The hero's own dash time; before build 5706 one shared dash ability (the hero's Innate 1,
    citadel_ability_dash) held it for everyone."""
    def f(h, w, abilities):
        v = _num((h.get('m_mapStartingStats') or {}).get(stat))
        if v is not None or not abilities:
            return v
        aid = (h.get('m_mapBoundAbilities') or {}).get('ESlot_Ability_Innate_1')
        ab = abilities.get(aid) if aid else None
        prop = ((ab or {}).get('m_mapAbilityProperties') or {}).get(ability_prop) if isinstance(ab, dict) else None
        return _num(prop.get('m_strValue')) if isinstance(prop, dict) else None
    f.path = f'm_mapStartingStats.{stat}'
    return f


# a column whose source is missing from the build (the weapon id points at nothing: Valve cut unrevealed
# heroes' kits out of abilities.vdata until their reveal) — a hole in the data, bridged by history_changes;
# an absent FIELD is a real value ("—") and is not bridged
MISSING = 'missing'


PRIMARY_SLOT = 'ESlot_Weapon_Primary'
ALT_SLOT = 'ESlot_Weapon_Secondary'
MELEE_SLOT = 'ESlot_Weapon_Melee'
JUMP_SLOT = 'ESlot_Ability_Jump'


def weapon_info(hero: dict, abilities: dict, slot: str = PRIMARY_SLOT) -> dict:
    """The weapon numbers of the gun bound to `slot` (the alt fire: ALT_SLOT) — a gun keeps its own under
    m_mapWeaponInfos.primary (m_WeaponInfo before build 6711)."""
    wid = (hero.get('m_mapBoundAbilities') or {}).get(slot)
    ab = abilities.get(wid) if wid else None
    if not isinstance(ab, dict):
        return {}
    infos = ab.get('m_mapWeaponInfos')
    if isinstance(infos, dict) and isinstance(infos.get('primary'), dict):
        return infos['primary']
    return ab.get('m_WeaponInfo') or {}


def boons(hero: dict) -> int:
    levels = hero.get('m_mapLevelInfo') or {}
    return sum(1 for v in levels.values() if isinstance(v, dict) and v.get('m_bUseStandardUpgrade'))


def full_spin_cycle(w: dict):
    """The interval the game's stats count from: a gun that spins up (McGinnis, Victor) has its own at full spin,
    m_flMaxSpinCycleTime; not above 0 (-1.0 in the files) = no spin-up, the plain m_flCycleTime. DPS read the first
    shots' interval (McGinnis 30.1 for 75.2). Source: mechanics base, weapon_damage F53, build 6916"""
    spun = _num(w.get('m_flMaxSpinCycleTime'))
    return spun if spun and spun > 0 else _num(w.get('m_flCycleTime'))


def bullets_per_sec(h, w, g):
    cyc = full_spin_cycle(w) if w else None
    if not cyc:
        return None
    burst = _num(w.get('m_iBurstShotCount')) or 1
    # the game waits the intra-burst gap after EVERY bullet of a burst, the last one too, then the cycle: a burst of n
    # takes n × gap + cycle (the stat ERoundsPerSecond is n / (n × gap + cycle), the gap only when n > 1). Seven: 3 /
    # (3 × 0.084 + 0.2625) = 5.83/s; it was (n − 1) × gap, and burst guns' DPS read ~20% high (Lash 61.3 for 51.3).
    # Source: deadlock-ida-researcher mechanics base, weapon_damage F52 / F56, build 6916
    intra = (_num(w.get('m_flIntraBurstCycleTime')) or 0) if burst > 1 else 0
    return burst / (burst * intra + cyc)


def dps(h, w, g, at_max=False):
    bps = bullets_per_sec(h, w, g)
    dmg = max_bullet(h, w, g) if at_max else _wf('m_flBulletDamage')(h, w, g)
    pellets = _num(w.get('m_iBullets')) or 1 if w else 1
    if bps is None or dmg is None:
        return None
    return dmg * pellets * bps


def max_bullet(h, w, g):
    dmg = _wf('m_flBulletDamage')(h, w, g)
    per = _lvl('MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL')(h, w, g) or 0
    return None if dmg is None else dmg + per * boons(h)


def headshot(h, w, g):
    """What a headshot multiplies the gun's damage by, at a target that takes headshots in full (Headshot Taken × 1):
    1 + (the gun's m_flCritBonusStart - 1) × the shooter's own ECritDamageBonusScale (1 when the file has none). The
    column read the gun alone: Drifter (0.55) stood at 1.65 for 1.3575, 11 heroes in all, and the scale's nerfs were
    not in its history. A gun with m_bCanCrit false has no headshots, so no number (Paige, Deadman Danny, the alt fire of
    Viscous and Yamato). Source: deadlock-ida-researcher mechanics base, crit_headshot F8, F14, F28, F33, build 6947"""
    base = _num(w.get('m_flCritBonusStart')) if w else None
    if base is None or str(w.get('m_bCanCrit')).lower() == 'false':
        return None
    scale = _stat('ECritDamageBonusScale')(h, w, g)
    return 1 + (base - 1) * (1 if scale is None else scale)


headshot.path = 'm_WeaponInfo.m_flCritBonusStart'
headshot.also = ('m_mapStartingStats.ECritDamageBonusScale',)


def reload_time(h, w, g):
    """Single-bullet reloaders (Abrams): start delay + one bullet, as in the
    original sheet; everyone else: the reload duration."""
    dur = _wf('m_reloadDuration')(h, w, g)
    if dur is None:
        return None
    if w.get('m_bReloadSingleBullets'):
        return (_num(w.get('m_flReloadSingleBulletsInitialDelay')) or 0) + dur
    return dur


def full_reload(h, w, g):
    dur = _wf('m_reloadDuration')(h, w, g)
    if dur is None:
        return None
    if w.get('m_bReloadSingleBullets'):
        clip = _wf('m_iClipSize')(h, w, g) or 0
        return (_num(w.get('m_flReloadSingleBulletsInitialDelay')) or 0) + dur * clip
    return dur


def _size(name):
    """The hero body's own radius / height in metres, as the change rows print them (0.508m)."""
    def f(h, w, g):
        v = _num(h.get(name))
        return v / UNITS_PER_METER if v is not None else None
    f.path = name
    return f


def full_clip(h, w, g):
    clip = _wf('m_iClipSize')(h, w, g)
    bps = bullets_per_sec(h, w, g)
    return clip / bps if clip and bps else None


COLUMNS: tuple[Col, ...] = (
    # --- Damage (weapon) ---
    Col('dps', 'DPS', 'Damage', dps, digits=1, note='Bullet damage × pellets × bullets per second, level 1; a gun that spins up at full spin.'),
    Col('dps_max', 'Max DPS', 'Damage', lambda h, w, g: dps(h, w, g, True), digits=1, note='DPS with every boon.'),
    Col('bullet_dmg', 'Bullet DMG', 'Damage', _wf('m_flBulletDamage'), scaling_stat='EBulletDamage'),
    Col('bullet_dmg_lvl', '+Bullet DMG / boon', 'Damage', _lvl('MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL'), digits=3),
    Col('bullet_dmg_max', 'Max Bullet DMG', 'Damage', max_bullet),
    Col('alt_dmg_lvl', '+Alt Fire Bullet DMG / boon', 'Damage', alt_growth, digits=4),
    Col('clip', 'Ammo', 'Damage', _wf('m_iClipSize'), digits=0, scaling_stat='EClipSize'),
    Col('full_clip', 'Full Clip (s)', 'Damage', full_clip, pol=0),
    # reloads to 2 decimals like the game's panel ("1.0575" was a sum no screen prints; no step of the 31 is lost),
    # fire intervals to 3 (2 dropped 7 real steps: Bebop 0.08 -> 0.084, Haze 0.1 -> 0.105; review 2026-10-05)
    Col('reload', 'Reload (s)', 'Damage', reload_time, pol=-1, digits=2, scaling_stat='EReloadSpeed',
        note='Single-bullet reloaders: start delay + one bullet.'),
    Col('reload_full', 'Full Reload (s)', 'Damage', full_reload, pol=-1, digits=2,
        note='Single-bullet reloaders: start delay + whole clip.'),
    # 4 digits: 1.3575 and 1.4875 are exact products, not noise
    Col('headshot', 'Headshot ×', 'Damage', headshot, digits=4),
    Col('cycle', 'Fire Interval (s)', 'Damage', _wf('m_flCycleTime'), pol=-1, digits=3),
    Col('bps', 'Bullets / s', 'Damage', bullets_per_sec, scaling_stat='ERoundsPerSecond'),
    # no hero starts with a bonus; the column holds what Spirit Power adds to it (Warden 0.21, Vindicta until 6359)
    Col('fire_rate', 'Fire Rate Bonus (%)', 'Damage', _stat('EFireRate'), scaling_stat='EFireRate'),
    Col('windup', 'Windup Time (s)', 'Damage', _prop(PRIMARY_SLOT, 'WindUpTime'), pol=-1),
    Col('pellets', 'Pellets', 'Damage', _wf('m_iBullets'), digits=0),
    Col('burst', 'Burst', 'Damage', _wf('m_iBurstShotCount'), digits=0),
    Col('burst_cycle', 'Burst Interval (s)', 'Damage', burst_cycle, pol=-1, digits=3),
    Col('bullet_speed', 'Bullet Speed (m/s)', 'Damage', bullet_speed, digits=0),
    # metres like the change rows ("Bullet Radius 0.127m"): it stood here as a bare 5
    Col('bullet_radius', 'Bullet Radius (m)', 'Damage', _wf('m_flBulletRadius', True), digits=3),
    Col('spread', 'Spread (°)', 'Damage', _wf('m_Spread'), pol=-1),
    Col('pellet_spread', 'Pellet Spread', 'Damage', _wf('m_flPelletScatterSpreadFactor'), pol=-1),
    Col('gravity', 'Bullet Gravity', 'Damage', _wf('m_flBulletGravityScale'), pol=-1),
    Col('lifetime', 'Bullet Lifetime (s)', 'Damage', _wf('m_flBulletLifetime'), digits=3),
    Col('range', 'Max Range (m)', 'Damage', _wf('m_flRange', True), digits=1),
    Col('falloff_start', 'Falloff Start (m)', 'Damage', _wf('m_flDamageFalloffStartRange', True), digits=1),
    Col('falloff_end', 'Falloff End (m)', 'Damage', _wf('m_flDamageFalloffEndRange', True), digits=1),
    # engine units: Bebop's 59 is 1.5 m, as the 2025-09-04 notes say
    Col('range_lvl', '+Range / boon (m)', 'Damage', _lvl('MODIFIER_VALUE_BONUS_ATTACK_RANGE', meters=True), digits=2),
    # --- Melee ---
    Col('light_melee', 'Light Melee', 'Melee', _stat('ELightMeleeDamage'), scaling_stat='ELightMeleeDamage'),
    Col('melee_lvl', '+Melee / boon', 'Melee', _lvl('MODIFIER_VALUE_BASE_MELEE_DAMAGE_FROM_LEVEL'), digits=3),
    Col('heavy_melee', 'Heavy Melee', 'Melee', _stat('EHeavyMeleeDamage'), scaling_stat='EHeavyMeleeDamage'),
    # what one hero has differently in the melee and jump abilities and the gun's own (owner 2026-12-23, by way of the
    # mechanics project): the table read the hero and the gun's numbers only
    Col('light_every', 'Light Melee Interval (s)', 'Melee', light_every, pol=-1),
    Col('melee_angle', 'Melee Half Angle (°)', 'Melee', _prop(MELEE_SLOT, 'MeleeHalfAngle'), digits=0),
    # --- Vitality ---
    Col('hp', 'Health', 'Vitality', _stat('EMaxHealth'), digits=0, scaling_stat='EMaxHealth'),
    Col('hp_lvl', '+HP / boon', 'Vitality', _lvl('MODIFIER_VALUE_BASE_HEALTH_FROM_LEVEL')),
    Col('hp_regen', 'HP Regen (/s)', 'Vitality', _stat('EBaseHealthRegen'), scaling_stat='EBaseHealthRegen'),
    Col('bullet_resist', 'Bullet Resist (%)', 'Vitality', _stat('EBulletArmorDamageReduction'), scaling_stat='EBulletArmorDamageReduction'),
    # 3 digits: 0.625 a boon printed 0.62
    Col('bullet_resist_lvl', '+Bullet Resist / boon (%)', 'Vitality', _lvl('MODIFIER_VALUE_BULLET_ARMOR_DAMAGE_RESIST'),
        digits=3),
    Col('spirit_resist', 'Spirit Resist (%)', 'Vitality', _stat('ETechArmorDamageReduction'), scaling_stat='ETechArmorDamageReduction'),
    Col('spirit_resist_lvl', '+Spirit Resist / boon (%)', 'Vitality',
        _lvl('MODIFIER_VALUE_TECH_ARMOR_DAMAGE_RESIST', 'MODIFIER_VALUE_TECH_RESIST'), digits=3),
    # the starting stats few heroes have (owner 2026-12-23: "since heroes have these stats, the columns are needed"):
    # Rem's melee resist, Mina's debuff resist, Graves' bullet lifesteal, Rat King's lifesteal scales
    Col('melee_resist', 'Melee Resist (%)', 'Vitality', _stat('EMeleeResist')),
    Col('debuff_resist', 'Debuff Resist (%)', 'Vitality', _stat('EDebuffResist')),
    Col('bullet_lifesteal', 'Bullet Lifesteal (%)', 'Vitality', _stat('EBulletLifesteal')),
    Col('bullet_ls_eff', 'Bullet Lifesteal Effectiveness (%)', 'Vitality',
        _stat('EHeroBulletLifestealEffectiveness', 100, 1.0), digits=0),
    Col('spirit_ls_eff', 'Spirit Lifesteal Effectiveness (%)', 'Vitality',
        _stat('EHeroSpiritLifestealEffectiveness', 100, 1.0), digits=0),
    Col('headshot_taken', 'Headshot Taken ×', 'Vitality', _stat('ECritDamageReceivedScale'), pol=-1),
    Col('collision_r', 'Collision Radius (m)', 'Vitality', _size('m_flCollisionRadius'), pol=-1,
        note='Removed from hero data in later builds; history ends there.'),
    Col('collision_h', 'Collision Height (m)', 'Vitality', _size('m_flCollisionHeight'), pol=-1),
    Col('hero_gravity', 'Hero Gravity Change (%)', 'Mobility', hero_gravity, pol=0),
    Col('jump', 'Jump Vertical Speed (m/s)', 'Mobility', _prop(JUMP_SLOT, 'VerticalSpeed', True)),
    Col('air_control', 'Air Control (%)', 'Mobility', _prop(PRIMARY_SLOT, 'AirControlPercent')),
    Col('air_accel', 'Air Control Acceleration (%)', 'Mobility', _prop(PRIMARY_SLOT, 'AirControlAccelPercent')),
    Col('step_h', 'Step Height (m)', 'Mobility', _size('m_flStepHeight'), pol=0, digits=3),
    Col('tunnels', 'Allowed in Tunnels', 'Mobility', _own('m_bAllowedInTunnels'), pol=0, digits=0),
    Col('slippery', 'Slippery Acceleration Resistance', 'Mobility', _own('m_flSlipperyAccelResistance'), pol=0),
    # --- Mobility ---
    # the unit in the label, like the gun's columns: the page puts it on the number (review 2026-10-05: "Crouch
    # Speed 4.75", "Stamina Regen 0.222" bare)
    Col('move', 'Move Speed (m/s)', 'Mobility', _stat('EMaxMoveSpeed'), scaling_stat='EMaxMoveSpeed'),
    Col('sprint', 'Sprint (m/s)', 'Mobility', _stat('ESprintSpeed'), scaling_stat='ESprintSpeed'),
    Col('stamina', 'Stamina', 'Mobility', _stat('EStamina'), digits=0, scaling_stat='EStamina'),
    Col('stamina_regen', 'Stamina Regen (/s)', 'Mobility', _stat('EStaminaRegenPerSecond'), digits=3, scaling_stat='EStaminaRegenPerSecond'),
    Col('crouch', 'Crouch Speed (m/s)', 'Mobility', _stat('ECrouchSpeed')),
    Col('ground_dash', 'Ground Dash (s)', 'Mobility', _dash('EGroundDashDuration', 'AbilityDuration'), pol=-1),
    Col('air_dash', 'Air Dash (s)', 'Mobility', _dash('EAirDashDuration', 'AirDashTravelTime'), pol=-1),
    # --- Spirit ---
    Col('spirit_lvl', '+Spirit / boon', 'Spirit', _lvl('MODIFIER_VALUE_TECH_POWER')),
)


# The alt fire (the gun bound to ESlot_Weapon_Secondary: Viscous' goo ball, Shiv's, Yamato's, Skyrunner's): the gun's
# columns that read the weapon alone — per-boon growth (Max DPS, +Bullet DMG / boon, +Range / boon) is the hero's —
# and what one alt shot costs of the clip (m_iAmmoConsumedPerShot: Viscous 5, Yamato 3). The weapon block showed only
# a slim "Alt fire" line: neither heroes.json nor abilities.json carried its numbers (review 2026-10-05).
ALT_KEYS = ('dps', 'bullet_dmg', 'pellets', 'bps', 'cycle', 'burst', 'burst_cycle', 'clip', 'reload', 'reload_full',
            'headshot', 'bullet_speed', 'range', 'falloff_start', 'falloff_end')
ALT_COLUMNS: tuple[Col, ...] = tuple(c for c in COLUMNS if c.key in ALT_KEYS) + (
    Col('ammo_shot', 'Ammo / Shot', 'Damage', _wf('m_iAmmoConsumedPerShot'), pol=-1, digits=0,
        note='Ammo one alt shot takes from the clip.'),
)


def _round(v, digits):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    # two digits more than the cell shows: with one, 0.190476 was kept as 0.1905 and shown as 0.191 (Warden's stamina)
    return round(v, max(digits, 3) + 2)


def borrowed_guns(heroes: dict) -> set[str]:
    """Heroes whose primary weapon another hero owns: a gun bound by several heroes belongs to the one
    its id names (citadel_weapon_inferno_set -> hero_inferno); the rest borrow it as a stand-in
    (heroes in development showed Infernus' DPS 52.38 as theirs)."""
    by_gun: dict[str, list[str]] = {}
    for hid, h in heroes.items():
        if hid.startswith('hero_') and isinstance(h, dict) and not h.get('_not_pickable'):
            gun = (h.get('m_mapBoundAbilities') or {}).get('ESlot_Weapon_Primary')
            if gun:
                by_gun.setdefault(gun, []).append(hid)
    out = set()
    for gun, hids in by_gun.items():
        owner = next((h for h in hids if f'_{h[5:]}_' in f'_{gun}_'), None)
        if len(hids) > 1 and owner:
            out |= {h for h in hids if h != owner}
    return out


def evaluate(hero: dict, abilities: dict, build: int | None = None, borrowed: bool = False) -> dict:
    """Every column for one hero at one build; a borrowed gun (borrowed_guns) counts as no gun."""
    _BUILD[0] = build
    w = weapon_info(hero, abilities)
    wid = (hero.get('m_mapBoundAbilities') or {}).get('ESlot_Weapon_Primary')
    weapon_cut = (bool(wid) and not isinstance(abilities.get(wid), dict)) or borrowed
    return {c.key: MISSING if weapon_cut and c.group == 'Damage' else _value(c, hero, w, abilities) for c in COLUMNS}


def _value(c: Col, hero: dict, w: dict, abilities: dict):
    try:
        v = c.fn(hero, w, abilities)
        return v if v == MISSING else _round(v, c.digits)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def evaluate_alt(hero: dict, abilities: dict, build: int | None = None, borrowed: bool = False) -> dict | None:
    """Every ALT_COLUMNS value of the hero's alt fire at one build; None when it binds none. An alt fire the build
    cut from abilities.vdata, or one that comes with a borrowed gun (`evaluate`), is MISSING (bridged like the
    gun's): a stand-in's numbers are not the hero's."""
    aid = (hero.get('m_mapBoundAbilities') or {}).get(ALT_SLOT)
    if not aid:
        return None
    _BUILD[0] = build
    if borrowed or not isinstance(abilities.get(aid), dict):
        return {c.key: MISSING for c in ALT_COLUMNS}
    w = weapon_info(hero, abilities, ALT_SLOT)
    return {c.key: _value(c, hero, w, abilities) for c in ALT_COLUMNS}


def _same(a, b) -> bool:
    """One value, but for the tail of a float: Valve writes a number another way and 4.749 becomes 4.74901."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=2e-5)
    return a == b


def _add_point(series: dict[str, list], vals: dict, b) -> None:
    for k, v in vals.items():
        pts = series.setdefault(k, [])
        if not pts or not _same(pts[-1][2], v):
            pts.append([b.build, b.date[:10], v])


def _history(series: dict[str, list]) -> dict[str, list]:
    return {k: ch for k, pts in series.items() for ch in [history_changes(pts)] if ch}


def _now(series: dict[str, list]) -> dict:
    return {k: (None if pts[-1][2] == MISSING else pts[-1][2]) for k, pts in series.items()}


def history_changes(pts: list[list]) -> list[list]:
    """[[build, date, value], …] -> [[build, date, old, new], …]. A stretch whose source is MISSING
    from the build (Billy's weapon cut from abilities.vdata, builds 5747-5788) is a hole in the data:
    it bridges into one old -> new on the build where the source returned (none if unchanged). An
    absent field (None) is a real state — a stat removed and later restored is two changes with their
    own dates (audit 2026-10-01: bridging those hid 54 item events). MISSING at the end reads as gone."""
    kept = [p for p in pts if p[2] != MISSING]
    if pts and pts[-1][2] == MISSING and kept and kept[-1][2] is not None:
        kept.append([pts[-1][0], pts[-1][1], None])
    out = []
    for prev, cur in zip(kept, kept[1:]):
        if not _same(prev[2], cur[2]):
            out.append([cur[0], cur[1], prev[2], cur[2]])
    return out


def _sort_name(tok: dict[str, str], hero: dict, hid: str) -> str:
    """'#hero_doorman_sort' -> 'Doorman' (localized); heroes without one sort by their name."""
    key = str(hero.get('m_strHeroSortName') or '').lstrip('#').lower()
    return tok.get(key) or loc.hero_name(tok, hid)


def spirit_scaled(hero: dict) -> list[str]:
    stats = hero.get('m_mapScalingStats') or {}
    keys = []
    for c in COLUMNS:
        if c.scaling_stat and c.scaling_stat in stats:
            keys.append(c.key)
    return keys


GROWTH = 's.'                       # series key of what one Spirit Power adds to a stat: 's.EBaseHealthRegen'


def spirit_growth(hero: dict) -> dict[str, float]:
    """{'s.EBaseHealthRegen': 0.08}: what one point of Spirit Power adds to each stat (m_mapScalingStats, flScale:
    mechanics base, spirit_scaling F35). An entry on another stat (Vindicta's reload on weapon power, 2024) is not
    Spirit's."""
    out = {}
    for stat, v in (hero.get('m_mapScalingStats') or {}).items():
        n = _num(v.get('flScale')) if isinstance(v, dict) and v.get('eScalingStat') == 'ETechPower' else None
        if n is not None:
            out[GROWTH + stat] = n
    return out


def scaling_detail(hero: dict) -> dict:
    out = {}
    for stat, v in (hero.get('m_mapScalingStats') or {}).items():
        if isinstance(v, dict):
            out[stat] = _num(v.get('flScale'))
    return out


def snapshots():
    """Yield (build, heroes, abilities) for every build that changed a watched file."""
    last = (None, None)
    for b in tracker.builds():
        if b.build is None:
            continue
        if last != (None, None) and not any(p in b.files for p in WATCH):
            continue
        blobs = tuple(tracker.blob_id(b.commit, p) for p in WATCH)
        if blobs == last or None in blobs:
            continue
        last = blobs
        yield b, cache.vdata_blob(blobs[0]), cache.vdata_blob(blobs[1])


def is_out(hero: dict) -> bool:
    """Can players pick the hero at this build? m_eHeroDevelopmentState since 6711; before it, the flags: not disabled,
    not a silhouette before its release (m_bPrereleaseOnly), not in development unless Hero Labs had it."""
    state = hero.get('m_eHeroDevelopmentState')
    if state is not None:
        return state == 'EHeroDevState_Release'

    def on(key: str) -> bool:
        return str(hero.get(key)).lower() in ('true', '1')
    return not on('m_bDisabled') and not on('m_bPrereleaseOnly') and (
        not on('m_bInDevelopment') or on('m_bAvailableInHeroLabs'))


def with_gone(vals: dict, seen: set[str], no_gun: bool) -> dict:
    """`vals` with every file number (`g.`, `h.`, `s.`) the hero had before and this build's files no longer hold: None
    (gone), or MISSING for a gun's number while the gun itself is cut or borrowed. Without it the last value stayed for
    good: 92 cells showed numbers the files had dropped (Haze's 800 first segment, Graves' -50 build-up; 2026-12-23)."""
    lost = seen - vals.keys()
    return {**vals, **{k: MISSING if no_gun and k.startswith('g.') else None for k in lost}}


COLUMN_FIELDS = {c.path.rsplit('.', 1)[-1] for c in COLUMNS if c.path}   # the last key of every column's field


def grid_role(types: list[str], tok: dict[str, str]) -> str:
    """The hero's role as players know it: the last of its m_eHeroType values (oldest first) that the game's hero grid has a
    name for ("Citadel_HeroGrid_Mystic"). Healer, set on six heroes on 2026-10-30, has none: Dynamo stays a Mystic (owner
    2026-12-24: only the game's categories). The day Valve names it, it counts. '' = no named role ever."""
    named = {k.lower() for k in tok if k.lower().startswith('citadel_herogrid_')}
    roles = [str(t or '').rsplit('_', 1)[-1] for t in types]
    return next((r for r in reversed(roles) if f'citadel_herogrid_{r.lower()}' in named), '')


def build() -> dict:
    t0 = time.time()
    series: dict[str, dict[str, list]] = {}    # hero -> col -> [[build, date, value], ...]
    alt_series: dict[str, dict[str, list]] = {}    # the same for the hero's alt fire (ALT_COLUMNS)
    first_seen: dict[str, list] = {}
    types: dict[str, list[str]] = {}           # hero -> its m_eHeroType, build by build (repeats left out)
    released: dict[str, list] = {}             # hero -> [build, date] it became playable with a gun of its own
    last_heroes: dict = {}
    last_abilities: dict = {}
    last_build = None
    for b, heroes, abilities in snapshots():
        borrowed = borrowed_guns(heroes)
        for hid, hero in heroes.items():
            if not hid.startswith('hero_') or not isinstance(hero, dict) or hero.get('_not_pickable'):
                continue
            kind = str(hero.get('m_eHeroType') or '')
            if types.setdefault(hid, [kind])[-1] != kind:
                types[hid].append(kind)
            vals = evaluate(hero, abilities, b.build, hid in borrowed)
            # the boons of THAT build (Haze: 11 in 2024-08, 35 today): the Boon Rewards card's "max at Boon N" and
            # every per-boon sum in the history are of their own build, not today's count
            vals['boons'] = boons(hero) or None
            # the Advanced switch's file stats, with their own history (a borrowed or cut gun's fields are not the hero's)
            gun_fields = {} if hid in borrowed else weapon_info(hero, abilities)
            files = {**hero_panels.advanced(hero, gun_fields, COLUMN_FIELDS), **spirit_growth(hero)}
            mine = series.setdefault(hid, {})
            files = with_gone(files, {k for k in mine if k[1] == '.'}, not gun_fields)
            for k in files.keys() - mine.keys():
                if k.startswith(GROWTH) and hid in first_seen:      # a stat Spirit began to raise later: "added"
                    mine[k] = [[*first_seen[hid], None]]
            vals.update(files)
            first_seen.setdefault(hid, [b.build, b.date[:10]])
            if gun_fields and is_out(hero):
                released.setdefault(hid, [b.build, b.date[:10]])
            _add_point(mine, vals, b)
            alt = evaluate_alt(hero, abilities, b.build, hid in borrowed)
            if alt is not None or hid in alt_series:
                # no alt fire at this build after one: its numbers are gone (None), not bridged
                _add_point(alt_series.setdefault(hid, {}), alt or {c.key: None for c in ALT_COLUMNS}, b)
        last_heroes, last_abilities, last_build = heroes, abilities, b
    tok = loc.tokens(last_build.commit)
    rows = []
    for hid, hero in sorted(last_heroes.items()):
        if not hid.startswith('hero_') or not isinstance(hero, dict):
            continue
        state = hero.get('m_eHeroDevelopmentState')
        if state not in PLAYABLE_STATES:
            continue
        hs = series.get(hid, {})
        history = _history(hs)
        wid = (hero.get('m_mapBoundAbilities') or {}).get('ESlot_Weapon_Primary')
        alt_id = (hero.get('m_mapBoundAbilities') or {}).get(ALT_SLOT)
        alt_hs = alt_series.get(hid) if alt_id else None
        rows.append({
            'id': hid,
            'name': loc.hero_name(tok, hid),
            'state': 'prerelease' if state == 'EHeroDevState_PreRelease' else 'release',
            'type': grid_role(types.get(hid, []), tok),      # "Marksman"
            'complexity': hero.get('m_nComplexity'),
            # the hero grid's order in the game: the sort name ("The Doorman" sorts under D)
            'sort_name': _sort_name(tok, hero, hid),
            'new_player': str(hero.get('m_bNewPlayerRecommended')).lower() in ('true', '1'),
            'color': hero.get('m_colorUI'),          # the hero's UI colour: the name plate on the heroes index
            'weapon': wid,
            'melee': (hero.get('m_mapBoundAbilities') or {}).get(MELEE_SLOT),
            'weapon_name': loc.plain(loc.entity_name(tok, wid, hid)) if wid else None,
            'first_seen': first_seen.get(hid),
            # its arrival: what the files held of it before was a stand-in (stat_eyes puts no eye on those steps)
            'released': released.get(hid),
            'values': _now(hs),
            'history': history,
            'spirit_scaled': spirit_scaled(hero),
            'scaling': scaling_detail(hero),
            # the game's Weapon / Vitality / Spirit Stats panels (pipeline/hero_panels.py): the stats each lists, the
            # gun's tags and picture, and today's value of every listed stat no column holds
            'panels': hero_panels.panels(hero),
            'gun': hero_panels.gun(hero),
            'panel_values': {k: _round(v, 4) for k, v in hero_panels.own_values(hero).items()},
            # the alt fire's numbers today and their history (ALT_COLUMNS); only a hero that binds one has it
            **({'alt': {'weapon': alt_id, 'values': _now(alt_hs), 'history': _history(alt_hs)}} if alt_hs else {}),
        })
    # the table is as of the newest game build, like Items and Units (it said "build 6742" beside their 6746: the
    # last build that changed a hero file, review 2026-10-05); that build is kept apart
    head = tracker.head_build()
    data = {
        'build': head.build or last_build.build,
        'date': head.date if head.build else last_build.date,
        'unchanged_since': last_build.build,
        'columns': [
            {'key': c.key, 'label': c.label, 'group': c.group, 'pol': c.pol, 'digits': c.digits, 'note': c.note}
            for c in COLUMNS
        ],
        'alt_columns': [
            {'key': c.key, 'label': c.label, 'group': c.group, 'pol': c.pol, 'digits': c.digits, 'note': c.note}
            for c in ALT_COLUMNS
        ],
        'heroes': sorted(rows, key=lambda r: r['name'].lower()),
        # the panels' words from the newest hero build's localization (pipeline/hero_panels.labels)
        'panel_labels': hero_panels.labels(tok, last_heroes),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{len(rows)} heroes, {len(COLUMNS)} columns, {time.time() - t0:.0f}s -> {OUT}')
    return data


if __name__ == '__main__':
    build()
