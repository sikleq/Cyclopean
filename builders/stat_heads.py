"""The Hero Stats table's columns as a reader meets them: group, short header, full name, the field in the game files and,
where it is known, what the number means for a player. The one table of these words (owner 2026-12-23: "in every column
header say what this field is called in the files, and the full name if you shorten it").

A sentence stands only where the mechanics base (`facts`: its facts' ids; a sentence whose fact no longer holds is not
shown, builders/mechanics.py), the game's own localization or plain arithmetic supports it; a field nobody has read in
the code gets its name and field alone. Raw field names are allowed on the page here and only here. A field new in the files has no line below: it waits
under "Details" with its words split (hero_panels.adv_label) and its field."""
from __future__ import annotations

from typing import NamedTuple

from . import mechanics

DETAILS = 'Details'            # a column this table does not know yet
UNUSED = 'Not in use'          # a column no hero has a value in today: its history stays readable


class Head(NamedTuple):
    key: str                   # the column's key in data/tables/heroes.json
    short: str                 # the header; "|" breaks it into two lines
    what: str = ''             # one plain sentence, only when supported (see above)
    field: str = ''            # a computed column's formula; else read from the column (field_of)
    name: str = ''             # the full name when the column has none of its own (the files' columns)
    kind: str = ''             # 'flag': yes / no; 'share': a share of 1 shown as a percent
    facts: str = ''            # the facts `what` stands on: 'topic F1 F2; topic F3' (builders/mechanics.py)


H = Head
# a field of several lines: the formula, then a line per case, its words before a colon (scripts.js tooltip)
_RATE = 'n ÷ (n × m_flIntraBurstCycleTime + m_flCycleTime)\nn = m_iBurstShotCount'
_SPIN = '\nGun that spins up: m_flCycleTime = m_flMaxSpinCycleTime'
_LEVELS = 'boons (levels with m_bUseStandardUpgrade)'

MAIN = (
    ('Weapon', (
        H('dps', 'DPS', 'Damage per second with every bullet hitting the body at close range, reloads not counted.',
          f'm_flBulletDamage × m_iBullets × {_RATE}{_SPIN}', facts='weapon_damage F3 F39 F52 F53'),
        H('dps_max', 'Max DPS', 'DPS with every boon, items not counted.',
          f'(m_flBulletDamage + MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL × {_LEVELS}) × m_iBullets × {_RATE}{_SPIN}',
          facts='weapon_damage F3 F39 F52 F53'),
        H('bullet_dmg', 'Bullet', 'Damage of one bullet or pellet, before boons, items and falloff.'),
        H('bullet_dmg_lvl', '+/boon', 'What each boon adds to a bullet’s damage.', facts='weapon_damage F39'),
        H('bullet_dmg_max', 'Max bullet', 'Damage of one bullet or pellet with every boon.',
          f'm_flBulletDamage + MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL × {_LEVELS}', facts='weapon_damage F39'),
        H('pellets', 'Pellets', 'Pellets in one shot.'),
        H('bps', 'Shots/s', 'Shots per second; a gun that spins up, at full spin.', f'{_RATE}{_SPIN}',
          facts='weapon_damage F52 F53'),
        # a percent of the shots per second; stands here and not in Details (owner 2026-12-23)
        H('fire_rate', 'Fire rate', 'Bonus to shots per second, in percent. No hero starts with one.',
          facts='spirit_scaling F36 F55'),
        H('clip', 'Ammo', 'Shots before a reload.'),                                    # the game's StatDesc_AmmoDesc
        H('reload', 'Reload', 'Time to reload. A gun loaded one bullet at a time: time to the first bullet.',
          'm_reloadDuration\nLoaded one by one (m_bReloadSingleBullets): m_flReloadSingleBulletsInitialDelay + m_reloadDuration',
          facts='weapon_damage F44'),
        H('reload_full', 'Full reload', 'Time to fill an empty clip.',
          'm_reloadDuration\nLoaded one by one (m_bReloadSingleBullets): m_flReloadSingleBulletsInitialDelay + '
          'm_reloadDuration × m_iClipSize', facts='weapon_damage F44'),
        H('headshot', 'Headshot', 'What a headshot multiplies the damage by. A dash: the gun has no headshots.',
          '1 + (m_flCritBonusStart − 1) × ECritDamageBonusScale\nNo headshots: m_bCanCrit = false',
          facts='crit_headshot F8 F28'),
        H('bullet_speed', 'Speed', 'How many metres a bullet flies in a second.', 'm_flBulletSpeed ÷ 39.37'),
        H('falloff_start', 'Falloff', 'Up to this distance a bullet deals its full damage.', facts='weapon_damage F3'),
        H('falloff_end', 'Falloff end', 'From this distance on a bullet deals its least damage.', facts='weapon_damage F3'))),
    ('Melee', (
        H('light_melee', 'Light', 'Damage of a light melee hit, before boons and items.'),
        H('melee_lvl', '+/boon', 'What each boon adds to light melee; heavy melee grows in the same proportion.',
          facts='melee_parry F5'),
        H('heavy_melee', 'Heavy', 'Damage of a heavy melee hit, before boons and items.'))),
    ('Vitality', (
        H('hp', 'HP', 'Starting health, before boons and items.', facts='hero_stats_growth F1'),
        H('hp_lvl', '+/boon', 'Health each boon adds.'),
        H('hp_regen', 'Regen', 'Health restored every second.', facts='hero_stats_growth F19'),
        H('bullet_resist', 'Bullet res', 'How much less bullet damage the hero takes; below zero, how much more.',
          facts='resist_stacking F2 F9'),
        H('bullet_resist_lvl', '+/boon', 'Bullet resist each boon adds.', facts='resist_stacking F2 F9'),
        H('spirit_resist', 'Spirit res', 'How much less spirit damage the hero takes; below zero, how much more.',
          facts='resist_stacking F3 F9'),
        H('spirit_resist_lvl', '+/boon', 'Spirit resist each boon adds.', facts='resist_stacking F3 F9'),
        H('melee_resist', 'Melee res', 'How much less melee damage the hero takes; below zero, how much more.',
          facts='resist_stacking F6 F9'),
        H('debuff_resist', 'Debuff res', 'How much shorter debuffs on the hero last; below zero, how much longer.',
          facts='status_effects F24 F27'),
        H('headshot_taken', 'HS taken', 'Scales the extra damage of a headshot on this hero: 1 is all of it, 0.45 is 45%.',
          facts='crit_headshot F8 F9'),
        H('bullet_lifesteal', 'Bullet LS', 'Share of bullet damage the hero gets back as health without any item.',
          facts='healing_lifesteal F12 F15'),
        H('bullet_ls_eff', 'BLS eff.', 'How much of its bullet lifesteal the hero gets: at 75% a quarter is lost.',
          facts='healing_lifesteal F12 F14'),
        H('spirit_ls_eff', 'SLS eff.', 'How much of its spirit lifesteal the hero gets: at 75% a quarter is lost.',
          facts='healing_lifesteal F13 F14'))),
    ('Mobility', (
        H('move', 'Move', 'Movement speed without sprint, before items.', facts='hero_stats_growth F23'),
        H('sprint', 'Sprint', 'Sprint speed, before items.', facts='hero_stats_growth F28'),
        H('stamina', 'Stamina', 'Stamina points the hero starts with.'),
        H('stamina_regen', 'Stam. regen', 'Stamina points restored per second: 0.222 is one in 4.5 seconds.',
          facts='hero_stats_growth F33'),
        H('crouch', 'Crouch', 'Speed while crouched.'),
        H('ground_dash', 'Dash', 'How long a ground dash takes.'),
        H('air_dash', 'Air dash', 'How long an air dash takes.'))),
    ('Spirit', (H('spirit_lvl', '+/boon', 'Spirit Power each boon adds.'),)),
)

DETAIL = (
    ('Fire rate', (
        H('cycle', 'Interval', 'Time from one shot to the next; for a burst, the pause after it.',
          facts='weapon_damage F55 F56'),
        H('full_clip', 'Clip|time', 'Time to fire a full clip.', 'm_iClipSize ÷ shots per second (Shots/s)'),
        H('burst', 'Burst|size', 'Bullets in one burst.'),
        H('burst_cycle', 'Burst|gap', 'Time from one bullet of a burst to the next.', 'm_flIntraBurstCycleTime',
          facts='weapon_damage F56'),
        H('g.m_bIsSemiAuto', 'Semi|auto', name='Semi-automatic', kind='flag'),
        H('g.m_flRecycleTime', 'Recycle|time', name='Recycle Time (s)'),
        H('windup', 'Windup|time', '', 'm_mapAbilityProperties.WindUpTime of the gun’s ability'),
        H('g.m_bSpinsUp', 'Spins|up', 'The gun gets faster the longer it fires.', name='Spins Up', kind='flag',
          facts='weapon_damage F21'),
        H('g.m_flMaxSpinCycleTime', 'Full spin|interval', 'Time between shots once the gun is at full spin.',
          name='Full-Spin Fire Interval (s)', facts='weapon_damage F53'),
        H('g.m_flSpinIncreaseRate', 'Spin-up|rate', name='Spin-up Rate'),
        H('g.m_flSpinDecayRate', 'Spin-down|rate', name='Spin-down Rate'))),
    ('Charged shot', (
        H('g.m_bChargesUp', 'Charges|up', 'The gun has a charged shot.', name='Charges Up', kind='flag',
          facts='melee_parry F64'),
        H('g.m_flChargeUpTime', 'Charge|time', name='Charge-up Time (s)'),
        H('g.m_flChargedBulletDamage', 'Bullet', name='Charged Bullet Damage'),
        H('g.m_flChargedBulletSpeed', 'Speed', name='Charged Bullet Speed (m/s)'),
        H('g.m_flChargedBulletGravityScale', 'Gravity', name='Charged Bullet Gravity'),
        H('g.m_iChargedAmmoConsumedPerShot', 'Ammo|a shot', name='Charged Ammo per Shot'),
        H('g.m_flFireAtChargePercent', 'Fires at|charge', name='Fires at Charge (%)'))),
    ('Melee hit', (
        H('light_every', 'Light|interval', 'Time from the start of one light melee hit to the next.',
          'm_mapAttacks.EAttackType_Light.m_flCooldownOnHit of the melee ability', facts='melee_parry F37 F78'),
        H('melee_angle', 'Half|angle', 'Half the angle of the cone a melee hit reaches: 30 is a cone of 60°.',
          'm_mapAbilityProperties.MeleeHalfAngle of the melee ability', facts='melee_parry F39'))),
    ('Alt fire', (                                     # the gun bound to ESlot_Weapon_Secondary: Shiv, Viscous, Yamato
        H('a.dps', 'DPS', 'DPS of the alternate fire.', f'm_flBulletDamage × m_iBullets × {_RATE}, of the alternate fire’s gun'),
        H('a.bullet_dmg', 'Bullet', 'Damage of one bullet of the alternate fire.', 'm_flBulletDamage of the alternate fire’s gun'),
        H('alt_dmg_lvl', '+/boon', 'What each boon adds to a bullet of the alternate fire.', facts='weapon_damage F12'),
        H('a.bps', 'Shots/s', 'Shots of the alternate fire per second.', f'{_RATE}, of the alternate fire’s gun'),
        H('a.ammo_shot', 'Ammo|a shot', 'Ammo one shot of the alternate fire takes.', 'm_iAmmoConsumedPerShot of the alternate fire’s gun',
          facts='weapon_damage F60'),
        H('a.bullet_speed', 'Speed', 'How many metres a bullet of the alternate fire flies in a second.',
          'm_flBulletSpeed ÷ 39.37 of the alternate fire’s gun'))),
    ('Bullet', (
        H('bullet_radius', 'Radius'),
        H('g.m_flBulletRadiusVsWorld', 'Radius|vs world', name='Bullet Radius vs World (m)'),
        H('gravity', 'Gravity'),
        H('g.m_bUseBulletGravityScaleCurve', 'Gravity|curve', name='Gravity Changes over Distance', kind='flag'),
        H('lifetime', 'Lifetime'),
        H('range', 'Max|range', 'How far the gun reaches, before items.', facts='weapon_damage F58'),
        H('range_lvl', 'Range|/boon', 'Gun range each boon adds.'),
        H('g.m_flBulletSpeedRandomFactor', 'Speed|random', name='Bullet Speed Random Factor'),
        H('g.m_bUseBulletSpeedScaleCurve', 'Speed|curve', name='Speed Changes over Distance', kind='flag'),
        H('g.m_flBulletCreationDelay', 'Launch|delay', name='Bullet Creation Delay (s)'),
        H('g.m_flBulletWhizDistance', 'Whiz|distance', name='Bullet Whiz Distance (m)'),
        H('g.m_iSplitShotsMax', 'Split|shots', name='Split Shots, Most'),
        H('g.m_flSplitShotAngles', 'Split|angle', name='Split Shot Angle (°)'),
        H('g.m_flBulletFirstSegmentMinLength', '1st part|length', name='Bullet First Segment Min Length (m)'))),
    ('Hit', (
        H('g.m_flDamageFalloffEndScale', 'Damage|far', 'Share of the damage left from the Falloff end distance on.',
          name='Damage at Falloff End (%)', kind='share', facts='weapon_damage F3'),
        H('g.m_bCanCrit', 'Can|headshot', 'At no, the gun has no headshots.', name='Can Headshot', kind='flag'),
        H('g.m_flCritBonusEnd', 'Headshot|far', 'The gun’s own headshot multiplier at long range.',
          name='Headshot Multiplier (far)', facts='crit_headshot F5'),
        H('g.m_flPenetrationPercent', 'Pierce', 'Share of its damage a bullet keeps for each next target it goes through.',
          name='Penetration (%)', facts='weapon_damage F37'),
        H('g.m_bHitOnceAcrossAllBullets', 'Pellets|as one', 'The pellets of a shot count as one hit and do not add up.',
          name='One Hit across All Pellets', kind='flag', facts='crit_headshot F36'),
        H('g.m_flExplosionRadius', 'Blast|radius', name='Explosion Radius (m)'),
        H('g.m_flExplosionDamageScaleAtMaxRadius', 'Blast|edge dmg', name='Explosion Damage at Max Radius (%)', kind='share'),
        H('g.m_bAllowExplosionToCollectGold', 'Blast|gets souls', name='Explosion Can Collect Souls', kind='flag'),
        H('g.m_iBulletsToFullyClaimOrb', 'Bullets|per orb', 'Bullets it takes to claim a soul orb.', name='Bullets to Claim an Orb',
          facts='souls_troopers F36'),
        H('g.m_flDamageForce', 'Damage|force', name='Damage Force'))),
    ('Spread', (
        H('spread', 'Base', 'How far bullets stray from the aim, before firing adds more.', facts='weapon_damage F32 F48'),
        H('g.m_StandingSpread', 'Standing', name='Standing Spread'),
        H('g.m_AimingShootSpreadPenalty', 'Firing|most', 'The most that firing can add to the spread.',
          'm_AimingShootSpreadPenalty, the second number', name='Firing Spread, Most (°)', facts='weapon_damage F46'),
        H('g.m_StandingShootSpreadPenalty', 'Standing|firing', '', 'm_StandingShootSpreadPenalty, the second number',
          name='Standing Firing Spread, Most'),
        H('g.m_AimingMoveSpreadPenalty', 'Moving|aimed', '', 'm_AimingMoveSpreadPenalty, the second number',
          name='Aiming Move Spread, Most'),
        H('g.m_StandingMoveSpreadPenalty', 'Moving|standing', '', 'm_StandingMoveSpreadPenalty, the second number',
          name='Standing Move Spread, Most'),
        H('g.m_flShootSpreadPenaltyPerShot', 'Per|shot', 'Share of the most firing spread that each shot adds: 0.2 is a fifth.',
          name='Spread per Shot', facts='weapon_damage F46'),
        H('g.m_flShootSpreadPenaltyDecay', 'Recovery', 'How fast the firing spread fades, in degrees a second.',
          name='Firing Spread Recovery (°/s)', facts='weapon_damage F47'),
        H('g.m_flShootSpreadPenaltyDecayDelay', 'Recovery|delay', 'Pause after the last shot before the firing spread fades.',
          name='Firing Spread Recovery Delay (s)', facts='weapon_damage F47'),
        H('g.m_bFirstShotPerfectAccuracy', '1st shot|exact', 'The first shot flies with no spread.',
          name='First Shot Perfect Accuracy', kind='flag', facts='weapon_damage F48'),
        H('g.m_flSpreadPenaltyDecay', 'Penalty|recovery', 'How fast a spread penalty fades, in degrees a second.',
          name='Spread Penalty Recovery (°/s)', facts='weapon_damage F34'),
        H('g.m_flSpreadPerShot', 'Per shot|(other)', name='Spread per Shot, Other Field'),
        H('g.m_flSpreadDecay', 'Recovery|(other)', name='Spread Decay, Other Field'),
        H('g.m_flPelletScatterFactor', 'Pellet|pattern', 'Size of the fixed pellet pattern: more is wider.',
          name='Pellet Pattern Size', facts='weapon_damage F49'),
        H('pellet_spread', 'Pellet|random', 'How much of the spread is added to each pellet at random.',
          facts='weapon_damage F49'),
        H('g.m_bApplySpreadToFirstPellet', '1st pellet|strays', 'The first pellet strays at random too.',
          name='Spread on the First Pellet', kind='flag', facts='weapon_damage F49'),
        H('g.m_bUsesSpreadPattern', 'Ring|pattern', 'Extra pellets fly in a ring, not at random.',
          name='Uses a Spread Pattern', kind='flag', facts='weapon_damage F50'),
        H('g.m_flScatterYawScale', 'Sideways|scale', 'Stretches the pellets’ scatter sideways.',
          name='Scatter Yaw Scale', facts='weapon_damage F50'))),
    ('Recoil', (
        H('g.m_VerticallRecoil.least', 'Vertical|least', '', 'm_VerticallRecoil.m_Range, the smaller number', name='Vertical Recoil, Least'),
        H('g.m_VerticallRecoil.most', 'Vertical|most', '', 'm_VerticallRecoil.m_Range, the larger number', name='Vertical Recoil, Most'),
        H('g.m_HorizontalRecoil.least', 'Sideways|least', '', 'm_HorizontalRecoil.m_Range, the smaller number', name='Horizontal Recoil, Least'),
        H('g.m_HorizontalRecoil.most', 'Sideways|most', '', 'm_HorizontalRecoil.m_Range, the larger number', name='Horizontal Recoil, Most'),
        H('g.m_flRecoilSpeed', 'Speed', name='Recoil Speed'),
        H('g.m_flRecoilRecoverySpeed', 'Recovery', name='Recoil Recovery Speed'),
        H('g.m_flRecoilRecoveryDelayFactor', 'Recovery|delay', name='Recoil Recovery Delay Factor'),
        H('g.m_flRecoilShotIndexRecoveryTimePerShot', 'Shot|recovery', name='Recoil Shot Index Recovery Time per Shot (s)'),
        H('g.m_flVerticalPunch', 'Vertical|punch', name='Vertical Punch'),
        H('g.m_flVerticalAimBias', 'Vertical|bias', name='Vertical Aim Bias'))),
    ('Handling', (
        H('g.m_flShootMoveSpeedPercent', 'Move on|firing', name='Move Speed while Shooting (%)', kind='share'),
        H('g.m_bCanZoom', 'Can|zoom', name='Can Zoom', kind='flag'),
        H('g.m_flZoomFOV', 'Zoom|FOV', name='Zoom Field of View (°)'),
        H('g.m_flZoomFOV_Relative', 'FOV|change', name='Zoom Field of View, Relative (°)'),
        H('g.m_flIronSightsTime', 'Sights|time', name='Iron Sights Time (s)'),
        H('g.m_bReloadSingleBulletsAllowCancel', 'Reload|cancel', name='Bullet-by-Bullet Reload Can Be Cancelled', kind='flag'),
        H('g.m_nLowAmmoIndicatorThreshold', 'Low ammo|mark', name='Low Ammo Indicator Threshold'))),
    ('Body', (
        H('h.EGroundDashDistanceInMeters', 'Dash|distance', 'How far a ground dash goes.', name='Ground Dash Distance (m)'),
        H('h.EAirDashDistanceInMeters', 'Air dash|distance', 'How far an air dash goes.', name='Air Dash Distance (m)'),
        H('collision_r', 'Body|radius'),
        H('collision_h', 'Body|height'),
        H('hero_gravity', 'Hero|gravity', 'How much the gravity that pulls the hero is changed: −25 leaves three quarters of it.',
          'm_flGravityChange of modifier_hero_gravity, on the gun’s ability', facts='hero_stats_growth F61'),
        H('jump', 'Jump|speed', '', 'm_mapAbilityProperties.VerticalSpeed of the jump ability, ÷ 39.37'),
        H('air_control', 'Air|control', '', 'm_mapAbilityProperties.AirControlPercent of the gun’s ability'),
        H('air_accel', 'Air|accel.', '', 'm_mapAbilityProperties.AirControlAccelPercent of the gun’s ability'),
        H('step_h', 'Step|height'),
        H('tunnels', 'In|tunnels', kind='flag'),
        H('slippery', 'Slip|resist'),
        H('h.EBuildUpRate', 'Build-up|rate', name='Build-up Rate'))),
)

GROUPS = MAIN + DETAIL
HEADS = {h.key: h for _, hs in GROUPS for h in hs}
DETAIL_GROUPS = frozenset(g for g, _ in DETAIL) | {UNUSED, DETAILS}
# one number for every hero, and worth a column all the same: the dash times beside them say little without it
KEPT = frozenset({'h.EGroundDashDistanceInMeters', 'h.EAirDashDistanceInMeters'})


def field_of(key: str, paths: dict[str, str]) -> str:
    """The column's name in the game files: a computed column's formula, a files' column's own key, else the last key of
    the path it reads; '' only for a column no line and no path knows."""
    head = HEADS.get(key)
    if head and head.field:
        return head.field
    return key[2:] if key[1:2] == '.' else paths.get(key, '').rsplit('.', 1)[-1]


def is_constant(key: str, heroes: list[dict]) -> bool:
    """A files' column with one number for every hero through the whole history says nothing: it is left out of the table
    (an absent field counts as the 0 others write). It comes back by itself once a build moves it."""
    if key[1:2] != '.' or key in KEPT:
        return False
    ever = {(h.get('values') or {}).get(key) for h in heroes}
    ever |= {v for h in heroes for s in (h.get('history') or {}).get(key) or () for v in s[2:4]}
    said = ever - {None}
    return len(said) <= 1 and (None not in ever or said <= {0})


def described(col: dict, paths: dict[str, str]) -> dict:
    """The column with its short header, full name, field and sentence (render_table draws the header's card of them)."""
    head = HEADS.get(col['key'])
    return {**col, 'short': head.short if head else col.get('short'),
            'label': (head.name if head else '') or col['label'], 'kind': head.kind if head else '',
            'field': field_of(col['key'], paths),
            'what': head.what if head and mechanics.holds(head.facts, f'Hero Stats {head.key}') else ''}
