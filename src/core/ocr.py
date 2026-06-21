from __future__ import annotations

import re
import threading
from typing import Optional

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore[assignment]

try:
    import easyocr
except ImportError:
    easyocr = None  # type: ignore[assignment]

_reader: Optional["easyocr.Reader"] = None
_init_lock = threading.Lock()


def _get_reader() -> "easyocr.Reader":
    global _reader
    if easyocr is None:
        raise RuntimeError("easyocr is not installed")
    if _reader is not None:
        return _reader
    with _init_lock:
        if _reader is None:
            _reader = easyocr.Reader(["ru", "en"], gpu=False, verbose=False)
    return _reader


def _to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 3 and img.shape[2] >= 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def _maybe_invert(gray: np.ndarray) -> np.ndarray:
    # маркетплейс рисует текст и светлый-на-тёмном, и тёмный-на-светлом в зависимости
    # от секции. EasyOCR лучше работает по тёмному тексту на светлом фоне —
    # если средняя яркость < 128, переворачиваем.
    if float(gray.mean()) < 128.0:
        return cv2.bitwise_not(gray)
    return gray


def _preprocess_text(img: np.ndarray) -> np.ndarray:
    # для названий: 3× resize + CLAHE (выравнивает локальный контраст —
    # важно на цветных заголовках карточек) + мягкая бинаризация.
    if cv2 is None:
        return img
    up = cv2.resize(img, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
    gray = _to_gray(up)
    gray = _maybe_invert(gray)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def _preprocess_digits(img: np.ndarray) -> np.ndarray:
    # для цен: 4× resize + unsharp mask (усиливает границы «2 5 8» которые
    # EasyOCR путает) + адаптивная бинаризация (работает лучше глобальной
    # на градиентном фоне карточек с товаром).
    if cv2 is None:
        return img
    up = cv2.resize(img, None, fx=4.0, fy=4.0, interpolation=cv2.INTER_CUBIC)
    gray = _to_gray(up)
    gray = _maybe_invert(gray)
    blurred = cv2.GaussianBlur(gray, (0, 0), sigmaX=1.5)
    sharpened = cv2.addWeighted(gray, 1.7, blurred, -0.7, 0)
    binary = cv2.adaptiveThreshold(
        sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )
    return binary


_DIGITS_ALLOWLIST = "0123456789 $.,"


def read_text(img: np.ndarray, mode: str = "text") -> str:
    # mode: "text" — русский + английский, параграфный режим (названия),
    # "digits" — только цифры и $, без параграфов (цены).
    reader = _get_reader()
    if mode == "digits":
        prepared = _preprocess_digits(img)
        results = reader.readtext(
            prepared,
            detail=0,
            paragraph=False,
            allowlist=_DIGITS_ALLOWLIST,
            contrast_ths=0.05,
            adjust_contrast=0.7,
        )
    else:
        prepared = _preprocess_text(img)
        results = reader.readtext(
            prepared,
            detail=0,
            paragraph=True,
            contrast_ths=0.05,
            adjust_contrast=0.7,
        )
    return " ".join(str(r).strip() for r in results).strip()


_PRICE_BEFORE_DOLLAR_RE = re.compile(r"(\d[\d\s]*?)\s*\$")
_PRICE_FALLBACK_RE = re.compile(r"\d[\d\s]*")

# EasyOCR регулярно путает `0` с `O/o/О/о/D`, `1` с `I/l/|/i`, `5` с `S/s`.
# Без этой замены "150 000$" читается как "150 O00$", regex перед $ ломается,
# fallback захватывает только "150" — цена в логах в 1000 раз меньше реальной.
_DIGIT_LOOKALIKES = str.maketrans({
    "O": "0", "o": "0", "О": "0", "о": "0", "D": "0",
    "I": "1", "l": "1", "|": "1", "i": "1",
    "S": "5", "s": "5",
    "Z": "2", "z": "2", "З": "3", "з": "3",
    "B": "8",
    "Ч": "4", "ч": "4",
    "б": "6",
})


def _normalize_digits(text: str) -> str:
    text = text.replace("\xa0", " ")
    return text.translate(_DIGIT_LOOKALIKES)


def parse_price(text: str) -> Optional[int]:
    # в регион цены попадает и сама цена, и "дешевле на Х$", и хвост тайтла
    # аренды с числом часов — берём число непосредственно перед $, иначе
    # вытащит лишние цифры. Fallback — самая длинная группа цифр в тексте
    # (обычно это и есть цена; "дешевле на Х$" редко превышает её по длине).
    text = _normalize_digits(text)
    match = _PRICE_BEFORE_DOLLAR_RE.search(text)
    if match:
        digits = re.sub(r"\D", "", match.group(1))
        if digits:
            try:
                return int(digits)
            except ValueError:
                pass
    best = ""
    for c in _PRICE_FALLBACK_RE.findall(text):
        d = re.sub(r"\D", "", c)
        if len(d) > len(best):
            best = d
    if not best:
        return None
    try:
        return int(best)
    except ValueError:
        return None


def format_price(price: Optional[int]) -> str:
    # заказчик просил формат "500.000$" с точкой-разделителем тысяч —
    # привычнее для ру-игроков чем "500000$"
    if price is None:
        return "—"
    return f"{price:,}".replace(",", ".") + "$"


def warmup() -> None:
    _get_reader()
