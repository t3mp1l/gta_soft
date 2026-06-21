from __future__ import annotations

import sys
import time
from typing import Optional

from PyQt6.QtCore import QObject, QThread, pyqtSignal


_VK_SHIFT = 0x10
_VK_CONTROL = 0x11
_VK_Q = 0x51


def _chord_pressed() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        return (
            bool(user32.GetAsyncKeyState(_VK_CONTROL) & 0x8000)
            and bool(user32.GetAsyncKeyState(_VK_SHIFT) & 0x8000)
            and bool(user32.GetAsyncKeyState(_VK_Q) & 0x8000)
        )
    except (AttributeError, OSError):
        return False


class _HotkeyWorker(QObject):
    stop_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.running = True

    def run(self) -> None:
        prev = False
        while self.running:
            cur = _chord_pressed()
            # edge-trigger: сигналим один раз на нажатие, а не 30 раз/сек
            # пока клавиши удерживаются
            if cur and not prev:
                self.stop_requested.emit()
            prev = cur
            time.sleep(0.03)


class HotkeyWatcher(QObject):
    stop_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._thread: Optional[QThread] = None
        self._worker: Optional[_HotkeyWorker] = None

    def start(self) -> None:
        if sys.platform != "win32" or self._thread is not None:
            return
        self._thread = QThread()
        self._worker = _HotkeyWorker()
        self._worker.moveToThread(self._thread)
        self._worker.stop_requested.connect(self.stop_requested.emit)
        self._thread.started.connect(self._worker.run)
        self._thread.start()

    def shutdown(self, timeout_ms: int = 1000) -> None:
        if self._worker is None or self._thread is None:
            return
        self._worker.running = False
        self._thread.quit()
        if not self._thread.wait(timeout_ms):
            self._thread.terminate()
            self._thread.wait(200)
        self._thread = None
        self._worker = None
