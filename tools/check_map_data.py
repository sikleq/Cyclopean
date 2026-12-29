"""Is the published map data still what the Map section reads? Run by hand (the site's build and CI never ask another site):

    python tools/check_map_data.py

Every version of https://sikleq.github.io/Brownstone/versions.json: its objects.json holds as many of each kind as it counts,
its `changes` are what the page's own rule finds against the version before (site/map/01-data.js `change`), and each picture's
tile list knows it. Prints what is wrong and ends with 1, or one line and 0."""
from __future__ import annotations

import json
import math
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOST = 'https://sikleq.github.io/'
METRE = 39.37                     # the same as METRE in site/map/01-data.js
TILE = 512
PICTURES = [('Brownstone-zoom/', look) for look in ('even', 'plan')] + [('Brownstone-light/', 'game')]
LAYERS = ('under', 'street', 'roofs')


def fetch(path: str):
    with urllib.request.urlopen(HOST + path, timeout=60) as r:
        return json.load(r)


def change(old: list, now: list) -> dict:
    """{'add', 'rem', 'moved'} without zeros: each new place takes the nearest old one still free, within a metre."""
    free = dict(enumerate(old))
    came = 0
    for p in now:
        near = min(free, key=lambda i: math.dist(free[i], p), default=None)
        if near is not None and math.dist(free[near], p) <= METRE:
            del free[near]
        else:
            came += 1
    moved = min(came, len(free))
    found = {'add': came - moved, 'rem': len(free) - moved, 'moved': moved}
    return {k: n for k, n in found.items() if n}


def problems(versions: list[dict], places: list[dict]) -> list[str]:
    out = []
    for i, (v, at) in enumerate(zip(versions, places)):
        for kind, n in v['n'].items():
            if len(at.get(kind, ())) != n:
                out.append(f"{v['id']} {kind}: counted {n}, {len(at.get(kind, ()))} places")
            if i:
                got, said = change(places[i - 1].get(kind, []), at.get(kind, [])), v['changes'].get(kind, {})
                if got != said:
                    out.append(f"{v['id']} {kind}: the page finds {got}, the data says {said}")
    return out


def tile_problems(ids: list[str]) -> list[str]:
    out = []
    for repo, look in PICTURES:
        for layer in LAYERS:
            t = fetch(f'{repo}{layer}_{look}.json')
            missing = [i for i in ids if i not in t['versions']]
            if missing:
                out.append(f'{layer}_{look}: no tiles for {missing}')
            if any(len(row) != (t['side'] // TILE) ** 2 for row in t['from']):
                out.append(f'{layer}_{look}: a tile list of another length')
    return out


def main() -> int:
    versions = fetch('Brownstone/versions.json')['versions']
    if len(versions) < 2:
        raise RuntimeError('versions.json lists no history')
    ids = [v['id'] for v in versions]
    with ThreadPoolExecutor(6) as pool:
        places = list(pool.map(lambda i: fetch(f'Brownstone/versions/{i}/objects.json'), ids))
    bad = problems(versions, places) + tile_problems(ids)
    print('\n'.join(bad) if bad else f'{len(ids)} maps, {ids[0]} to {ids[-1]}: the data is what the Map section reads')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
