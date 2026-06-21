from __future__ import annotations

import sys
import threading

from PyQt6.QtWidgets import QApplication

from .core import ocr
from .core.db import ItemDatabase
from .core.logger import FileLogger
from .core.settings import SettingsStore
from .ui.overlay import OverlayWindow


def _enable_dpi_awareness() -> None:
    # без этого на мониторах с масштабом 125/150% pydirectinput и mss работают
    # в физических координатах, а Qt в логических — клики уедут мимо кнопок.
    # ставим сразу V2 (DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4):
    # Qt6 по умолчанию пытается выставить именно этот контекст, и если мы
    # поставили V1 раньше — Qt получит Access Denied и выплюнет в консоль
    # "SetProcessDpiAwarenessContext() failed: Отказано в доступе".
    if sys.platform != "win32":
        return
    import ctypes
    try:
        fn = ctypes.windll.user32.SetProcessDpiAwarenessContext
        fn.argtypes = [ctypes.c_void_p]
        fn.restype = ctypes.c_bool
        if fn(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        pass


def main() -> int:
    _enable_dpi_awareness()

    app = QApplication(sys.argv)

    settings = SettingsStore()
    db = ItemDatabase()
    logger = FileLogger()

    threading.Thread(target=ocr.warmup, daemon=True).start()

    window = OverlayWindow(db=db, settings=settings, logger=logger)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
