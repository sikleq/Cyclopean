"""The Map section: map/index.html (the map from above, its objects, two versions compared) and map/stats.html (how many of
each object stand on it since June 2024). Owner 2026-12-29, by the working mock-up.

The pages are shells: the pictures, the places and the counts are published by our map project on GitHub Pages and read by
dist/map.js (site/map/*.js) when a page opens, so a new map shows without a build here and a fault there cannot break this
build. This is the one exception to "pages are built from data/"; tools/check_map_data.py checks the published data."""
from __future__ import annotations

from .common import esc, page, section_tabs, write

LAYERS = (('under', 'Underground'), ('street', 'Streets'), ('roofs', 'Roofs'))
LOOKS = (('pic', 'Picture'), ('plan', 'Blueprint'))
MODES = (('objects', 'Objects'), ('changes', 'Changes'))


def segment(state: str, label: str, options: tuple[tuple[str, str], ...]) -> str:
    buttons = ''.join(f'<button class="px-btn" data-v="{v}" aria-pressed="false">{esc(t)}</button>' for v, t in options)
    return f'<div class="map-seg" role="group" aria-label="{label}" data-seg="{state}">{buttons}</div>'


def version_picker(state: str, label: str, shown: bool) -> str:
    head = f'<span class="lab">{label}</span>' if shown else ''
    return (f'<div class="map-ver" data-ver="{state}">{head}'
            f'<button class="px-btn" data-step="-1" aria-label="{label}: older">‹</button>'
            f'<select class="px-btn" aria-label="{label}"></select>'
            f'<button class="px-btn" data-step="1" aria-label="{label}: newer">›</button></div>')


def map_html() -> str:
    panel = (f'<div class="map-panel" hidden><button class="px-btn map-fold" aria-expanded="false">Layers and objects</button>'
             f'{segment("layer", "Layer", LAYERS)}{segment("look", "Look", LOOKS)}'
             f'<label class="map-light"><span>In game</span><input type="range" min="0" max="100" aria-label="Light"><span>Even</span></label>'
             f'<hr>{segment("mode", "Show", MODES)}{version_picker("now", "Map version", False)}'
             f'{version_picker("old", "Compared with", True)}<div class="map-list"></div>'
             f'<div class="map-lost" hidden>Part of the map did not load.<button class="px-btn" data-retry>Try again</button></div></div>')
    return (f'<h1 class="vh">Map</h1>{section_tabs("map", "index")}'
            f'<div id="map-app"><div class="map-stage"><canvas tabindex="0" role="application" aria-label="The map from above. Arrows move it, plus and minus zoom"></canvas>'
            f'<div class="map-cut" role="slider" tabindex="0" aria-label="Line between the old and the new map" aria-valuemin="3" '
            f'aria-valuemax="97" aria-valuenow="60" hidden></div><div class="map-side old" hidden></div><div class="map-side new" hidden></div>'
            f'<p class="map-wait" role="status">Loading the map</p>'
            f'{panel}<div class="map-err" role="alert" hidden><p>The map did not load.</p><button class="px-btn">Try again</button></div>'
            f'</div></div>')


def stats_html() -> str:
    return f'<h1 class="vh">Map stats</h1>{section_tabs("map", "stats")}<div id="map-stats"></div>'


def build_all() -> int:
    write('map/index.html', page('Map', map_html(), rel='../', active='map', wide=True, scripts=('map.js',), body_cls='map-page',
                                 description='The Deadlock map from above: underground, streets and roofs, every object, and what '
                                             'changed between versions.'))
    write('map/stats.html', page('Map stats', stats_html(), rel='../', active='map', wide=True, scripts=('map.js',),
                                 description='How many crates, statues, camps and buildings stand on the Deadlock map, version by '
                                             'version since June 2024.'))
    return 2
