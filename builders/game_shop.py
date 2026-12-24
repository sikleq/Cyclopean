"""The Items page as the game's shop: tabs on the left (All Items, Weapon, Spirit, Vitality and, while the
game has his items, the Christmas Broker), the game's paper cards per category and tier, round for active
items. Every tab is one plain board with a line per tier, its price at the left, small enough to see at once
(owner 2026-12-22/23: the game's full-size catalog pages were "too huge"). Hovering a card dims the rest,
lights up what it builds from and into, shows the item's tooltip and plays the category's hover sound.

A card is the game's own (panorama/styles/citadel_shop_mod_view.css), in its design pixels; see docs/shop.md.
The tooltips are a separate file (items/shop-tips.json) the page loads on the first hover."""
from __future__ import annotations

import json

from .common import display_name, entity_icon, esc, icon, slug
from .hero_page import prop_rows

# (css key, slot in the data, tab name, tab icon art, tab click sound ui_shop_panel_<x>), game order
CATEGORIES = (('w', 'WeaponMod', 'Weapon', 'weapon', 'weapon'), ('s', 'Tech', 'Spirit', 'spirit', 'magic'),
              ('v', 'Armor', 'Vitality', 'vitality', 'vitality'))
HOVER_SOUNDS = {'w': 11, 's': 11, 'v': 10}      # ui_shop_mod_hover_<cat>_01..NN
PRICES = {1: 800, 2: 1600, 3: 3200, 4: 6400}    # generic_data m_nItemPricePerTier
# the game's fonts (VALVEOracle for names, VALVEPulp for prices) are not in the VPK: close free ones
FONTS = ('Archivo+Narrow:wght@600;700', 'Fredoka:wght@600')      # families, joined to the site's request
TIPS_FILE = 'shop-tips.json'
# the line the game writes over that tab (Citadel_Shop_ChristmasBrokerItems_Note)
BROKER_NOTE = 'These items are offered by the Broker during the match and cannot be bought in the shop.'


def clock(minutes: float) -> str:
    """A match time: 7.0 -> '7:00'."""
    sec = round(minutes * 60)
    return f'{sec // 60}:{sec % 60:02d}'


def _name(e: dict) -> str:
    return display_name(e)


def card_html(e: dict, card: dict | None, rel: str, used_in: list[str], n: int, cat: str, tier: int) -> str:
    """One card: paper of its category and tier (`p-w1` … `p-v4`; Street Brawl's T5 takes the dark T4
    card). `n`: its place in the tier (the game picks the torn-edge icon mask by it)."""
    info = (card or {}).get('item') or {}
    name = _name(e)
    href = slug(e['file'], e['id']).split('/', 1)[1]
    active = info.get('activation') == 'Active'
    src = entity_icon(e['file'], e['id'], 'item', rel)
    # no art in the game ever: the site's "?" (owner 2026-10-21, question 12: the empty arch read as a broken shop)
    img = f'<img src="{esc(src)}" alt="" loading="lazy">' if src else '<span class="glyph g-unknown"></span>'
    cls = f'gcard p-{cat}{min(max(tier, 1), 4)}' + (' act' if active else f' m{n % 3 + 1}')
    imbue = '<span class="gc-imb">Imbue</span>' if info.get('imbue') else ''
    return (f'<a class="{cls}" href="{esc(href)}" data-id="{esc(e["id"])}" '
            f'data-comp="{esc(" ".join(info.get("components") or []))}" data-up="{esc(" ".join(used_in))}" '
            f'data-search="{esc(name.lower())}"><span class="gc-ic">{img}</span>{imbue}'
            f'<span class="gc-nm">{esc(name)}</span></a>')


def _section_rows(card: dict, rel: str) -> str:
    out = []
    stats = (card.get('important') or []) + (card.get('basic') or [])
    if stats:
        out.append(f'<table class="kvt gt-stats">{prop_rows(stats, rel)}</table>')
    for s in card.get('sections') or []:
        kind = s.get('type') or 'Passive'
        cd = next((p['value'] for p in s.get('props', []) if p.get('prop') == 'AbilityCooldown'), '')
        props = [p for p in s.get('props', []) if p.get('prop') != 'AbilityCooldown']
        head = (f'<div class="gt-bar {esc(kind.lower())}"><span>{esc(kind)}</span>'
                + (f'<span class="gt-cd">{esc(cd)}</span>' if cd else '') + '</div>')
        desc = f'<p class="gt-desc">{esc(s["desc"])}</p>' if s.get('desc') else ''
        rows = f'<table class="kvt">{prop_rows(props, rel)}</table>' if props else ''
        out.append(f'<div class="gt-sec">{head}{desc}{rows}</div>')
    return ''.join(out)


def tooltip_html(e: dict, card: dict | None, cat: str, rel: str, names: dict[str, str], up: list[str]) -> str:
    """The item tooltip (citadel_tooltip_mod_details): the category's header strip with the name and the
    price, innate stats, the Active / Passive sections, what it builds from and into — and, ours, the
    last patch that changed it."""
    from .render import pip
    from .trail import last_change
    card = card or {}
    info = card.get('item') or {}
    cost = info.get('cost')
    souls = icon('prop:souls', rel)
    price = (f'<span class="gt-cost"><img src="{esc(souls)}" alt="">{esc(cost)}</span>' if cost and souls
             else f'<span class="gt-cost">{esc(cost)}</span>' if cost else '')
    if 'broker' in info:         # the game's ModBrokerTierLabel stands where the price does
        price = f'<span class="gt-cost">Tier {esc(info.get("tier"))}</span>'
    links = []
    for label, ids in (('Upgrades from', info.get('components') or []), ('Upgrades to', up)):
        named = [names[i] for i in ids if i in names]
        if named:
            links.append(f'<div class="gt-comp"><b>{label}</b> {esc(", ".join(named))}</div>')
    last = last_change(f"{e['file']}:{e['id']}")
    if last:
        links.append(f'<div class="gt-last"><b>Last change</b> {pip(last[1])} {esc(last[0]["date"])}</div>')
    return (f'<div class="gtip {cat}"><div class="gt-head"><span class="gt-name">{esc(_name(e))}</span>{price}</div>'
            f'<div class="gt-body">{_section_rows(card, rel)}{"".join(links)}</div></div>')


def tabs_html(rel: str, broker: bool = False) -> str:
    def tab(key: str, img: str, label: str, panel: str) -> str:
        return (f'<button class="gs-tab {key}" data-gs="{key}" data-panel="{panel}" data-tooltip="{label}" '
                f'aria-label="{label}"><img src="{rel}icons/shop/tab_{img}.webp" alt=""></button>')
    # All Items plays the starred click, like the game's Builds / Popular / All Items tabs
    tabs = [tab('all', 'all', 'All Items', 'starred')] + [tab(k, art, f'{nm} Items', panel)
                                                         for k, _, nm, art, panel in CATEGORIES]
    if broker:                  # below the categories, as in the game (#ChristmasBrokerNav)
        tabs.append(tab('b', 'broker', 'Christmas Broker Items', 'starred'))
    sound = ('<button class="gs-sound on" data-tooltip="Shop sounds" aria-label="Shop sounds" aria-pressed="true">'
             '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 6h3l4-3v10l-4-3H2z"/>'
             '<path class="w" d="M11 5.5c1 .8 1 4.2 0 5M12.8 4c1.9 1.6 1.9 6.4 0 8"/></svg></button>')
    return f'<nav class="gs-tabs">{"".join(tabs)}{sound}</nav>'


class Shop:
    """The items the shop sells and how to read them (built by shop_page.shop_html)."""

    def __init__(self, shop: list[dict], cards: dict, rel: str, used_in: dict[str, list[str]], tier_of, slot_of):
        self.shop, self.cards, self.rel, self.used_in = shop, cards, rel, used_in
        self.tier_of, self.slot_of = tier_of, slot_of

    def cat(self, e: dict) -> str:
        return next((c[0] for c in CATEGORIES if c[1] == self.slot_of(e)), 'w')

    def group(self, cat: str, tier: int, items: list[dict] | None = None) -> list[dict]:
        return sorted((e for e in (self.shop if items is None else items)
                       if self.cat(e) == cat and (tier == 0 or self.tier_of(e) == tier)), key=_name)

    def cards_html(self, items: list[dict], tier: int | None = None) -> str:
        return ''.join(card_html(e, self.cards.get(e['id']), self.rel, self.used_in.get(e['id'], []), i,
                                 self.cat(e), tier or self.tier_of(e) or 1) for i, e in enumerate(items))


def board(rows: list[tuple[str, str, str]], cls: str, head: str = '') -> str:
    """One board of the shop: (tier, what stands under it, the cards' html) per line, `head` over them."""
    body = ''.join(f'<div class="gs-row" data-search-group><div class="gs-tier"><b>{tier}</b><span{" class=souls" if under.isdigit() else ""}>{under}</span></div>{cols}</div>'
                   for tier, under, cols in rows)
    return f'<div class="gs-board {cls}" data-search-group>{head}{body}</div>'


def _head() -> str:
    names = ''.join(f'<span class="{c[0]}">{c[2]}</span>' for c in CATEGORIES)
    return f'<div class="gs-row gs-head"><span></span>{names}</div>'


def _cols(s: Shop, tier: int, items: list[dict] | None = None, paper: int | None = None) -> str:
    """The three categories side by side: their cards of a tier (0 = any), on `paper`'s tier when given."""
    return ''.join(f'<div class="gs-col">{s.cards_html(s.group(c[0], tier, items), paper)}</div>' for c in CATEGORIES)


def catalog_page(s: Shop, cat: str) -> str:
    rows = [(f'Tier {t}', str(PRICES[t]), f'<div class="gs-col">{s.cards_html(s.group(cat, t))}</div>')
            for t in (1, 2, 3, 4)]
    return f'<section class="gs-page {cat}" data-page="{cat}" hidden>{board(rows, "one")}</section>'


def broker_page(s: Shop, broker: list[dict]) -> str:
    """The Christmas Broker's stock: the match time he stocks a tier at (the game's ShowBrokerStockTime) in place of
    the price, under the game's note."""
    rows = []
    for t in (1, 2, 3, 4):
        mine = [e for e in broker if s.tier_of(e) == t]
        if mine:
            rows.append((f'Tier {t}', clock(s.cards[mine[0]['id']]['item']['broker']), _cols(s, t, mine)))
    return (f'<section class="gs-page b" data-page="b" data-search-group hidden><p class="gs-note">{esc(BROKER_NOTE)}</p>'
            f'{board(rows, "three", _head())}</section>')


def all_page(s: Shop, brawl: list[dict], gone: list[dict], unsold: list[dict] = ()) -> str:
    """All Items: the three categories side by side, then Street Brawl's draft-only T5, what is not for sale and the
    items no longer sold."""
    rows = [(f'Tier {t}', str(PRICES[t]), _cols(s, t)) for t in (1, 2, 3, 4)]
    if brawl:
        rows.append(('Tier 5', 'Street Brawl draft', _cols(s, 0, brawl, 4)))
    out = [board(rows, 'three', _head())]
    # an item the game never drew is one it never released (Stabilizing Tripod: disabled since the first build we
    # have, no art): a shelf of its own, apart from what was sold and removed (owner 2026-10-21, question 12)
    unreleased = [e for e in gone if not entity_icon(e['file'], e['id'], 'item', s.rel)]
    removed = [e for e in gone if e not in unreleased]
    # "Not for sale": what another item leaves in the slot (m_bNotPurchasable)
    for title, items, tier, cls in (('Not for sale', unsold, None, ''), ('Removed or disabled', removed, 1, ' gone'),
                                    ('Never released', unreleased, 1, ' gone')):
        if items:
            out.append(f'<div data-search-group><h2 class="gs-shelf">{title}</h2><div class="gs-board extra{cls}"><div class="gs-col">'
                       f'{s.cards_html(sorted(items, key=_name), tier)}</div></div></div>')
    return f'<section class="gs-page all" data-page="all" hidden>{"".join(out)}</section>'


def game_shop_html(shop: list[dict], brawl: list[dict], gone: list[dict], cards: dict, rel: str,
                   used_in: dict[str, list[str]], tier_of, slot_of, broker: list[dict] = (),
                   unsold: list[dict] = ()) -> tuple[str, str]:
    """The whole shop: (page html, tooltips json). Tabs, a page per category, All Items, the Broker's."""
    s = Shop(shop, cards, rel, used_in, tier_of, slot_of)
    every = [*shop, *brawl, *broker, *unsold, *gone]
    names = {e['id']: _name(e) for e in every}
    tips = {e['id']: tooltip_html(e, cards.get(e['id']), s.cat(e), rel, names, used_in.get(e['id'], []))
            for e in every}
    pages = ''.join(catalog_page(s, c[0]) for c in CATEGORIES) + all_page(s, brawl, gone, unsold)
    if broker:
        pages += broker_page(s, broker)
    sounds = ' '.join(f'{k}:{n}' for k, n in HOVER_SOUNDS.items())
    # pages start hidden and the script opens one; without the script they all show
    noscript = '<noscript><style>.gs-page[hidden] { display: block; }</style></noscript>'
    html = (f'{noscript}<div class="gshop" data-sfx="{rel}sounds/shop/" data-tips="{TIPS_FILE}" '
            f'data-hover="{sounds}">{tabs_html(rel, bool(broker))}<div class="gs-pages">{pages}</div></div>')
    return html, json.dumps(tips, ensure_ascii=False, separators=(',', ':'))
