"""The Christmas Broker's items (build 6938) are not the shop's: no souls price, a tab of their own, and the catalog
pages keep what fits between the game's painted price tapes."""
import json

import pytest

from pipeline.abilities import fill, shop_terms
from pipeline.item_table import evaluate, in_shop, snapshot
from tests.helpers import ROOT

GENERIC = {'m_nItemPricePerTier': [0, 800, 1600, 3200, 6400, 9999],
           'm_flChristmasBrokerStockMinutesPerTier': [0.0, 7.0, 14.0, 21.0, 28.0, 0.0],
           'm_nChristmasBrokerItemPricePerTier': [0, 0, 0, 0, 0, 0]}
SOLD = {'m_iItemTier': 'EModTier_2'}
BROKER = {'m_iItemTier': 'EModTier_2', 'm_eChristmasBrokerTier': 'EModTier_2'}
LEFTOVER = {'m_iItemTier': 'EModTier_2', 'm_bNotPurchasable': True}


def test_only_the_shops_items_have_the_shops_price():
    assert shop_terms(SOLD, GENERIC) == {'cost': 1600}
    assert shop_terms(BROKER, GENERIC) == {'broker': 14.0, 'cost': 0}
    assert shop_terms(LEFTOVER, GENERIC) == {'not_sold': True}


def test_a_broker_tier_without_a_stock_time_is_an_error():
    with pytest.raises(ValueError):
        shop_terms(BROKER, {'m_nItemPricePerTier': [0, 800, 1600]})


def test_the_item_table_gives_them_no_price_and_no_place_in_the_shop():
    prices = GENERIC['m_nItemPricePerTier']
    assert evaluate(SOLD, prices)['cost'] == snapshot(SOLD, prices)['cost'] == 1600 and in_shop(SOLD)
    for item in (BROKER, LEFTOVER):
        assert evaluate(item, prices)['cost'] is None and snapshot(item, prices)['cost'] is None
        assert not in_shop(item)


def test_a_line_the_game_writes_only_in_a_match_reads_as_nothing():
    text = 'Paused while you are dead.</span>{s:ability_status}<br>Every {s:PulseInterval}s.'
    assert fill(text, {'PulseInterval': '2'}) == 'Paused while you are dead.\nEvery 2s.'


def test_broker_items_stand_on_their_own_tab(monkeypatch):
    from builders import shop_page
    monkeypatch.setattr('builders.trail.last_change', lambda key: None)
    items = [{'file': 'abilities.vdata', 'id': f'upgrade_{n}', 'name': n.title(), 'alive': True}
             for n in ('basic', 'sled', 'egg')]
    base = {'slot': 'WeaponMod', 'activation': 'Passive'}
    cards = {'upgrade_basic': {'item': {**base, 'tier': '1', 'cost': 800}},
             'upgrade_sled': {'item': {**base, 'tier': '1', 'broker': 7.0, 'cost': 0}},
             'upgrade_egg': {'item': {**base, 'tier': '1', 'not_sold': True}}}
    html, tips = shop_page.shop_html(items, cards, '../')
    pages = {p.split('"', 1)[0]: p for p in html.split('data-page="')[1:]}
    assert 'Basic' in pages['w'] and 'Sled' not in pages['w'] and 'Egg' not in pages['w']
    assert 'Sled' in pages['b'] and '<b>Tier 1</b><span>7:00</span>' in pages['b'] and 'Basic' not in pages['b']
    assert 'Sled' not in pages['all'] and 'Not for sale' in pages['all'] and 'Removed or disabled' not in pages['all']
    assert 'Tier 1</span>' in json.loads(tips)['upgrade_sled'] and '800' not in json.loads(tips)['upgrade_sled']
    # without his items the tab is gone
    html, _ = shop_page.shop_html(items[:1], cards, '../')
    assert 'data-gs="b"' not in html and 'data-page="b"' not in html


def test_the_catalog_pages_hold_every_item_on_sale():
    """The tiers are painted into the page's art: more rows than its box has run over the next tier's price (6938:
    69 items that are not sold pushed tiers 1 and 2 over the 3200 and 6400 tapes)."""
    from builders.game_shop import CATEGORIES, PITCH_Y, tier_box
    from builders.shop_page import on_sale
    cards = json.loads((ROOT / 'data' / 'abilities.json').read_text(encoding='utf-8'))['abilities']
    items = [c['item'] for c in cards.values() if c.get('item') and not c.get('last') and on_sale(c['item'])]
    bottom = {1: 480, 2: 480, 3: 960, 4: 960}        # the lower tiers' row origin, the page's end
    for key, slot, *_ in CATEGORIES:
        for t in (1, 2, 3, 4):
            _, top, per = tier_box(key, t)
            n = sum(1 for i in items if i['slot'] == slot and i['tier'] == str(t))
            assert 0 < n <= per * ((bottom[t] - top) // PITCH_Y), (slot, t, n)


def test_no_card_text_keeps_a_token_name_of_the_match():
    assert 'ability_status' not in (ROOT / 'data' / 'abilities.json').read_text(encoding='utf-8')
