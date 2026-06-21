"""Визуализация координат из src/config/coords.py на скриншоте.

Принимает путь к скриншоту 1920×1080 и рисует на нём все прямоугольники
и точки кликов. Результат сохраняется как <имя>_calibrated.png.

Использование:
    python -m scripts.calibrate path/to/screenshot.png

Если координаты «мажут» — подправь src/config/coords.py и перезапусти.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import cv2
    import numpy as np
except ImportError:
    print("Установи зависимости: pip install opencv-python numpy")
    sys.exit(1)

# чтобы импортировать src.config из корня проекта
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import coords  # noqa: E402

COLOR_REGION = (0, 255, 0)        # зелёный — основные области
COLOR_CARD = (255, 150, 0)        # оранжевый — границы карточек
COLOR_TITLE = (0, 200, 255)       # жёлтый — область названия
COLOR_PRICE = (255, 0, 255)       # маджента — область цены
COLOR_POINT = (0, 0, 255)         # красный — точки кликов


def draw_rect(img: np.ndarray, region: tuple[int, int, int, int], color, thickness=1, label: str = "") -> None:
    x, y, w, h = region
    cv2.rectangle(img, (x, y), (x + w, y + h), color, thickness)
    if label:
        cv2.putText(img, label, (x + 2, y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)


def draw_point(img: np.ndarray, point: tuple[int, int], color, label: str = "") -> None:
    x, y = point
    cv2.circle(img, (x, y), 6, color, 2)
    cv2.drawMarker(img, (x, y), color, markerType=cv2.MARKER_CROSS, markerSize=12, thickness=1)
    if label:
        cv2.putText(img, label, (x + 8, y + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)


def calibrate(src_path: Path) -> Path:
    img = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if img is None:
        print(f"не могу прочитать: {src_path}")
        sys.exit(2)

    h, w = img.shape[:2]
    if (w, h) != (1920, 1080):
        print(f"ВНИМАНИЕ: разрешение {w}×{h}, а должно быть 1920×1080. Координаты будут не на своих местах.")

    draw_rect(img, coords.MARKETPLACE_REGION, COLOR_REGION, 2, "MARKETPLACE_REGION")
    draw_rect(img, coords.NOTIFICATION_REGION, COLOR_REGION, 2, "NOTIFICATION_REGION")
    draw_point(img, coords.SEARCH_BUTTON, COLOR_POINT, "SEARCH")

    for i in range(coords.CARDS_PER_PAGE):
        ox, oy = coords.card_origin(i)
        cw, ch = coords.CARD_SIZE
        draw_rect(img, (ox, oy, cw, ch), COLOR_CARD, 1, f"card[{i}]")

        tx, ty, tw, th = coords.card_region(i, coords.CARD_TITLE_REGION)
        draw_rect(img, (tx, ty, tw, th), COLOR_TITLE, 1)

        px, py, pw, ph = coords.card_region(i, coords.CARD_PRICE_REGION)
        draw_rect(img, (px, py, pw, ph), COLOR_PRICE, 1)

        bp = coords.card_buy_point(i)
        draw_point(img, bp, COLOR_POINT, f"buy[{i}]")

    # легенда
    legend = [
        ("MARKETPLACE/NOTIFICATION region", COLOR_REGION),
        ("card border", COLOR_CARD),
        ("title OCR region", COLOR_TITLE),
        ("price OCR region", COLOR_PRICE),
        ("click points", COLOR_POINT),
    ]
    for i, (text, color) in enumerate(legend):
        y = 20 + i * 18
        cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

    out = src_path.with_name(src_path.stem + "_calibrated.png")
    cv2.imwrite(str(out), img)
    print(f"сохранено: {out}")
    return out


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    calibrate(Path(sys.argv[1]).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
