# Hero stats table

Built by `pipeline/hero_table.py` → `data/tables/heroes.json` → `builders/tables_pages.py`.

Columns follow the original Google Sheet (Damage / Melee / Vitality / Mobility) plus Spirit.
Every column is a pure function of `(hero, primary weapon, level info)` and is evaluated on every
build that changed `heroes.vdata` or `abilities.vdata`; consecutive equal values collapse, so each
cell's history is the list of `[build, date, old, new]` where the value moved. Computed columns
(DPS, max bullet damage, full clip time) get histories too.

| Column | Source |
|---|---|
| Bullet DMG | weapon `m_flBulletDamage` |
| +Bullet DMG / boon | `m_mapStandardLevelUpUpgrades.MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL` |
| Max Bullet DMG | bullet dmg + per-boon × boons (levels with `m_bUseStandardUpgrade`) |
| Bullets / s | burst / (burst × `m_flIntraBurstCycleTime` + `m_flCycleTime`), the gap only when burst > 1: the game waits it after every bullet of a burst, the last too (deadlock-ida-researcher mechanics base, weapon_damage F52 / F56; until 2026-12-22 it was (burst − 1), burst guns read ~20% high). A gun that spins up (`m_flMaxSpinCycleTime` > 0: McGinnis, Victor) counts from that interval, full spin, as the game's own stat does (F53) |
| DPS | bullet dmg × `m_iBullets` × bullets/s (level 1); Max DPS uses max bullet dmg |
| Ammo, Reload | `m_iClipSize`, `m_reloadDuration`; single-bullet reloaders (`m_bReloadSingleBullets`): Reload = `m_flReloadSingleBulletsInitialDelay` + one bullet (the sheet's convention), Full Reload = delay + clip × per-bullet |
| Headshot × | 1 + (weapon `m_flCritBonusStart` − 1) × the hero's `ECritDamageBonusScale` (1 when absent), at a target that takes headshots in full; a gun with `m_bCanCrit` false has none, `—` (mechanics base, crit_headshot F8, F14, F28, F33; until 2026-12-23 it was the gun's number alone: Drifter 1.65 for 1.3575) |
| Bullet speed, ranges | `m_flBulletSpeed`, `m_flRange`, `m_flDamageFalloff{Start,End}Range` ÷ 39.37 |
| Melee | `m_mapStartingStats.E{Light,Heavy}MeleeDamage`, `…BASE_MELEE_DAMAGE_FROM_LEVEL`; with boons the heavy grows by the light step × heavy / light (1.58 × 116 / 50 = 3.67 a boon, mechanics base melee_parry F5; until 2026-12-22 by the light step) |
| Vitality | `EMaxHealth`, `EBaseHealthRegen`, `EBulletArmorDamageReduction`, `ETechArmorDamageReduction`, `ECritDamageReceivedScale`, collision (metres; removed in later builds) |
| Stats few heroes start with (2026-12-23) | `EMeleeResist` (Rem −5), `EDebuffResist` (Mina −8), `EBulletLifesteal` (Graves 8), `EHeroBulletLifestealEffectiveness` and `EHeroSpiritLifestealEffectiveness` × 100 (Rat King 75; a build without the stat reads 100, or every hero had an "added" step) |
| Fire rate bonus (Details) | `EFireRate`: nobody starts with one; the cell holds Spirit's growth (Warden 0.21) |
| Mobility | `EMaxMoveSpeed`, `ESprintSpeed`, `EStamina`, `EStaminaRegenPerSecond`, `ECrouchSpeed`, dash durations |
| Spirit | `MODIFIER_VALUE_TECH_POWER` per boon |

**Growth with Spirit Power** (owner 2026-12-23: Venator's resists stood as dashes while the game's panel says "0%" with a
purple × 0.122): after the number of every stat in the hero's `m_mapScalingStats`, raised as a power is written and without its 0, stands `.122`, what one Spirit Power adds
(`flScale`, three significant digits; `Col.scaling_stat` names the stat). A scaled stat without a starting number reads
0 and sorts as 0; a hero without the growth keeps the dash (the file gives it no such stat). Every build records the growth as
`values["s.<EStat>"]` / `history["s.<EStat>"]` (only `eScalingStat` = ETechPower); `tables_pages.with_growth` moves it
to the row's `grow`, and the cell's history card lists its steps under "Added by one Spirit Power" (`data-grow`).
Warden's `ERoundsPerSecond` 0.008 is Fire Rate's 0.21% said in shots a second, not a second gain (mechanics base,
spirit_scaling F54 / F55): its steps take no eye where the notes gave Fire Rate's.

**Headers** (owner 2026-12-23): `builders/stat_heads.py` is the one table of every column's group, short header ("|" breaks
it into two lines), full name, field and sentence. The header's card (hover, keyboard focus, a tap; the click still
sorts) shows the full name, the exact field in the game files (a computed column: its formula) and what the number
means. A sentence stands only where the mechanics base, the game's localization or plain arithmetic supports it; else
name and field alone. A field new in the files waits under "Details" with its words split until it gets a line there.

**Details** opens eight groups (Fire rate, Charged shot, Bullet, Hit, Spread, Recoil, Handling, Body) and "Not in use": the
columns no hero has a value in today, with their history. A files' column with one number for every hero through the whole
history is left out (`stat_heads.is_constant`; 21 today: `m_flDamageFalloffBias`, `m_flZoomMoveSpeedPercent`,
`EMoveAcceleration`…) and comes back by itself once a build moves it; the two dash distances stay (`KEPT`). A flag reads
yes / no (a dash: the file does not say), a share of 1 a percent.

**A hero's arrival carries no eye**: `released` is the first build where players can pick the hero (`is_out`: Release state,
or before build 6711 not disabled, not pre-release only, not in development unless in Hero Labs) with a gun of its own.
Steps up to that build are the stand-in's numbers turning into the hero's; `stat_eyes.mark_row(since=…)` leaves them
unmarked. A change after it that the notes left out keeps the eye (Drifter's bullet 20.3 → 20.9 a day after his release).

A number the newest files no longer hold is gone (`with_gone`): 92 cells used to keep the last value for good.

**Boons are counted per build** (owner 2026-10-22): every per-boon sum (Max Bullet DMG, Max DPS) uses the boon count
of its own build, and a row's `values.boons` / `history.boons` is that count (no table column): Haze 11 → 14 (2024-09-26)
→ 15 → 19 → 20 → 32 → 33 → 35 (2025-11-21). A Max DPS step on a build where neither the bullet nor its per-boon gain
moved is a change of the boon count.

Game panels (`pipeline/hero_panels.py`, the hero page's Weapon / Vitality / Spirit Stats and Boon Rewards): a row also
carries `panels` (each panel's stat lists from `m_ShopStatDisplay`), `gun` (`m_eWeaponAttributes` tags; the game's
`m_strWeaponImage` picture is not used) and `panel_values` (today's value of every listed stat no column holds, read from
`m_mapStartingStats` the game's way: a 1.0 scale is 0%, Stamina Cooldown = 1 / `EStaminaRegenPerSecond`); the data
has `panel_labels` (stat names `StatDesc_*`, tags `Attribute_EWeaponAttribute_*`, the cards' words, one build's
localization).

Advanced switch (`pipeline/hero_panels.advanced`): every build also records the hero's starting stats (`values.h.<EStat>`)
and the gun's numeric fields (`values.g.<field>`, engine distances ÷ 39.37) that no column reads and no panel lists, with
their history like a column's; the Hero Stats table shows them in the Details groups (`builders/hero_panels.adv_columns`,
`builders/stat_heads.py`); a hero page's "Advanced" links there.

Heroes shown: `m_eHeroDevelopmentState` = Release or PreRelease (the latter marked PRE).

Alt fire (`ESlot_Weapon_Secondary`: Viscous, Shiv, Yamato): a hero row's `alt` = `{weapon, values, history}`
over `alt_columns` — the gun's columns that read the weapon alone (no Max DPS, +Bullet DMG / boon,
+Range / boon) plus Ammo / Shot (`m_iAmmoConsumedPerShot`, what one alt shot takes of the clip); a build without
an alt fire after one reads as removed. The hero page shows it as a compact row under the weapon block's
"Alt fire" line (`hero_page.alt_cells`); the Hero Stats table has its main numbers under Details, Alt fire.

Pairs: a spread penalty `[0, most]` is one column, its most; a recoil's `m_Range` two, least and most
(`hero_panels.pair_fields`). The alternate fire has its own Details group (`tables_pages.with_alt`: the hero row's `alt`)
and its growth per boon (`MODIFIER_VALUE_BASE_BULLET_DAMAGE_FROM_LEVEL_ALT_FIRE`). `tests/test_tables.py` compares the newest
build's files with the table: a number that differs between two heroes is in a column or in the test's list with a reason.

Numbers outside the hero and the gun's block (2026-12-23): the melee ability (`light_every`, `melee_angle`), the jump ability
(`jump`), the gun's ability properties (`windup`, `air_control`, `air_accel`) and the modifier it carries (`hero_gravity`:
the hero's own gravity, not the bullet's `gravity`). A build whose files lack the ability, or a light melee before the attacks
had their block (4330), is `MISSING`, bridged like a cut gun.

Known gaps: Graves' aiming cone and Deadman Danny's charge properties; curves (`m_BulletSpeedCurve`, `m_flBulletGravityScaleOverDistance`) show as yes / no, not point by point. Full Clip (s) of spin-up weapons (McGinnis, Victor) is at full spin too, so the real clip lasts a little longer.
