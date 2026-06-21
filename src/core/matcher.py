from __future__ import annotations

import threading
from pathlib import Path
from typing import Optional

import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore[assignment]

from ..config.constants import ASSETS_DIR

_template_cache: dict[str, np.ndarray] = {}
_cache_lock = threading.Lock()


def _load_template(name: str) -> Optional[np.ndarray]:
    with _cache_lock:
        if name in _template_cache:
            return _template_cache[name]
    path = ASSETS_DIR / name
    if not path.exists():
        return None
    if cv2 is None:
        raise RuntimeError("opencv-python is not installed")
    # cv2.imread падает на кириллических путях, читаем через fromfile+imdecode
    try:
        raw = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if raw.size == 0:
        return None
    img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    if img is None:
        return None
    with _cache_lock:
        _template_cache[name] = img
    return img


def find(
    haystack: np.ndarray,
    template_name: str,
    threshold: float = 0.85,
) -> Optional[tuple[int, int, int, int]]:
    if cv2 is None:
        raise RuntimeError("opencv-python is not installed")
    template = _load_template(template_name)
    if template is None:
        return None
    result = cv2.matchTemplate(haystack, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    if max_val < threshold:
        return None
    h, w = template.shape[:2]
    return int(max_loc[0]), int(max_loc[1]), int(w), int(h)


def exists(haystack: np.ndarray, template_name: str, threshold: float = 0.85) -> bool:
    return find(haystack, template_name, threshold) is not None


def has_template(template_name: str) -> bool:
    return _load_template(template_name) is not None


def clear_cache() -> None:
    with _cache_lock:
        _template_cache.clear()
