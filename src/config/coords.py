# Все координаты — для 1920x1080 без масштабирования.
# Регионы: (x, y, w, h). Точки: (x, y).
from __future__ import annotations

MARKETPLACE_REGION = (200, 60, 1700, 900)

SEARCH_BUTTON = (1637, 147)

# Координаты фиксированные: matchTemplate не годится, т.к. текст меняется с ценой
BUY_ITEM_BUTTON = (932, 925)

CARD_GRID_ORIGIN = (471, 174)
CARD_SIZE = (612, 190)
CARD_GAP = (18, 17)
CARD_COLS = 2
CARD_ROWS = 4
CARDS_PER_PAGE = CARD_COLS * CARD_ROWS

# Цена у разных лотов на одной и той же высоте — различие 1- vs 2-строчных
# тайтлов съедается в зоне названия. Старый широкий регион (h=60) залезал на
# зелёную строку "Дешевле на X$ в час" и parse_price возвращал мусорное 50$
# вместо реальной цены. Сужаем h до 32, y поднимаем на 10px.
CARD_TITLE_REGION = (150, 10, 460, 60)
CARD_PRICE_REGION = (150, 45, 430, 32)
CARD_BUY_BUTTON = (567, 30)

NOTIFICATION_REGION = (200, 60, 1700, 900)

OVERLAY_DEFAULT_POSITION = (10, 110)
OVERLAY_SIZE = (380, 340)


def card_origin(index: int) -> tuple[int, int]:
    if index < 0 or index >= CARDS_PER_PAGE:
        raise IndexError(f"card index out of range: {index}")
    col = index % CARD_COLS
    row = index // CARD_COLS
    x = CARD_GRID_ORIGIN[0] + col * (CARD_SIZE[0] + CARD_GAP[0])
    y = CARD_GRID_ORIGIN[1] + row * (CARD_SIZE[1] + CARD_GAP[1])
    return x, y


def card_buy_point(index: int) -> tuple[int, int]:
    ox, oy = card_origin(index)
    bx, by = CARD_BUY_BUTTON
    return ox + bx, oy + by
