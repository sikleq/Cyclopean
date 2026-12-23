# Items page = the game's shop

`items/index.html` has the game's shop tabs on the left (All Items, Weapon, Spirit, Vitality, the game's order; the
Christmas Broker while the game has his items) and the game's cards, a line per tier with its price at the left. Code:
`builders/game_shop.py` (tabs, boards, tooltips), `builders/shop_page.py` (which item goes where),
`site/css/13-shop.css`, `site/js/05-shop.js` (`gshop`).

Until 2026-12-23 every category was the game's full catalog page ("Fairfax", "MPS", "Curiosity Catalog" with painted
price tapes) as wide as the window, All Items a paper board two screens long. The owner: "simplify it, everything is
too huge". The page art (`icons/shop/bg_*`, `all_head`, `price_t*`) is no longer drawn; the files are still there.

## Where it comes from (tracker, `game/citadel/pak01_dir/panorama/`)

| What | Source |
|---|---|
| shop root, tabs | `layout/citadel_hud_hero_shop.xml`, `styles/citadel_hud_hero_shop.css` |
| category pages (one layout, re-skinned) | `layout/citadel_shop_mods_filtered.xml` + `.css` (`.showingWeapon/Tech/Armor`) |
| a card | `layout/citadel_shop_mod_view.xml` + `.css` |
| the tooltip | `layout/tooltips/citadel_tooltip_mod_details.xml` + `.css` |
| sounds | `soundevents/ui.vsndevts` (`UI.Shop.Mod.Hover.*`, `UI.Shop.Mod.*.Click`) |
| the Broker's tab icon | `images/seasonal/2026/xmas_broker_icon_blk` (`tab_broker.webp`; kept when the game drops it) |
| prices | `scripts/generic_data.vdata` `m_nItemPricePerTier` = 800 / 1600 / 3200 / 6400 |

There is no shop JavaScript in the game: order, states and tooltips are native code. Cards in a tier
are in name order (checked against the game, 2026-10-03).

## Boards

- `--u` is one of the game's design px in css px: 0.8 to 1, so that 19 cards (Weapon's tier 3, the longest line) fill the
  board's width. A card is 76 x 114 with a 3px margin.
- A category: a line per tier, all four on one screen. All Items: the same lines with the three categories side by side
  (7 + 6 + 6 cards), then Street Brawl's draft-only T5 on the dark cards. Below it "Not for sale", "Removed or disabled",
  "Never released".
- Below 820px a tier is one flow of cards under its line, four in a row on a phone; the card's paper tells the category.

## Christmas Broker (a tab while the game has his items, build 6938)

Items with `m_eChristmasBrokerTier` "are offered by the Broker during the match and cannot be bought in the shop"
(`Citadel_Shop_ChristmasBrokerItems_Note`, the line over the tab). Their `m_iItemTier` is no price: they cost
`m_nChristmasBrokerItemPricePerTier` (0) and come at `m_flChristmasBrokerStockMinutesPerTier` (7 / 14 / 21 / 28 min),
both in `generic_data.vdata`; `pipeline/abilities.shop_terms` writes `broker` (the minute) and `cost` into the card.
The game shows them on their own tab (`EShopTab_ChristmasBroker`, `.showingChristmasBroker`): All Items' paper and
columns, "Tier N - time" instead of the price sticker. Ours (`game_shop.broker_page`, `#broker`) is a board like the
others with that time in place of the price. It goes when
no live item has a Broker tier. Items with `m_bNotPurchasable` (White Elephant's gift, the hatched Six Geese) are "Not
for sale" under All Items. Neither kind is in the catalogs, Item Stats or the home count (`shop_page.on_sale`).

## A card and hover

- Paper per category and tier (`cards/card_backer_<cat>_t<N>`), cut by the torn silhouette with the
  folded corner (`shop/card_backer_png`); tier 4 is the dark card with light names.
- Passive item: square art with a torn edge (`icon_mask01..03` at half strength, by place in the tier).
  Active item: round art under an arched card. Imbue items: the IMBUE strip over the art.
- Item art is the shop art (`m_strShopIconLarge`, colour), not the HUD mask.
- Names: 15px, two lines, words never break; one too wide or too tall shrinks until it fits inside the card
  (the game's `text-overflow: shrink`; "Sharpshooter" → 12.5px), again after the window width changes.
- Hover (`HoveringItem`): every other card dims; what the item builds from lights up with a white
  outline; what it builds into pulses (scale 1.1 → 1.25, 2 s); the tooltip opens left of the card (right
  when there is no room); the category's hover sound plays. The tooltip also says the last patch that
  changed the item (ours).
- Not shown: Owned / Can't afford / Sell / the popular-item hero badge — they need a player in a match.

## Performance (measured 2026-10-03, 1600px window)

| | before | after |
|---|---|---|
| hover a card (style + layout) | 10.5 ms median, 33 ms max | 1.2 ms, 2.6 ms |
| open All Items | 246 ms | 11.5 ms |
| DOM nodes / page html (gzip) | 3261 / ~45 KB | 1806 / 15 KB |

- The rest dims under ONE layer over the board (`.gs-board::after`), the lit cards rise above it; no
  filter on 150 cards. A hover changes the classes of the few cards involved only; `hovering` stays on the
  board while the pointer crosses the gaps (90 ms).
- Cards are `contain: layout style`; Street Brawl and the removed items render when scrolled to
  (`content-visibility: auto`).
- Tooltips are `items/shop-tips.json` (26 KB gzip), fetched on the first pointer over the shop.

## Sounds

| Action | Event | Files (`sounds/shop/`) | Played at |
|---|---|---|---|
| hover a card | `UI.Shop.Mod.Hover.{Weapon,Spirit,Vitality}` | `hover_<w/s/v>_NN`, random of 11 / 11 / 10 | -14 / -12 / -15 dB, pitch 1.2 |
| click a tab | `UI.Shop.Mod.{Weapon,Magic,Vitality,Starred}.Click` | `panel_<x>` + random `page_NN` | -6 dB, page -3 dB under it |

Browsers allow sound only after a click or a key on the page; the speaker button under the tabs turns
them off (remembered in the browser).

Open the built site over http (`python -m http.server -d dist`), not as `file://`: browsers block CSS
masks and `fetch` there, so the tabs and cards lose their shapes and the sounds do not load.

## Refreshing the assets

`python tools/extract_shop_assets.py` (needs the game installed and Source2Viewer-CLI, like
`tools/extract_icons.py`) writes `icons/shop/*.webp` and `sounds/shop/*.mp3`. Re-run it when the shop's
look changes; the fonts (VALVEOracle, VALVEPulp) are not in the VPK — Archivo Narrow and Fredoka stand in.
It also writes the hero page's stat-panel art: `icons/shop/panel_{w,v,s}.webp` (catalog_tooltip_bg_modifies_*),
`icons/shop/scale_spirit.webp` (keystat_spirit_arrow; not drawn since 2026-12-23) and the Boon Rewards card's icons `icons/shop/boon_*.svg`
(hud/unlock_icon, hud/ap_icon and the property icons of ability_property_icons.css; docs/pages.md, Hero / unit
stats).
