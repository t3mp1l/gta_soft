from __future__ import annotations

import sys
from pathlib import Path

APP_VERSION = "1.0.0"
APP_TITLE_PREFIX = f"Vision Overlay {APP_VERSION}"

REQUIRED_SCREEN_SIZE = (1920, 1080)


def _runtime_dir() -> Path:
    # db/settings/log лежат рядом с exe, а не во временном _MEIPASS
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent.parent


def _assets_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent / "assets"


RUNTIME_DIR = _runtime_dir()
ASSETS_DIR = _assets_dir()

DB_FILE = RUNTIME_DIR / "db.json"
DB_BACKUP_FILE = RUNTIME_DIR / "db.json.backup"
SETTINGS_FILE = RUNTIME_DIR / "settings.json"
LOG_FILE = RUNTIME_DIR / "log.txt"
LOG_BACKUP_FILE = RUNTIME_DIR / "log.txt.old"
LOG_MAX_BYTES = 5 * 1024 * 1024

FUZZY_MATCH_THRESHOLD = 85

DEFAULT_SETTINGS = {
    "svito_plus_1_ms": 0,
    "svito_plus_2_ms": 20,
    "svito_plus_3_ms": 0,
    "svito_plus_4_ms": 1200,
    "svito_plus_5_ms": 800,
    "overlay_position": [10, 110],
}

MSG_AUTO_ACTIVATED = "Svito+ активирован"
MSG_AUTO_ALREADY_ON = "Svito+ уже активирован"
MSG_AUTO_DEACTIVATED = "Svito+ выключен"
MSG_ITEM_ALREADY_IN_DB = "Этот предмет добавить нельзя!"
MSG_PURCHASE = "Покупка: {title}, {price}"
MSG_OCR_FAIL = "Ошибка OCR, страница не прочитана"
MSG_MARKETPLACE_NOT_OPEN = "Маркетплейс не открыт"
MSG_ERROR_NO_MONEY = "Отмена: недостаточно денег"
MSG_ERROR_ITEM_GONE = "Отмена: товар уже куплен"
MSG_CONFIRM_DIALOG_NOT_SHOWN = "Ошибка: модалка подтверждения не появилась"
MSG_UNEXPECTED_ERROR = "Непредвиденная ошибка: {err}"
MSG_UNKNOWN_RESULT = "Не удалось подтвердить результат покупки (ни success, ни error за 3с)"
MSG_TEMPLATE_MISSING = "Отсутствует эталон {name} — часть проверок отключена"
MSG_DB_EMPTY_HINT = (
    "База пустая.\n\n"
    "Чтобы добавить товар:\n"
    "1. Откройте вкладку «Svito»\n"
    "2. Нажмите «Обновить» — появится список товаров с витрины\n"
    "3. Жмите 🛒 рядом с нужным товаром и введите лимитную цену"
)

LOG_INFO = "INFO"
LOG_WARN = "WARN"
LOG_ERROR = "ERROR"
LOG_BUY = "BUY"

TAB_HOME = "Главная"
TAB_SVITO = "Svito"
TAB_DB = "База"
TAB_AUTO = "Svito+"
TAB_SETTINGS = "Настройки"
TAB_EXIT = "Выход"
