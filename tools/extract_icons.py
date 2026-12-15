"""Extract hero / ability / item / unit / Game section icons from the local Deadlock VPK.

Icons come ONLY from the game files (no CDN, no fan art). Source2Viewer-CLI
decompiles .vtex_c -> PNG and .vsvg_c -> SVG; we then convert PNGs to WebP and
store them under icons/ keyed by *entity id* (stable across renames).

    python tools/extract_icons.py            # extract + convert, report missing
    python tools/extract_icons.py --check    # only report what would be missing
    (both pull the tracker clone first; --no-sync skips that)

Env overrides: CYCLOPEAN_VRF (Source2Viewer-CLI.exe), CYCLOPEAN_VPK (pak01_dir.vpk).

Gotchas (see docs/data-sources.md):
- `-f` is a case-sensitive path PREFIX starting at the VPK root.
- Never pass --vpk_cache: it writes a manifest file into the game folder.
- `<name>_psd_<hash>.vtex_c` duplicates exist; we always use the unhashed one.
- Ability and mod icons are white masks (the game tints them via CSS).
- Textures of Valve's newer compiler stop the CLI (unknown value type in the edit info): tools/vtex.py decodes them
  from the packed copies (decode_unread).
- A hero portrait that is only the hero's name in plain letters is no art (name_placeholder): allow-listed.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

from pipeline import cache, icon_state, tracker  # noqa: E402

# Source2Viewer-CLI: env var, else a copy in vendor/vrf/ (git-ignored), else PATH.
VRF = Path(os.environ.get('CYCLOPEAN_VRF')
           or (ROOT / 'vendor' / 'vrf' / 'Source2Viewer-CLI.exe' if (ROOT / 'vendor' / 'vrf' / 'Source2Viewer-CLI.exe').exists()
               else shutil.which('Source2Viewer-CLI') or 'Source2Viewer-CLI'))
VPK = Path(os.environ.get(
    'CYCLOPEAN_VPK', r'C:\Program Files (x86)\Steam\steamapps\common\Deadlock\game\citadel\pak01_dir.vpk'))
RAW = ROOT / '.cache' / 'vpk_raw'
ICONS = ROOT / 'icons'
MANIFEST = ICONS / 'manifest.json'
ALLOW_MISSING = ROOT / 'data' / 'overrides' / 'missing_icons.json'

PREFIXES = (
    'panorama/images/heroes/guns/',
    'panorama/images/heroes/hero_names/',
    'panorama/images/hud/abilities/',
    'panorama/images/hud/modifiers/',
    'panorama/images/icons/',
    'panorama/images/items/',
    'panorama/images/upgrades/',
    'panorama/images/icons/properties/',
    'panorama/images/hud/core/',
    'panorama/images/hud/icons/',
    'panorama/images/npcs/',
    'panorama/images/minimap/',
    'panorama/images/shop/catalog/',
    # Game systems' art (data/overrides/game_icons.json, game_systems.json): file prefixes, not whole folders
    'panorama/images/hud/brawl/icon_brawl',
    'panorama/images/hud/levelup_',
    'panorama/images/hud/zipline_icon',
    'panorama/images/hud/ledge_climb',
    'panorama/images/hud/teleport_icon',
    'panorama/images/hideout/rankprotectshield',
    # the getting-started map's legend: the Mid-Boss mark at full size (data/overrides/unit_icons.json)
    'panorama/images/getting_started/map_',
    # role marks on unit types that share one portrait (unit_icons.json 'rules', third column): the build browser's
    # role tags (healing, melee, weapon) and the numerals the HUD draws over a Guardian (I) and a Base Guardian (IV)
    'panorama/images/builds/citadel_build_tag_',
    'panorama/images/hud/world_space/hero_info_panel_ultready_boss_',
)
# heroes/ root files are passed as an explicit list: the folder also holds
# heroes/backgrounds/ (~1.7 GB) and -f has no exclude.
HERO_ROOT = 'panorama/images/heroes/'
CMDLINE_CHUNK = 16_000   # Windows command line limit is ~32K chars

_IMG_RE = re.compile(r'^file://\{images\}/(.+)\.(psd|png|tga|jpg|svg)$', re.I)

# (vdata field, output subfolder, max side in px for the stored WebP)
HERO_FIELDS = (
    ('m_strIconImageSmall', 'heroes', 128),
    ('m_strIconHeroCard', 'heroes/card', 280),
    ('m_strMinimapImage', 'heroes/minimap', 64),
    ('m_strTopBarVertical', 'heroes/vertical', 120),
    ('m_strWeaponImage', 'heroes/gun', 300),
)


def raw_path(ref: str) -> Path | None:
    """vdata image reference -> decompiled file under RAW."""
    m = _IMG_RE.match(str(ref).strip())
    if not m:
        return None
    rel, ext = m.group(1), m.group(2).lower()
    if ext == 'svg':
        return RAW / 'panorama' / 'images' / f'{rel}.svg'
    return RAW / 'panorama' / 'images' / f'{rel}_{ext}.png'


def extract_raw() -> None:
    if not VRF.exists():
        raise SystemExit(f'Source2Viewer-CLI not found: {VRF} (set CYCLOPEAN_VRF)')
    if not VPK.exists():
        raise SystemExit(f'VPK not found: {VPK} (set CYCLOPEAN_VPK)')
    RAW.mkdir(parents=True, exist_ok=True)
    _vrf(','.join(PREFIXES))
    listing = tracker.read('HEAD', tracker.ASSET_LIST) or ''
    root_files = [
        line.split(' ', 1)[0] for line in listing.splitlines()
        if line.startswith(HERO_ROOT) and '/' not in line.split(' ', 1)[0][len(HERO_ROOT):]
    ]
    chunk: list[str] = []
    for path in root_files:
        if sum(len(p) + 1 for p in chunk) + len(path) > CMDLINE_CHUNK:
            _vrf(','.join(chunk))
            chunk = []
        chunk.append(path)
    if chunk:
        _vrf(','.join(chunk))


RAW_C = ROOT / '.cache' / 'vpk_compiled'    # the same files as packed, for tools/vtex.py
UNREAD: list[str] = []                      # textures the CLI could not read this run (decoded by tools/vtex.py)


def _vrf(filter_arg: str) -> None:
    """Decompile the filtered files into RAW; copy them as packed into RAW_C too, for the textures the CLI cannot
    read (`decode_unread`). The CLI writes its exceptions per file and goes on: they are counted, not printed, and its
    exceptions.txt lands in .cache/ (it writes one into its working folder: the repo root otherwise)."""
    since = time.time()
    RAW.parent.mkdir(parents=True, exist_ok=True)
    for out, flags in ((RAW, ['-d']), (RAW_C, [])):
        cmd = [str(VRF), '-i', str(VPK), '-o', str(out), *flags, '-f', filter_arg]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=RAW.parent)
    UNREAD.extend(decode_unread(since))


def decode_unread(since: float, raw_c: Path | None = None, raw: Path | None = None) -> list[str]:
    """Textures packed this run (`since`) the CLI left without a PNG, or with one from an earlier run: decoded by
    tools/vtex.py. Source2Viewer-CLI 19.2 and 20.0 give up on every file of Valve's newer texture compiler (an unknown
    value type in the edit info): Violet's and Deadman Danny's ability art, their portraits and two reworked items'
    icons stayed missing or stale for days after their release (build 6790, review 2026-10-17)."""
    import vtex
    raw_c, raw = raw_c or RAW_C, raw or RAW
    done = []
    for src in sorted(raw_c.rglob('*.vtex_c')):
        if src.stat().st_mtime < since:
            continue                        # packed by an earlier run, not in this run's filter
        rel = src.relative_to(raw_c)
        dst = raw / rel.with_suffix('.png')
        if dst.exists() and dst.stat().st_mtime >= since:
            continue                        # the CLI read it
        try:
            vtex.to_png(src, dst)
        except ValueError as exc:
            print(f'  unreadable texture {rel.as_posix()}: {exc}')
            continue
        done.append(rel.as_posix())
    return done


TRIM_BELOW = 0.35   # a rule's marker drawn small on an empty canvas (minimap: 20x24 px of 64x64) is cut to its art


def trimmed(im):
    """A marker whose art fills less than TRIM_BELOW of its canvas, cut to the art (+1 px) and centred on a square
    transparent canvas; anything fuller is returned as it is (portraits keep their framing)."""
    from PIL import Image
    box = im.getchannel('A').getbbox()
    if not box or (box[2] - box[0]) * (box[3] - box[1]) >= TRIM_BELOW * im.width * im.height:
        return im
    box = (max(box[0] - 1, 0), max(box[1] - 1, 0), min(box[2] + 1, im.width), min(box[3] + 1, im.height))
    art = im.crop(box)
    side = max(art.size)
    out = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    out.paste(art, ((side - art.width) // 2, (side - art.height) // 2))
    return out


def _to_webp(src: Path, dst: Path, max_side: int, trim: bool = False) -> None:
    from PIL import Image
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return                      # already converted from this raw file
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = im.convert('RGBA')
        if trim:
            im = trimmed(im)
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, 'WEBP', quality=92, method=4)
        if dst.exists() and _same_pixels(dst, buf.getvalue()):
            return                  # same picture: a new Pillow/libwebp encodes identical pixels to other bytes
        dst.write_bytes(buf.getvalue())


SAME_PICTURE_TOLERANCE = 16


def _same_pixels(dst: Path, data: bytes) -> bool:
    """True when the stored WebP decodes to the same picture as the freshly encoded `data`. Without this a new
    Pillow/libwebp rewrote 662 icons whose pictures had not changed (2026-12-15), and every automatic run
    would bury the real changes in the commit."""
    from PIL import Image, ImageChops
    try:
        with Image.open(dst) as old, Image.open(io.BytesIO(data)) as new:
            old, new = old.convert('RGBA'), new.convert('RGBA')
            if old.size != new.size:
                return False
            # lossy WebP from another libwebp differs by up to ~12 levels per channel; a real art edit is far above
            return max(hi for _, hi in ImageChops.difference(old, new).getextrema()) <= SAME_PICTURE_TOLERANCE
    except OSError:
        return False


RAW_OWNER: dict[str, str] = {}      # decompiled file -> manifest key of the entity that uses it
PORTRAITS = ('heroes:', 'heroes/card:', 'heroes/minimap:', 'heroes/vertical:')
PLACEHOLDER_COVER = 0.25            # a name placeholder's letters cover a few percent of the canvas; a portrait fills it
PLACEHOLDER_COLOUR = 0.005          # ... and have no colour at all (white or black letters)


def name_placeholder(im) -> bool:
    """A hero picture that is only the hero's name: heroes in development ship it in plain letters on an empty canvas
    as every portrait ('DRUID', 'SWAN', 'Gun slinger'), and the patch archive showed "DRUID" as a face (review
    2026-10-17). A portrait is coloured and fills its canvas; the word covers a few percent of it, white or black."""
    rgba = im.convert('RGBA')
    data = rgba.tobytes()
    seen = coloured = 0
    for i in range(0, len(data), 4):
        r, g, b, a = data[i:i + 4]
        if a >= 128:
            seen += 1
            coloured += max(r, g, b) - min(r, g, b) > 24
    return 0 < seen < PLACEHOLDER_COVER * rgba.width * rgba.height and coloured < PLACEHOLDER_COLOUR * seen


def _is_name_placeholder(src: Path) -> bool:
    from PIL import Image
    with Image.open(src) as im:
        return name_placeholder(im)


def _store(ref, out_rel: str, max_side: int, manifest: dict, missing: list, key: str) -> None:
    src = raw_path(ref) if ref else None
    if src is None or not src.exists():
        missing.append({'key': key, 'ref': ref})
        return
    # a portrait that is only the hero's name is no art: missing, allow-listed (data/overrides/missing_icons.json)
    if key.startswith(PORTRAITS) and src.suffix == '.png' and _is_name_placeholder(src):
        missing.append({'key': key, 'ref': ref})
        return
    RAW_OWNER.setdefault(str(src), key)
    if src.suffix == '.svg':
        dst = ICONS / f'{out_rel}.svg'
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    else:
        dst = ICONS / f'{out_rel}.webp'
        _to_webp(src, dst, max_side)
    manifest[key] = dst.relative_to(ICONS).as_posix()


def convert(rev: str = 'HEAD') -> tuple[dict, list]:
    heroes = cache.vdata(rev, tracker.SCRIPTS + 'heroes.vdata')
    abilities = cache.vdata(rev, tracker.SCRIPTS + 'abilities.vdata')
    units = cache.vdata(rev, tracker.SCRIPTS + 'npc_units.vdata')
    manifest: dict[str, str] = {}
    missing: list[dict] = []

    for hid, h in heroes.items():
        if not hid.startswith('hero_') or not isinstance(h, dict):
            continue
        for fld, sub, side in HERO_FIELDS:
            if h.get(fld):
                _store(h[fld], f'{sub}/{hid}', side, manifest, missing, f'{sub}:{hid}')

    # heroes shipped without a small icon (new releases have only the vertical
    # portrait): square crop of the portrait's top, which holds the face
    for hid, h in heroes.items():
        if not hid.startswith('hero_') or f'heroes:{hid}' in manifest or not isinstance(h, dict):
            continue
        src = raw_path(h.get('m_strTopBarVertical', ''))
        if src is None or not src.exists() or _is_name_placeholder(src):
            continue
        from PIL import Image
        with Image.open(src) as im:
            im = im.convert('RGBA')
            side = im.width
            crop = im.crop((0, 0, side, side))
            crop.thumbnail((128, 128), Image.LANCZOS)
            dst = ICONS / 'heroes' / f'{hid}.webp'
            dst.parent.mkdir(parents=True, exist_ok=True)
            crop.save(dst, 'WEBP', quality=92, method=6)
        manifest[f'heroes:{hid}'] = dst.relative_to(ICONS).as_posix()
        missing[:] = [m for m in missing if m['key'] != f'heroes:{hid}']

    for aid, a in abilities.items():
        if not isinstance(a, dict):
            continue
        if a.get('m_strShopIconLarge'):
            _store(a['m_strShopIconLarge'], f'items/{aid}', 128, manifest, missing, f'item:{aid}')
        if a.get('m_strAbilityImage'):
            _store(a['m_strAbilityImage'], f'abilities/{aid}', 128, manifest, missing, f'ability:{aid}')

    for uid, u in units.items():
        if isinstance(u, dict) and u.get('m_strCustomUnitIcon'):
            _store(u['m_strCustomUnitIcon'], f'units/{uid}', 128, manifest, missing, f'unit:{uid}')

    misc = cache.vdata(rev, tracker.SCRIPTS + 'misc.vdata')
    for mid, m in misc.items():
        if not isinstance(m, dict):
            continue
        # the ping icon names the pickup ('powerup_gun'); the HUD one (nested in the
        # modifier block) is often the generic 'icon_powerup'
        ref = m.get('m_strPingIcon') or _find_field(m, 'm_strHudIcon')
        if ref and 'icon_powerup' not in str(ref):
            _store(ref, f'misc/{mid}', 128, manifest, missing, f'misc:{mid}')

    historical_icons(manifest, missing)
    unit_class_icons(manifest)
    external_icons(manifest, missing)
    missing += [{'key': f'game-art:{rel}', 'ref': rel} for rel in game_icons(manifest)]

    stat_map = json.loads((ROOT / 'data' / 'reference' / 'stat_icons.json').read_text(encoding='utf-8'))
    for group, entries in stat_map.items():
        if not isinstance(entries, dict):
            continue
        for cls, vpk_path in entries.items():
            if not isinstance(vpk_path, str):
                continue
            rel = vpk_path.replace('.vsvg_c', '.svg').replace('.vtex_c', '.png')
            src = RAW / rel
            if not src.exists():
                missing.append({'key': f'{group}:{cls}', 'ref': vpk_path})
                continue
            if src.suffix == '.svg':
                dst = ICONS / 'stats' / group / f'{cls}.svg'
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
            else:
                dst = ICONS / 'stats' / group / f'{cls}.webp'
                _to_webp(src, dst, 64)
            manifest[f'{group}:{cls}'] = dst.relative_to(ICONS).as_posix()
    return manifest, missing


GENERIC_ICONS = ('weapon_damage', 'base_utility', 'base_weapon', 'base_tech', 'base_armor')
FIELDS_BY_FILE = {
    'heroes.vdata': [(f, f'{sub}:{{id}}', side) for f, sub, side in HERO_FIELDS],
    'abilities.vdata': [('m_strShopIconLarge', 'item:{id}', 128), ('m_strAbilityImage', 'ability:{id}', 128)],
}


def historical_icons(manifest: dict, missing: list) -> None:
    """Entities no longer in the game: use the image path from the last build they
    existed in, if that file is still packed. Skip placeholders: art that belongs
    to another entity today (a hero in development borrowing Nano's icons) or
    generic art (weapon_damage)."""
    ents = json.loads((ROOT / 'data' / 'entities.json').read_text(encoding='utf-8'))['entities']
    commit_of = {b.build: b.commit for b in tracker.builds() if b.build is not None}
    live_owner = dict(RAW_OWNER)        # art of entities in the game today (dead ones may share art)
    by_commit: dict[str, list[dict]] = {}
    for e in ents:
        if e.get('alive') or e['file'] not in FIELDS_BY_FILE or e.get('template'):
            continue
        commit = commit_of.get(e['last'][0])
        if commit:
            by_commit.setdefault(commit, []).append(e)
    for commit, group in by_commit.items():
        data = {f: cache.vdata(commit, tracker.SCRIPTS + f) for f in {e['file'] for e in group}}
        for e in group:
            val = data[e['file']].get(e['id'])
            if not isinstance(val, dict):
                continue
            for field, key_t, side in FIELDS_BY_FILE[e['file']]:
                key = key_t.format(id=e['id'])
                ref = val.get(field)
                if key in manifest or not ref:
                    continue
                src = raw_path(ref)
                if src is None or not src.exists() or any(g in src.stem.lower() for g in GENERIC_ICONS):
                    continue
                # an ability borrowing art that belongs to another entity today is a placeholder
                # (heroes in development used Nano's icons); a removed ITEM whose art went to its
                # reworked successor keeps that art
                if str(src) in live_owner and e.get('kind') != 'item' and not _art_of(e, src):
                    continue
                sub = key.split(':', 1)[0].replace('item', 'items').replace('ability', 'abilities')
                _store(ref, f'{sub}/{e["id"]}', side, manifest, missing, key)


_HERO_ART = re.compile(r'[\\/]hud[\\/]abilities[\\/]([a-z0-9_]+)[\\/]', re.I)


def _art_of(e: dict, src: Path) -> bool:
    """Art in hud/abilities/<hero>/ belongs to that hero's abilities, whoever borrows it today."""
    m = _HERO_ART.search(str(src))
    if not m:
        return False
    code = m.group(1).lower()
    owner = (e.get('owner') or '').removeprefix('hero_')
    return code == owner or e['id'].lower().startswith(code + '_')


def _find_field(node, name: str):
    """First value of `name` anywhere inside a vdata block."""
    if isinstance(node, dict):
        if node.get(name):
            return node[name]
        children = node.values()
    elif isinstance(node, list):
        children = node
    else:
        return None
    for child in children:
        found = _find_field(child, name)
        if found:
            return found
    return None


UNIT_RULES = ROOT / 'data' / 'overrides' / 'unit_icons.json'
GAME_RULES = ROOT / 'data' / 'overrides' / 'game_icons.json'
_TIER_SUFFIX = re.compile(r'_(weak|normal|strong|heavy)$')
_ROMAN = re.compile(r'\s+[IVX]+$')
RULE_ART: dict[str, str] = {}       # a rule's image (path under panorama/images/) -> its file under icons/, stored once


def rule_art(rel: str, sub: str) -> str | None:
    """A rule's image stored once under icons/<sub>/ (the first rule to use it picks the folder): PNG -> WebP, a marker
    lost on an empty canvas cut to its art (`trimmed`), SVG copied. None when the extracted VPK files lack it."""
    if rel in RULE_ART:
        return RULE_ART[rel]
    src = RAW / 'panorama' / 'images' / rel
    if not src.exists():
        return None
    stem = _stem(rel)
    if src.suffix == '.svg':
        dst = ICONS / sub / f'{stem}.svg'
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    else:
        dst = ICONS / sub / f'{stem}.webp'
        _to_webp(src, dst, 128, trim=True)
    RULE_ART[rel] = dst.relative_to(ICONS).as_posix()
    return RULE_ART[rel]


def _stem(rel: str) -> str:
    return Path(rel).stem.removesuffix('_psd').removesuffix('_png')


# a unit's art that is a flat HUD mark (an ability icon, a minimap or map-legend marker, an item's mask), not a painted
# portrait: stored under icons/units/_mark/, so a unit card insets it on its tile as the Game cards do their marks
# (styles.css `.card img[src*="/_mark/"]`; review 2026-10-17: the yellow Mid-Boss filled its tile edge to edge)
FLAT_SOURCES = ('hud/', 'minimap/', 'getting_started/', 'upgrades/')
MARK_BOX = 0.24         # a role mark's square, of the portrait's side (top-right corner; 0.42 hid the portrait,
                        # owner 2026-10-21, question 7: smaller, in a circle)
MARK_DISC = 0.34        # the dark disc the mark sits on, of the portrait's side
MARK_OUTLINE = 0.025    # its dark rim, of the portrait's side: the mark reads on the art and on the tile
MARK_SIDE = 96          # a raster mark stored at most this big inside the composite


def unit_art_dir(rel: str) -> str:
    """The folder a unit rule's image goes to: flat HUD marks apart from painted portraits."""
    return 'units/_mark' if rel.startswith(FLAT_SOURCES) else 'units/_class'


def _data_uri(path: Path, max_side: int | None = None) -> str | None:
    """A file as a data: URI — SVG as it is, a raster as WebP (cut to its art, at most `max_side`)."""
    import base64
    import io
    if path.suffix == '.svg':
        return 'data:image/svg+xml;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert('RGBA')
        if max_side:
            box = im.getchannel('A').getbbox()
            if not box:
                return None
            im = im.crop(box)
            if max(im.size) > max_side:
                im.thumbnail((max_side, max_side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, 'WEBP', quality=92, method=4)
    return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')


def marked_svg(portrait: str, mark: str, side: int) -> str:
    """One unit type's picture: the class portrait the game shares between several types (data: URI) with a role mark
    from the game files in its top-right corner (data: URI), on a dark disc, ringed by its own alpha grown a little
    (feMorphology on SourceAlpha: black, no colour of our own)."""
    box = round(side * MARK_BOX)
    rim = max(1, round(side * MARK_OUTLINE))
    r = side * MARK_DISC / 2
    cx, cy = side - r - rim, r + rim
    x, y = round(cx - box / 2), round(cy - box / 2)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{side}" height="{side}" viewBox="0 0 {side} {side}">'
            f'<defs><filter id="rim" x="-25%" y="-25%" width="150%" height="150%">'
            f'<feMorphology in="SourceAlpha" operator="dilate" radius="{rim}"/>'
            f'<feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
            f'<image href="{portrait}" width="{side}" height="{side}"/>'
            f'<circle cx="{cx:g}" cy="{cy:g}" r="{r:g}" opacity="0.75"/>'      # SVG's default fill: black
            f'<image href="{mark}" x="{x}" y="{y}" width="{box}" height="{box}" preserveAspectRatio="xMidYMid meet" '
            f'filter="url(#rim)"/></svg>')


def marked_art(rel: str, mark_rel: str) -> str | None:
    """A unit type that shares its class portrait with others (Medic, Melee and plain Troopers; Guardian and Base
    Guardian) gets that portrait with its role mark from the game files: one SVG under icons/units/_class/ named
    after both. None when the extracted VPK files lack either image."""
    key = f'{rel}+{mark_rel}'
    if key in RULE_ART:
        return RULE_ART[key]
    base = rule_art(rel, unit_art_dir(rel))
    src = RAW / 'panorama' / 'images' / mark_rel
    if not base or not src.exists():
        return None
    from PIL import Image
    with Image.open(ICONS / base) as im:
        side = max(im.size)
    portrait = _data_uri(ICONS / base)
    mark = _data_uri(src, MARK_SIDE)
    if not portrait or not mark:
        return None
    dst = ICONS / 'units' / '_class' / f'{_stem(rel)}-{_stem(mark_rel)}.svg'
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(marked_svg(portrait, mark, side), encoding='utf-8', newline='\n')
    RULE_ART[key] = dst.relative_to(ICONS).as_posix()
    return RULE_ART[key]


def unit_class_icons(manifest: dict) -> None:
    """Units without their own icon, every id the site has seen (removed ones too):
    1. the class portrait the game's ping wheel uses, or a summon's ability art (data/overrides/unit_icons.json); a
       type sharing that portrait with others carries its role mark in a corner (`marked_art`);
    2. a neutral camp borrows its family's art: same id stem ('neutral_lantern_weak' ->
       'neutral_lantern_normal') or same name without the tier ('Gutter Ghoul I' -> II)."""
    rules = json.loads(UNIT_RULES.read_text(encoding='utf-8'))['rules']
    ents = [e for e in json.loads((ROOT / 'data' / 'entities.json').read_text(encoding='utf-8'))['entities']
            if e['file'] == 'npc_units.vdata']
    for e in ents:
        key = f'unit:{e["id"]}'
        if key in manifest:
            continue
        for pattern, rel, *mark in rules:
            if re.search(pattern, e['id']):
                # a third column: the type's role mark on the portrait it shares with other types (marked_art)
                art = marked_art(rel, mark[0]) if mark else rule_art(rel, unit_art_dir(rel))
                if art:
                    manifest[key] = art
                break
    by_stem = {_TIER_SUFFIX.sub('', e['id']): manifest[f'unit:{e["id"]}'] for e in ents if f'unit:{e["id"]}' in manifest}
    by_name = {_ROMAN.sub('', e.get('name') or ''): manifest[f'unit:{e["id"]}'] for e in ents
               if f'unit:{e["id"]}' in manifest and e.get('name') and e['name'] != e['id']}
    for e in ents:
        key = f'unit:{e["id"]}'
        if key in manifest:
            continue
        art = by_stem.get(_TIER_SUFFIX.sub('', e['id']))
        if not art and e.get('name') and e['name'] != e['id']:
            art = by_name.get(_ROMAN.sub('', e['name']))
        if art:
            manifest[key] = art


GAME_KEYS = {'misc.vdata': 'misc', 'modifiers.vdata': 'modifier', 'abilities.vdata': 'ability'}


def game_icons(manifest: dict) -> list[str]:
    """The Game section's art (data/overrides/game_icons.json): its systems' tiles ('systems', stored under icons/game/
    for game_systems.json) and its entries with no art of their own — map objects, effects, abilities no hero owns —
    keyed as builders/common.entity_icon reads them ('misc:<id>', 'modifier:<id>', 'ability:<id>'). Returns the
    images the VPK files lacked."""
    cfg = json.loads(GAME_RULES.read_text(encoding='utf-8'))
    lacking = [rel for rel in cfg.get('systems', []) if not rule_art(rel, 'game')]
    ents = json.loads((ROOT / 'data' / 'entities.json').read_text(encoding='utf-8'))['entities']
    for e in ents:
        prefix = GAME_KEYS.get(e['file'])
        if not prefix or f'{prefix}:{e["id"]}' in manifest or (prefix == 'ability' and f'item:{e["id"]}' in manifest):
            continue
        for pattern, rel, *_ in cfg['rules']:
            if re.search(pattern, f'{e["file"]}:{e["id"]}'):
                art = rule_art(rel, 'game')
                if art:
                    manifest[f'{prefix}:{e["id"]}'] = art
                elif rel not in lacking:
                    lacking.append(rel)
                break
    return lacking


EXTERNAL = ROOT / 'data' / 'overrides' / 'external_icons.json'
EXTERNAL_RAW = ROOT / '.cache' / 'external_raw'


def external_icons(manifest: dict, missing: list) -> None:
    """Approved copies of removed game art (see data/overrides/external_icons.json)."""
    if not EXTERNAL.exists():
        return
    for key, url in json.loads(EXTERNAL.read_text(encoding='utf-8')).items():
        if key.startswith('_') or key in manifest:
            continue
        src = EXTERNAL_RAW / (key.replace(':', '__').replace('/', '_') + '.png')
        if not src.exists():
            import urllib.request
            req = urllib.request.Request(url, headers={'User-Agent': 'cyclopean-site-builder'})
            EXTERNAL_RAW.mkdir(parents=True, exist_ok=True)
            src.write_bytes(urllib.request.urlopen(req, timeout=30).read())
        sub, eid = key.split(':', 1)
        folder = {'item': 'items', 'ability': 'abilities'}.get(sub, sub)
        side = 280 if 'card' in sub else 64 if 'minimap' in sub else 128
        dst = ICONS / folder / f'{eid}.webp'
        _to_webp(src, dst, side)
        manifest[key] = dst.relative_to(ICONS).as_posix()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='report missing icons without writing')
    ap.add_argument('--skip-extract', action='store_true', help='reuse .cache/vpk_raw')
    ap.add_argument('--no-sync', action='store_true', help='do not pull the tracker first')
    args = ap.parse_args()
    # the icon paths come from the tracker clone's vdata: a stale clone left Nurse Harrow's abilities
    # without icons although the game files had them (2026-10-21, CI red for three builds)
    if not args.no_sync:
        print('tracker ->', tracker.sync()[:8])
    if not args.skip_extract and not args.check:
        extract_raw()
    manifest, missing = convert()
    allowed = {}
    if ALLOW_MISSING.exists():
        allowed = json.loads(ALLOW_MISSING.read_text(encoding='utf-8'))
    unexpected = [m for m in missing if m['key'] not in allowed]
    if not args.check:
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(json.dumps(dict(sorted(manifest.items())), indent=1), encoding='utf-8', newline='\n')
    if not args.check and not args.skip_extract:
        inf = VPK.parent / 'steam.inf'
        found = re.search(r'^ClientVersion=(\d+)', inf.read_text(encoding='utf-8'), re.M) if inf.exists() else None
        if found:
            icon_state.write(int(found.group(1)))
    if UNREAD:
        print(f'{len(UNREAD)} textures Source2Viewer-CLI could not read were decoded by tools/vtex.py')
    print(f'icons: {len(manifest)} stored, {len(missing)} missing ({len(unexpected)} not allow-listed)')
    for m in unexpected[:40]:
        print('  MISSING', m['key'], m['ref'])
    return 1 if unexpected else 0


if __name__ == '__main__':
    raise SystemExit(main())
