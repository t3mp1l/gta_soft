from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import numpy as np

from ..config import coords
from . import ocr
from .capture import get_capture
from .logger import get_logger


_TITLE_TRAILING_PRICE_RE = re.compile(
    r"(?<!\d)(?:\d{1,3}(?:\s\d{3})+|\d+)\s*$"
)


def _clean_title(raw: str) -> str:
    # title-регион по высоте перекрывается с price-регионом (в ТЗ §6.3 специально
    # взят широкий диапазон под 1- и 2-строчные названия). OCR сливает в один
    # текст и название, и цену: "Аренда Vapid Predator (3 - 10 ч.) 2 222$ за
    # час". Отрезаем по первому $, затем последнюю числовую группу в конце
    # (это и есть цена перед $). Жадно не рубим — lookbehind (?<!\d) не даёт
    # захватить цифры внутри названия ("Vulcar 850R 1997", "W5 H90 LCI 2021").
    text = raw
    if "$" in text:
        text = text.split("$", 1)[0]
        text = _TITLE_TRAILING_PRICE_RE.sub("", text)
    return text.strip(" ,.:;-\t\n")


@dataclass
class ParsedItem:
    card_index: int
    title: str
    price: Optional[int]
    price_raw: str = ""

    @property
    def is_valid(self) -> bool:
        return bool(self.title) and self.price is not None


def scan_marketplace() -> list[ParsedItem]:
    cap = get_capture()
    screenshot = cap.grab(coords.MARKETPLACE_REGION)

    mx, my = coords.MARKETPLACE_REGION[0], coords.MARKETPLACE_REGION[1]

    parsed: list[ParsedItem] = []
    log = get_logger()
    for index in range(coords.CARDS_PER_PAGE):
        ax, ay = coords.card_origin(index)
        lx = ax - mx
        ly = ay - my

        trx, try_, trw, trh = coords.CARD_TITLE_REGION
        prx, pry, prw, prh = coords.CARD_PRICE_REGION

        title_img = screenshot[ly + try_ : ly + try_ + trh, lx + trx : lx + trx + trw]
        price_img = screenshot[ly + pry : ly + pry + prh, lx + prx : lx + prx + prw]

        title_raw = ocr.read_text(title_img, mode="text") if title_img.size > 0 else ""
        title = _clean_title(title_raw)
        price_raw = ocr.read_text(price_img, mode="digits") if price_img.size > 0 else ""
        price = ocr.parse_price(price_raw)

        # сырой OCR-вывод нужен для диагностики расхождения "видимая цена vs
        # распарсенная": без него непонятно — OCR промахнулся или нормализация.
        log.debug(
            f"[OCR] card={index} title={title!r} price_raw={price_raw!r} price={price}"
        )

        parsed.append(
            ParsedItem(card_index=index, title=title, price=price, price_raw=price_raw)
        )

    return parsed


def ocr_failure_rate(items: list[ParsedItem]) -> float:
    if not items:
        return 1.0
    failed = sum(1 for i in items if not i.is_valid)
    return failed / len(items)
