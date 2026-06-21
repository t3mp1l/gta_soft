from __future__ import annotations

import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..config.constants import LOG_BACKUP_FILE, LOG_FILE, LOG_MAX_BYTES


_INSTANCE: Optional["FileLogger"] = None
_INSTANCE_LOCK = threading.Lock()


def get_logger() -> "FileLogger":
    # парсеру/воркеру нужен FileLogger, но тянуть его через конструкторы
    # всех слоёв — лишний шум. Singleton строится по первому обращению.
    global _INSTANCE
    if _INSTANCE is None:
        with _INSTANCE_LOCK:
            if _INSTANCE is None:
                _INSTANCE = FileLogger()
    return _INSTANCE


class FileLogger:
    def __init__(self, path: Path = LOG_FILE, max_bytes: int = LOG_MAX_BYTES) -> None:
        self._path = path
        self._max_bytes = max_bytes
        self._lock = threading.Lock()
        # регистрируем первый созданный экземпляр как singleton, чтобы
        # get_logger() из parser/worker попал в тот же файл без двойной блокировки
        global _INSTANCE
        if _INSTANCE is None:
            _INSTANCE = self

    def write(self, level: str, message: str) -> None:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"{ts} | {level:<5} | {message}\n"
        with self._lock:
            self._rotate_if_needed()
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with self._path.open("a", encoding="utf-8") as f:
                    f.write(line)
            except OSError:
                pass

    def info(self, message: str) -> None:
        self.write("INFO", message)

    def warn(self, message: str) -> None:
        self.write("WARN", message)

    def error(self, message: str) -> None:
        self.write("ERROR", message)

    def buy(self, message: str) -> None:
        self.write("BUY", message)

    def debug(self, message: str) -> None:
        self.write("DEBUG", message)

    def _rotate_if_needed(self) -> None:
        try:
            if self._path.exists() and self._path.stat().st_size > self._max_bytes:
                if LOG_BACKUP_FILE.exists():
                    os.unlink(LOG_BACKUP_FILE)
                os.replace(self._path, LOG_BACKUP_FILE)
        except OSError:
            pass
