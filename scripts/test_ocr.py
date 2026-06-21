"""Прогон OCR на статичном скриншоте или кадре из видео.

Использование:
    python -m scripts.test_ocr path/to/screenshot.png

Режет изображение по координатам карточек из src/config/coords.py,
прогоняет каждую через EasyOCR и печатает таблицу результатов.

Если у тебя не полный скриншот 1920×1080, а только область маркетплейса —
добавь флаг --crop-only, тогда координаты карточек будут считаться
относительно угла самого файла (а не абсолютно от экрана).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

try:
    import cv2
    import numpy as np
except ImportError:
    print("Установи: pip install opencv-python numpy")
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import coords  # noqa: E402

try:
    from src.core import ocr
except ImportError as err:
    print(f"Не могу импортировать OCR: {err}")
    print("Установи: pip install easyocr")
    sys.exit(1)


def _extract_cards(img: np.ndarray, crop_only: bool) -> list[tuple[int, np.ndarray, np.ndarray]]:
    """Вернуть [(index, title_img, price_img), ...] для всех 6 карточек."""
    h, w = img.shape[:2]
    if crop_only:
        # скриншот уже равен MARKETPLACE_REGION — сдвигать на его origin не надо
        offset_x, offset_y = coords.MARKETPLACE_REGION[0], coords.MARKETPLACE_REGION[1]
    else:
        offset_x = offset_y = 0

    out = []
    for i in range(coords.CARDS_PER_PAGE):
        ox, oy = coords.card_origin(i)
        if crop_only:
            ox -= coords.MARKETPLACE_REGION[0]
            oy -= coords.MARKETPLACE_REGION[1]

        trx, try_, trw, trh = coords.CARD_TITLE_REGION
        prx, pry, prw, prh = coords.CARD_PRICE_REGION

        title = img[oy + try_ : oy + try_ + trh, ox + trx : ox + trx + trw]
        price = img[oy + pry : oy + pry + prh, ox + prx : ox + prx + prw]

        if title.size == 0 or price.size == 0:
            # координаты вылезли за границы скриншота — пропускаем
            continue
        out.append((i, title, price))
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    crop_only = "--crop-only" in sys.argv
    if len(args) != 1:
        print(__doc__)
        return 1

    src = Path(args[0]).resolve()
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if img is None:
        print(f"не могу прочитать: {src}")
        return 2

    print(f"скриншот: {src}")
    print(f"размер:   {img.shape[1]}×{img.shape[0]}")
    print(f"режим:    {'только маркетплейс' if crop_only else 'полный экран 1920×1080'}")
    print()

    print("Инициализация EasyOCR (первый запуск может долго качать модели)...")
    t0 = time.time()
    ocr.warmup()
    print(f"  готово за {time.time() - t0:.1f}s\n")

    print(f"{'#':<3}{'TITLE':<50}{'PRICE':<15}")
    print("-" * 68)

    cards = _extract_cards(img, crop_only)
    for idx, title_img, price_img in cards:
        t0 = time.time()
        title = ocr.read_text(title_img)
        price_raw = ocr.read_text(price_img)
        price = ocr.parse_price(price_raw)
        dt = time.time() - t0

        title_s = (title[:47] + "...") if len(title) > 50 else title
        price_s = f"{price}" if price is not None else f"?({price_raw!r})"
        print(f"{idx:<3}{title_s:<50}{price_s:<15} ({dt:.1f}s)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
