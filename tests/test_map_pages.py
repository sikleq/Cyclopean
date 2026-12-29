"""The Map section (builders/map_pages.py, site/map/*.js). The published data is stood in for by four real neighbouring
versions (tests/fixtures/map: the last map before 2026-09-29, that one with its hundreds of moves, one that moved nothing, a
small change), so the page's own comparison is held to the counts the map project published for them."""
from __future__ import annotations

import json
import re

import pytest

from builders import common, map_pages
from builders.common import ROOT, site_parts
from tests.helpers import write_site_assets
from tools.check_map_data import change, problems

FIXTURES = ROOT / 'tests' / 'fixtures' / 'map'
DATA = json.loads((FIXTURES / 'versions.json').read_text(encoding='utf-8'))
VERSIONS = DATA['versions']
IDS = [v['id'] for v in VERSIONS]
PLACES = {i: json.loads((FIXTURES / f'{i}.json').read_text(encoding='utf-8')) for i in IDS}
PIXEL = ('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512"><rect width="512" height="512" fill="gray"/></svg>')


def tile_list(layer_look: str) -> dict:
    side = 16384 if layer_look.endswith('even') else 8192
    return {'versions': IDS, 'side': side, 'from': [[0] * (side // 512) ** 2 for _ in IDS]}


@pytest.fixture()
def opened(browser, tmp_path, monkeypatch):
    """open(page, hash, phone, down) -> a page of the section with the map project's sites stood in for; `down`: words of
    an address that answers 503 (a list the test may empty later)."""
    contexts = []

    def go(name='index', hash_='', width=1440, height=900, down=()):
        monkeypatch.setattr(common, 'DIST', tmp_path)
        write_site_assets(tmp_path)
        map_pages.build_all()
        ctx = browser.new_context(viewport={'width': width, 'height': height})
        contexts.append(ctx)
        pg = ctx.new_page()
        pg.asked = []

        def answer(route):
            url = route.request.url
            if url.startswith('file:'):
                return route.continue_()
            pg.asked.append(url)
            head = {'Access-Control-Allow-Origin': '*'}
            if any(word in url for word in down):
                return route.fulfill(status=503, headers=head, body='')
            if url.endswith('/versions.json'):
                return route.fulfill(json=DATA, headers=head)
            if url.endswith('/objects.json'):
                return route.fulfill(json=PLACES[url.split('/')[-2]], headers=head)
            if url.endswith('.json'):
                return route.fulfill(json=tile_list(url.split('/')[-1][:-5]), headers=head)
            return route.fulfill(content_type='image/svg+xml', body=PIXEL, headers=head)

        pg.route('**/*', answer)
        pg.errors = []
        pg.on('pageerror', lambda e: pg.errors.append(str(e)))
        pg.goto((tmp_path / 'map' / f'{name}.html').as_uri() + hash_)
        return pg

    yield go
    for ctx in contexts:
        ctx.close()


def ready(pg):
    pg.wait_for_selector('[data-ready]', state='attached')
    return pg


# ---- the shells -----------------------------------------------------------------------------------------------------

def test_the_section_is_in_the_bar_and_its_script_only_on_its_pages():
    assert ('map', 'Map', 'map/index.html') in common.NAV
    assert [t[1] for t in common.SECTION_TABS['map']] == ['Map', 'Map stats']
    plain = common.page('x', '', rel='../')
    assert 'map.js' not in plain and '\n<body>\n' in plain and 'map/index.html' in plain
    own = common.page('x', '', rel='../', scripts=('map.js',), body_cls='map-page')
    assert own.index('scripts.js') < own.index('../map.js?v=') and '<body class="map-page">' in own


def test_the_scripts_write_no_colour():
    for f in site_parts('map.js'):
        text = f.read_text(encoding='utf-8')
        assert not re.findall(r'''['"]#[0-9a-fA-F]{3,8}['"]|rgba?\(''', text), f.name


# ---- the rule -------------------------------------------------------------------------------------------------------

def test_the_checker_finds_the_published_counts_and_a_wrong_one():
    assert sum(len(v['changes']) for v in VERSIONS[1:]) > 10
    places = [PLACES[i] for i in IDS]
    assert problems(VERSIONS, places) == []
    wrong = [{**v, 'changes': {**v['changes'], 'box': {'add': 999}}} if n == 1 else v for n, v in enumerate(VERSIONS)]
    assert len(problems(wrong, places)) == 1
    assert change([[0, 0, 0]], [[39, 0, 0]]) == {} and change([[0, 0, 0]], [[40, 0, 0]]) == {'moved': 1}


def test_the_page_compares_two_versions_by_the_same_rule(opened):
    pg = ready(opened())
    pairs = [[PLACES[IDS[i - 1]], PLACES[IDS[i]]] for i in range(1, len(IDS))]
    got = pg.evaluate("""pairs => pairs.map(([a, b]) => Object.fromEntries(Object.keys(b).map(k => {
        const c = CyMap.change(a[k], b[k]); return [k, [c.add, c.rem, c.moved]]; })))""", pairs)
    for v, found in zip(VERSIONS[1:], got):
        for kind, three in found.items():
            said = v['changes'].get(kind, {})
            assert three == [said.get(k, 0) for k in ('add', 'rem', 'moved')], (v['id'], kind)


# ---- the map --------------------------------------------------------------------------------------------------------

def test_objects_switch_on_and_off_and_keep_the_keyboards_place(opened):
    pg = ready(opened())
    crates = pg.locator('[data-group="3"]')
    n = VERSIONS[-1]['n']
    assert crates.get_attribute('aria-pressed') == 'false' and str(n['box'] + n['tough']) in crates.inner_text()
    crates.focus()
    pg.keyboard.press('Enter')
    assert pg.evaluate("[document.activeElement.dataset.group, document.activeElement.ariaPressed]") == ['3', 'true']
    pg.locator('[data-open="3"]').click()
    assert pg.locator('.map-row.kid').count() == 2
    pg.wait_for_function("location.hash.includes('box')")
    pg.locator('[data-v="plan"]').click()                      # the blueprint has its marks drawn: the list only names the colours
    assert pg.locator('.map-list.legend .tg:enabled').count() == 0 and not pg.locator('.map-light').is_visible()
    assert not pg.errors


def test_changes_name_what_moved_and_the_versions_step(opened):
    pg = ready(opened(hash_=f'#mode=changes&now={IDS[1]}'))
    pg.wait_for_selector('[data-change="box"]')
    said = VERSIONS[1]['changes']['box']
    row = pg.locator('[data-change="box"]').inner_text()
    assert f"{said['rem']} removed" in row and f"{said['moved']} moved" in row
    assert pg.locator('[data-ver="old"] select').input_value() == '0'
    pg.locator('[data-ver="now"] [data-step="1"]').click()
    assert [pg.locator(f'[data-ver="{v}"] select').input_value() for v in ('now', 'old')] == ['2', '1']     # the older one follows
    pg.get_by_text('Every object stands where it stood.').wait_for()                                        # nothing moved
    line = pg.locator('.map-cut')
    before = int(line.get_attribute('aria-valuenow'))
    line.focus()
    pg.keyboard.press('ArrowRight')
    assert int(line.get_attribute('aria-valuenow')) == before + 2
    assert not pg.errors


def test_a_link_opens_the_same_place_at_any_window_size(opened):
    hash_ = f'#layer=under&now={IDS[1]}&light=80&at=1200,-900,4000'
    seen = []
    for width, height in ((1440, 900), (375, 812)):
        pg = ready(opened(hash_=hash_, width=width, height=height))
        seen.append(pg.evaluate("[CyMap.current.x, CyMap.current.y, Math.round(CyMap.current.span())]"))
        pg.wait_for_timeout(300)
        assert pg.evaluate('location.hash') == hash_
    assert seen == [[1200, -900, 4000]] * 2


def test_a_broken_link_opens_the_map_as_at_first(opened):
    pg = ready(opened(hash_='#layer=attic&now=1999-01-01&light=x&at=1,2&on=%3Cb%3E'))
    assert pg.locator('[data-v="street"]').get_attribute('aria-pressed') == 'true'
    assert pg.locator('[data-ver="now"] select').input_value() == str(len(IDS) - 1) and not pg.errors


def test_pictures_are_held_as_large_as_they_are_seen(opened):
    """The mock-up held every picture whole: 128 MB for the first view, 256 MB for two versions side by side."""
    pg = ready(opened(hash_='#mode=changes&now=' + IDS[1]))
    pg.wait_for_function('CyMap.current.pics.bytes() > 0')
    pg.wait_for_timeout(500)
    assert pg.evaluate('CyMap.current.pics.bytes()') <= 20 * 2 ** 20
    assert not any(u.endswith(('_even.json', '_game.json')) for u in pg.asked)      # the first view needs no tile lists
    pg.evaluate('CyMap.current.look(0, 0, 3000)')
    pg.wait_for_timeout(800)
    assert pg.evaluate('CyMap.current.pics.bytes()') <= 200 * 2 ** 20
    assert any('/street_even/' in u for u in pg.asked)          # near, the tiles come


def test_two_fingers_carry_the_map_with_them(opened):
    """Both fingers 40 px to the right: the map under them goes 40 px to the right, no nearer and no farther."""
    pg = ready(opened(width=375, height=812))
    got = pg.evaluate("""() => { const c = document.querySelector('canvas'), v = CyMap.current, b = c.getBoundingClientRect();
        c.setPointerCapture = () => {}; v.look(0, 0, 4000);
        const at = { 1: 100, 2: 200 }, say = (t, id) => c.dispatchEvent(new PointerEvent(t, { pointerId: id, clientX: b.left + at[id], clientY: b.top + 300 }));
        const x = v.toX(0), span = v.span(); say('pointerdown', 1); say('pointerdown', 2);
        for (let i = 0; i < 40; i++) for (const id of [1, 2]) { at[id] += 1; say('pointermove', id); }
        return [v.toX(0) - x, v.span() / span]; }""")
    assert abs(got[0] - 40) < 1.5 and abs(got[1] - 1) < 0.01, got


def test_the_browsers_own_keys_stay_its_own(opened):
    pg = ready(opened())
    taken = pg.evaluate("""() => [['-', { ctrlKey: true }], ['ArrowLeft', { altKey: true }], ['ArrowLeft', {}]].map(([key, more]) =>
        !document.querySelector('canvas').dispatchEvent(new KeyboardEvent('keydown', { key, cancelable: true, ...more })))""")
    assert taken == [False, False, True]


def test_a_phone_never_holds_a_whole_picture_at_full_size(opened):
    """Four of them side by side were 256 MB."""
    pg = ready(opened(hash_=f'#mode=changes&now={IDS[1]}&at=0,0,2100', width=375, height=812))
    pg.locator('.map-wait').wait_for(state='hidden')
    pg.wait_for_timeout(500)
    assert 0 < pg.evaluate('CyMap.current.pics.bytes()') <= 64 * 2 ** 20


# ---- a file that does not come --------------------------------------------------------------------------------------

@pytest.mark.parametrize('name', ['index', 'stats'])
def test_no_versions_says_so_and_can_be_asked_again(opened, name):
    down = ['/versions.json']
    pg = opened(name, down=down)
    pg.get_by_text('did not load.').locator('visible=true').wait_for()
    down.clear()
    pg.get_by_role('button', name='Try again').click()
    ready(pg)
    assert not pg.errors


def test_a_lost_file_or_picture_says_so_once_and_can_be_asked_again(opened):
    down = [f'{IDS[0]}/objects.json', '.webp']
    pg = ready(opened(hash_='#mode=changes&now=' + IDS[1], down=down))
    pg.get_by_text('The objects did not load.').wait_for()
    pg.locator('.map-lost').wait_for()
    asked = len(pg.asked)
    pg.evaluate('CyMap.current.redraw()')
    pg.wait_for_timeout(300)
    assert len(pg.asked) == asked                               # not asked for again on every frame
    down.clear()
    pg.locator('.map-lost [data-retry]').click()
    pg.wait_for_selector('[data-change="box"]')
    pg.locator('.map-lost').wait_for(state='hidden')
    pg.locator('.map-wait').wait_for(state='hidden')
    assert not pg.errors


def test_the_empty_stage_says_it_is_loading_until_a_picture_is_there(opened):
    pg = opened()
    held = []
    pg.route('**/*.webp', lambda route: held.append(route))
    pg.reload()
    ready(pg)
    assert pg.locator('.map-wait').is_visible()
    pg.wait_for_timeout(200)
    pg.unroute('**/*.webp')
    for route in held:
        route.fulfill(content_type='image/svg+xml', body=PIXEL)
    pg.locator('.map-wait').wait_for(state='hidden')


# ---- a phone --------------------------------------------------------------------------------------------------------

def test_a_phone_keeps_the_bar_and_folds_the_panel(opened):
    pg = ready(opened(width=375, height=812))
    box = pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect();
        return {bar: r('.nav-tabs').bottom, tabs: r('.sec-tabs').bottom, map: r('.map-stage').top, end: r('.map-stage').bottom,
                wide: document.documentElement.scrollWidth}; }""")
    assert 0 < box['bar'] <= box['tabs'] <= box['map'] + 1 and box['end'] <= 813 and box['wide'] <= 375, box
    fold = pg.locator('.map-fold')
    assert not pg.locator('.map-list').is_visible()
    fold.click()
    assert pg.locator('.map-list').is_visible() and fold.get_attribute('aria-expanded') == 'true'


# ---- Map stats ------------------------------------------------------------------------------------------------------

def test_stats_joins_the_maps_that_moved_nothing_and_sorts(opened):
    pg = ready(opened('stats'))
    dates = "() => [...document.querySelectorAll('table.ms td.name')].map(td => td.firstChild.textContent)"
    changed = [v['id'][:10] for i, v in enumerate(VERSIONS) if not i or v['changes']][::-1]
    assert pg.evaluate(dates) == changed and len(changed) < len(IDS)
    assert pg.evaluate("document.querySelectorAll('table.ms tbody tr:first-child td').length") == len(DATA['columns']) + 1
    head = pg.locator('table.ms th[data-col="box"]')
    head.click()
    top = pg.evaluate("[...document.querySelectorAll('table.ms td[data-col=box]')].map(td => +td.dataset.sort)")
    assert top == sorted(top, reverse=True) and head.get_attribute('aria-sort') == 'descending'
    head.click()
    head.click()
    assert pg.evaluate(dates) == changed and not pg.errors      # the third click: the table's own order


def test_the_charts_words_do_not_meet(opened):
    for width in (1440, 375):
        pg = ready(opened('stats', width=width))
        hits = pg.evaluate("""() => { const t = [...document.querySelectorAll('.ms-chart text')].map(e => [e.textContent, e.getBoundingClientRect()]);
            return t.flatMap(([a, r], i) => t.slice(i + 1).filter(([, q]) => r.left < q.right && q.left < r.right && r.top + 2 < q.bottom && q.top + 2 < r.bottom)
              .map(([b]) => a + ' / ' + b)); }""")
        assert hits == [], width
        assert pg.evaluate('document.documentElement.scrollWidth') <= width
