from __future__ import annotations

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal

from . import parser
from .parser import ParsedItem


class ScanSignals(QObject):
    finished = pyqtSignal(list)
    failed = pyqtSignal(str)


class _ScanRunnable(QRunnable):
    def __init__(self, signals: ScanSignals) -> None:
        super().__init__()
        self._signals = signals
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            items = parser.scan_marketplace()
            self._signals.finished.emit(items)
        except Exception as err:
            self._signals.failed.emit(str(err))


def start_scan(pool: QThreadPool | None = None) -> ScanSignals:
    # новый ScanSignals на каждый вызов, чтобы не склеивать подписчиков
    signals = ScanSignals()
    runnable = _ScanRunnable(signals)
    (pool or QThreadPool.globalInstance()).start(runnable)
    return signals
