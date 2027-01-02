# Data sources

## 1. Game files — SteamTracking/GameTracking-Deadlock

- Cloned into `vendor/GameTracking-Deadlock` (ignored by git). `pipeline.tracker.sync()` fast-forwards it.
- Each commit = one build; subject starts with the build number (`6711 | 7422 files | …`).
  A build number can appear in two commits — pages are then named `6711`, `6711-2`.
- Balance data: `game/citadel/pak01_dir/scripts/*.vdata` (KV3 text). Compiled files already contain
  inherited fields — `_base` / `_multibase` are references only, no inheritance to resolve.
  Templates carry `_not_pickable` and are hidden on the site.
- Localization: `game/citadel/resource/localization/<group>/<group>_english.txt`.
  - hero names: `citadel_gc_hero_names` (`hero_x:n`)
  - ability / weapon names: `citadel_heroes` (key = ability id)
  - item names: `citadel_gc_mod_names`
  - property labels: `<Prop>_label`, `_postfix`, `_prefix` (`citadel_attributes`, `citadel_heroes`)
  - hero stat labels: `StatDesc_<Stat>` (exceptions in `pipeline/semantics.py`)
  - unit names: `m_sLocUnitName` → `citadel_main`
- Name lookups beyond the plain localization keys:
  - `loc.loc_base` (`pipeline/loc.py`): a gun filed as an ability (`ability_deadpack_primary_weapon_charge`) takes the
    hero's `citadel_weapon_<code>_set` text; a `pickup_*` entry takes its key without the prefix (`artist_drawing_mystic`
    = "Mystic Sketch").
  - `data/overrides/unit_names.json`: summons with no text take the name of the ability that makes them (strokeblocker
    = "Living Ink"; chess bishop / queen = "Setup Bishop" / "Develop Queen").
  - Violet's sketch pickups (`pickup_<hero code>_*`, `pipeline/game_map.pickup_owner`) are on her page after her
    abilities, not in Game › Pickups (owner 2026-10-21).
  - `data/overrides/game_systems.json`: names for the hideout
    crate ("Tough Crate (Hideout)"), the sketch template and `citadel_ability_zip_line` ("Zip Line": its only text is the
    status "Knocked off Zipline"). `builders/common.py:ids_to_names` takes these hand names first for ability ids.
  - `builders/common.py:sub_part_name`: a nameless `_trigger` / `_cancel` / `_teleport` / `_recast` part reads
    "<parent> · trigger".
- Assets: `game/citadel/pak01_dir.txt` (every packed file with CRC) → model / VFX / sound / UI changes.
- Console variables: `DumpSource2/convars.txt` → `citadel_*` defaults (respawn times, bounties, new toggles).
- Protocol: `Protobufs/*.proto` → network and game-coordinator message fields (6810 removed
  `is_high_skill_range_party` from the party message).
- Binary strings: `game/citadel/bin/win64/{client,server,host}_strings.txt`, `game/bin/win64/engine2_strings.txt`
  → text strings that came into / left the binaries (class names, keys, log texts).
- Functions of the binaries: not in the tracker. `data/dll_changes.json` is a copy of a per-build function diff of
  client.dll / server.dll (downloaded by Steam manifest, compared function by function), imported by hand with
  `tools/import_dll_summary.py`.
- How long before a Fixed note line the bug was first reported: `data/fix_reports.json`, {update: {line: days}}, imported
  by hand with `tools/import_fix_reports.py` from a private reading of the game's forum (two readers must both be sure
  that the report and the line are one misbehaviour, in the replies too, with no limit on how old the report is; a report
  of the update's own day does not count). The site keeps the number only: no link, thread or player's words (owner
  2026-11-03).
- What Valve developers wrote on the forum (temporary tab, owner 2026-12-20): `data/dev_posts.json`, a list of posts,
  newest first (`id`, `thread`, `href` from the forum's root, `title`, `author`, `date` as the forum gives it, `forum`,
  `text` without quotes of other people, `fix`: `fixed` / `coming` / ''), imported by hand with
  `tools/import_dev_posts.py` from the same private reading (a daily check of each developer's recent posts and an
  older copy of Bug Reports); the fix mark is read again from the developer's own words at every import. Only
  developers' words; a broken post or an empty reading stops the import.
- What they wrote in the game's Discord (the same tab, owner 2026-12-29): `data/discord_posts.json`, newest first (`id`,
  `channel`, `channel_id`, `topic` of a Discord thread, `href`, `author`, `date` in Valve's zone, `text`, `fix`). Two steps
  by hand: `tools/fetch_discord_archive.py` keeps a local copy of The Deadlock Observatory's public archive
  (`vendor/discord_devs.json`, not in git; one page every two seconds, a later run asks only for the new), then
  `tools/import_discord_posts.py` writes the site's file without chatter (`says_something`: eight words or more, or a
  word of the game or a number); a time mark of Discord (`<t:…>`) becomes a date in UTC.
  The page credits the archive; its author may ask to stop: delete the file.
- Seasonal events: `game/citadel/pak01_dir/events/events.vdata` → `data/events.json` (`pipeline/events.py`): start,
  Valve's test start, end, must be owned. The event's reward list (`events/halloween_2026.vdata_inc`) is not dumped by
  the tracker.

Units: Source units → metres ÷ 39.37 (hero stats in `m_mapStartingStats` are already in m, m/s).

Noise excluded from diffs: `m_PopularItems` (pick rates, change every build), Street Brawl draft
buckets, bot difficulty, HUD button hints, spline tangents, recoil seeds.

### 1b. Predecessor tracker — Lifeismana/Deadlocked (archived)

- Cloned into `vendor/Deadlocked`. Same layout, builds 4243 (2024-06-06) … 5044; `tracker.builds()` puts its
  builds older than GameTracking's first build in front, each `Build` carries `repo` ('pre' / 'main').
- Builds 5034–5043 have no vdata (only the asset list and localization): a missing file means "no data",
  the next build is compared with the LAST KNOWN version (`history.last_known`).
- Localization lived in `game/citadel/resource/citadel_english.txt` (single file) and
  `pak01_dir/resource/localization/…` before the current layout; `loc.diff` compares tokens across all
  files so tokens that moved between files are not reported.
- Token files sometimes write `"key""value"` with no gap (`InlineAttribute_BonusMoveSpeed`,
  `viscous_gootapult` = Splatapult); `loc.parse` accepts it. Parsed files are cached per blob under
  `.cache/<loc.LOC_CACHE>/` — bump `LOC_CACHE` whenever `parse` changes.
- Ability text: `{g:citadel_inline_attribute:'SpiritDPS'}` prints `InlineAttribute_SpiritDPS`
  ("spirit damage over time"); `{g:citadel_binding:'MoveForward'}` is a key, shown as `[Move Forward]`;
  a value that already ends in the template's unit is not doubled (`+{s:Radius}m` with `2m` → `+2m`).
- Patches of May 2024 (before build 4243) still have no game data.

## 2. Official patch notes

- Steam News API: `ISteamNews/GetNewsForApp/v2/?appid=1422450&feeds=steam_community_announcements`,
  BBCode, from 2024-10-24 → `data/notes/steam.json` (merged, never shrinks).
- Edits of a post after it is out: `pipeline/post_edits.py` → `data/notes/edits.json` (old line, new line, the day we saw it).
  Steam gives the time of the last edit, never the old text, so an edit made before our first fetch is unknown. The update
  workflow compares the five newest posts with the stored text every 15 minutes (`tools/new_steam_posts.py`). The patch page has
  them in the tab "Post edits".
- Forum `forums.playdeadlock.com/forums/changelog.10/` (all changelogs from May 2024) sits behind a
  browser challenge: threads were imported verbatim with a real browser into `data/notes/forum/<date>[-n].txt`
  (line 1 title, line 2 URL, then the text). Author follow-ups are appended after `[ Follow-up <date> ]`;
  threads whose first post only linked to Steam carry the Steam text after a `Source: Steam News …` line.
  Steam and forum copies of the same notes are de-duplicated (±2 days, ≥50% identical lines).
- Marketing posts (hero reveals, events) are stored as title + link only — they are not changelogs and
  are not republished. One rule tells them apart for the text we keep and for the windows that open
  (`news.is_changelog_post`): five change lines, or one under a dated "Update / Patch / Hotfix" title ("Minor Update -
  11-30-2026" has three and was lost as a reveal until 2026-12-29).
- **Big update pages** (playdeadlock.com/cityneversleeps, /oldgods) ARE changelogs, laid out as a
  designed page: the HTML holds only the title, the words live in a webpack chunk
  `<slug>_english.json` (found via `main.js` → chunk id, `manifest.js` → content hash, which changes
  when Valve edits the text). `python tools/fetch_update_page.py <slug>` fetches it and writes
  `data/notes/forum/<date>.txt` by the rules in `data/overrides/update_pages.json`: the "Additional
  Update Notes" verbatim, feature cards as "Title: Body", lore (landmark stories, monster bios,
  taglines) only as name lists. City Never Sleeps: 195 lines (it had 2). Old Gods, New Blood (2026-01)
  has the same layout and is not imported yet.
- Checked against the forum's thread list on 2026-10-01 (82 threads): the only missing one was
  "09-29-2026" (11 interface lines after the City Never Sleeps link) → `2026-09-29-2.txt`. A changelog
  titled only by a date next to an announcement takes its name ("City Never Sleeps · 09-29-2026").

## 3. Icons — local game VPK

- `tools/extract_icons.py` runs Source2Viewer-CLI (`CYCLOPEAN_VRF`, or a copy in `vendor/vrf/`, or PATH) on
  `…/Deadlock/game/citadel/pak01_dir.vpk` (`CYCLOPEAN_VPK`) → PNG/SVG → WebP in `icons/`, keyed by entity id.
- It runs by itself (2026-12-15): `tools/watch_tracker.ps1` (`Update-Icons`) starts it once per pair (installed
  `steam.inf` ClientVersion, tracker HEAD) when Steam is not mid-update, no game runs and main is clean and in sync;
  on a green `pytest` it commits and pushes only `icons/` (`data: icons build N`). A failed run is remembered in
  `%LOCALAPPDATA%\cyclopean\icons_failed.txt` and not repeated until a build changes; the tracked files of `icons/` go back
  to HEAD, so the task never waits for its own leftovers (a failed push keeps the commit). The commit is
  `tools/publish_icons.ps1`, its output in `icons_git.log` (2026-12-24: without a console and with its output not in a file
  the pre-commit secret scanner crashed, and the log said "committed and pushed" with no commit). A re-encode of an unchanged
  picture is skipped (`_same_pixels`, tolerance 16 levels) so a new libwebp does not rewrite hundreds of files.
- `icons/build.json` (written by the extractor) is the game build the pictures were cut from. While it is older than
  the data's build, and by at most 3 days, `tests/test_vis_art.py` does not demand the new hero's art (Steam has not
  updated the maintainer's PC yet; `pipeline/icon_state.py`); the watcher fetches it when the game updates. Equal builds,
  or a lag over 3 days, is strict again, so a really lost picture still turns CI red (2026-12-15).
- Which images to take comes from the tracker clone's vdata, so the script pulls the tracker first (`--no-sync`
  skips it): a clone left at 2026-10-16 had no Nurse Harrow, her abilities stayed without icons and CI was red for
  three builds (2026-10-21). The game folder itself is kept current by Steam.
- vdata `panorama:"file://{images}/<p>.psd"` → VPK `panorama/images/<p>_psd.vtex_c`; `.svg` → `.vsvg_c`.
- `-f` is a case-sensitive prefix; `heroes/` root is passed as a file list (the folder also has 1.7 GB of backgrounds).
- **Never** pass `--vpk_cache`: it writes a manifest into the game folder.
- Source2Viewer-CLI 19.2 and 20.0 stop on every texture of Valve's newer compiler (an unknown KV3 value type 26 in
  the RED2 edit-info block; first seen with the heroes released 2026-10-14). `extract_icons._vrf` therefore also
  copies the filtered files as packed into `.cache/vpk_compiled/`, and `decode_unread` decodes every texture the CLI
  left without a PNG (or with one from an earlier run) with `tools/vtex.py` — our own minimal reader of the DATA block
  and mips (BGRA/RGBA; DXT1, DXT5, BC4, BC5 and BC7 through Pillow, BC4 as one channel and BC5 as three (Pillow's
  modes L and RGB); embedded PNG/JPEG/WebP; YCoCg DXT5 when the edit info names it; LZ4 mips when the `lz4` module is
  there (it is in `requirements.txt`), a mip whose packed size equals its full size is read as stored). Any decoding
  error (lz4's LZ4BlockError, Pillow's decompression-bomb guard, a MemoryError) is raised as ValueError. It matched the
  CLI's PNG for all 789 readable textures of the icon folders (±3 per channel). The CLI's `exceptions.txt` is written
  into `.cache/` (cwd), not the repo root.
- Missing icons must be allow-listed with a reason in `data/overrides/missing_icons.json`, otherwise the tool exits 1.
- The shop's look and sounds (page art, paper cards, tab shapes, `ui_shop_*` mp3) come the same way from
  `tools/extract_shop_assets.py` → `icons/shop/`, `sounds/shop/` (see `docs/shop.md`).
- The tool is run by hand (CI has no VPK): after a hero's release re-run it — the final art replaces the
  pre-release stand-in (Rat King kept his placeholder crop for two days, 2026-10-03). `validate_data.py`
  warns when a released hero still has its card art allow-listed as missing. Re-encoding gives new bytes
  for unchanged pictures: commit only the files whose pixels changed. Lossy re-encodes differ by ±1–14 per
  channel; compare decoded pixels and keep only files where more than 0.2 % of pixels moved by more than 40.
- A hero picture that is only the hero's name in plain letters on an empty canvas (heroes in development: DRUID,
  SWAN…) is no art: `name_placeholder` (under 0.5 % of its opaque pixels coloured, opaque pixels under 25 % of the
  canvas) drops it from the manifest, and it must be allow-listed in `missing_icons.json`. `tests/test_vis_art.py`
  fails when an allow-listed key is in the manifest (a stale entry), when a released hero (heroes table
  `state == 'release'`) has neither a portrait in the manifest nor an allow-listed reason for it, or when a released
  hero's Signature ability has no icon.
- Removed entities: the image path from the last build they existed in is used if the file is still packed
  (`historical_icons`). Placeholders are skipped: an ability borrowing art that belongs to another entity today
  (heroes in development used Nano's icons) or generic art (`weapon_damage`); art in `hud/abilities/<hero>/`
  always belongs to that hero's abilities.
- A few removed-entity images no longer packed anywhere come from `data/overrides/external_icons.json`
  (copies of the game files extracted by deadlock-api; downloaded once with the user's approval).
- Unit role marks (`data/overrides/unit_icons.json`): a unit type that shares its class portrait with other types
  gets a role mark. A rule takes an optional third column, an image under `panorama/images/` (new extractor prefixes
  `builds/citadel_build_tag_` and `hud/world_space/hero_info_panel_ultready_boss_`). `extract_icons.marked_art` writes
  one SVG per type, `icons/units/_class/<portrait>-<mark>.svg`: the class portrait (the stored WebP) and the mark (an
  SVG as it is, a raster cut to its art, at most 96px WebP) as data: URIs. The mark sits in the top-right corner
  on a dark disc (`MARK_DISC` 34% of the side; the mark `MARK_BOX` 24%, owner 2026-10-21: 42% hid the portrait),
  ringed by its own alpha grown by `MARK_OUTLINE`
  (feMorphology on SourceAlpha: black, no colour of ours). The Trooper, Medic Trooper and Melee Trooper take the build
  browser's role tags `citadel_build_tag_weapon`, `_healing` and `_melee`; the zipline trooper `hud/zipline_icon`; the
  Guardian `hero_info_panel_ultready_boss_tier1` (I) and the Base Guardian `hero_info_panel_ultready_boss_barracks`
  (IV). Types with their own portrait get none. A rule image that is a flat HUD mark (source under `hud/`, `minimap/`,
  `getting_started/` or `upgrades/`: `FLAT_SOURCES`) is stored under `icons/units/_mark/`; a painted portrait under
  `icons/units/_class/` (`unit_art_dir`).

## 4. Reference

- `docs/reference/hero-stats-sheet.md` — the original Google Sheet columns and the file fields behind them.
- `data/reference/stat_icons.json` — CSS class → stat icon path in the VPK.

## The map (read by the page, not by the build)

Our map project publishes on three GitHub Pages sites; any page may read them (`Access-Control-Allow-Origin: *`).

| What | Address under `https://sikleq.github.io/` |
|---|---|
| Versions, counts, changes | `Brownstone/versions.json` |
| Places of the objects, in game units | `Brownstone/versions/<id>/objects.json` |
| The whole map, 4096 px | `Brownstone/versions/<id>/<layer>_even.webp`, `Brownstone-zoom/whole/<id>/<layer>_game.webp` |
| Tiles, 512 px, and which version holds each | `Brownstone-zoom/<layer>_even` and `_plan`, `Brownstone-light/<layer>_game` + `.json` |

`<layer>` is under, street or roofs; `<id>` the day, a day's second map `<day>-2`. The pictures show x and y from -10752 to
10752 units. `python tools/check_map_data.py` (by hand) holds every version to what the page reads: 137 of 137 on 2026-12-29.
