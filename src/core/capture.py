from __future__ import annotations

import threading
from typing import Optional

import numpy as np

try:
    import mss
except ImportError:
    mss = None  # type: ignore[assignment]


class ScreenCapture:
    # mss.mss() нельзя шарить между потоками, поэтому инстанс в threading.local
    def __init__(self) -> None:
        if mss is None:
            raise RuntimeError("mss is not installed")
        self._local = threading.local()

    def _sct(self):
        inst = getattr(self._local, "sct", None)
        if inst is None:
            inst = mss.mss()
            self._local.sct = inst
        return inst

    def grab(self, region: tuple[int, int, int, int]) -> np.ndarray:
        x, y, w, h = region
        monitor = {"left": x, "top": y, "width": w, "height": h}
        raw = self._sct().grab(monitor)
        img = np.asarray(raw, dtype=np.uint8)
        # BGRA -> BGR
        return img[:, :, :3]


_default: Optional[ScreenCapture] = None
_default_lock = threading.Lock()


def get_capture() -> ScreenCapture:
    global _default
    if _default is None:
        with _default_lock:
            if _default is None:
                _default = ScreenCapture()
    return _default
