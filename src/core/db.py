from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from ..config.constants import DB_BACKUP_FILE, DB_FILE


@dataclass
class DbItem:
    id: str
    title: str
    limit_price: int
    added_at: str

    @classmethod
    def new(cls, title: str, limit_price: int) -> "DbItem":
        return cls(
            id=str(uuid.uuid4()),
            title=title.strip(),
            limit_price=int(limit_price),
            added_at=datetime.now().isoformat(timespec="seconds"),
        )


class ItemDatabase:
    def __init__(self, path: Path = DB_FILE) -> None:
        self._path = path
        self._lock = threading.RLock()
        self._items: list[DbItem] = []
        self._load()

    def all(self) -> list[DbItem]:
        with self._lock:
            return list(self._items)

    def count(self) -> int:
        with self._lock:
            return len(self._items)

    def has_title(self, title: str) -> bool:
        needle = title.strip().lower()
        with self._lock:
            return any(i.title.lower() == needle for i in self._items)

    def add(self, title: str, limit_price: int) -> DbItem | None:
        # возвращает None, если title уже есть
        needle = title.strip().lower()
        with self._lock:
            if any(i.title.lower() == needle for i in self._items):
                return None
            item = DbItem.new(title, limit_price)
            self._items.append(item)
            self._save()
        return item

    def update_price(self, item_id: str, limit_price: int) -> bool:
        with self._lock:
            for i in self._items:
                if i.id == item_id:
                    i.limit_price = int(limit_price)
                    self._save()
                    return True
        return False

    def remove(self, item_id: str) -> bool:
        with self._lock:
            before = len(self._items)
            self._items = [i for i in self._items if i.id != item_id]
            if len(self._items) != before:
                self._save()
                return True
        return False

    def find_by_title(self, title: str) -> DbItem | None:
        needle = title.strip().lower()
        with self._lock:
            for i in self._items:
                if i.title.lower() == needle:
                    return i
        return None

    def _load(self) -> None:
        if not self._path.exists():
            self._items = []
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            items = raw.get("items", [])
            self._items = [DbItem(**it) for it in items]
        except (OSError, ValueError, TypeError):
            # кладём битый файл в backup, стартуем с пустой базы
            try:
                shutil.copy2(self._path, DB_BACKUP_FILE)
            except OSError:
                pass
            self._items = []

    def _save(self) -> None:
        # атомарно: tmp-файл + rename
        payload = {"items": [asdict(i) for i in self._items]}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix="db_", suffix=".tmp", dir=str(self._path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
