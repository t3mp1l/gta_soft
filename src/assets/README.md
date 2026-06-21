# assets — reference images

This folder holds PNG templates for `cv2.matchTemplate`. The images are environment-specific reference crops of the target application's UI.

Until these files are present, the app builds and the UI works, but the recognition loop and parsing won't act — this is expected behavior.

## Naming and capture rules

- Format: **PNG**, no transparency, no border
- Source screenshot resolution: **1920×1080** (native, no scaling)
- Crop tightly to the UI element (no extra background pixels)
- For buttons — the normal state (not hover, not pressed)
- File name must match exactly the list below

## Required files

| File | What to crop |
|---|---|
| `logo_marketplace.png` | The marketplace logo in the top-left corner (coordinate anchor) |
| `btn_search.png` | The search (magnifier) icon in the search field |
| `btn_buy_card.png` | The "buy" arrow on an item card |
| `confirm_buy.png` | The "Confirm" button in the purchase modal (if present) |
| `error_no_money.png` | The "not enough funds" text/banner |
| `error_item_gone.png` | The "item already bought" / "lot unavailable" text/banner |
| `success_marker.png` | The successful-purchase notification |
| `page_loaded_marker.png` | An element that appears ONLY after the list refreshes (page-loaded marker) |
