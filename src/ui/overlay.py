from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QCloseEvent, QMouseEvent
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import coords
from ..config.constants import (
    APP_TITLE_PREFIX,
    LOG_ERROR,
    LOG_INFO,
    LOG_WARN,
    MSG_AUTO_ALREADY_ON,
    MSG_ITEM_ALREADY_IN_DB,
    MSG_TEMPLATE_MISSING,
    TAB_AUTO,
    TAB_DB,
    TAB_EXIT,
    TAB_HOME,
    TAB_SETTINGS,
    TAB_SVITO,
)
from ..core import matcher
from ..core.auto_buyer import AutoBuyer, Timings
from ..core.db import ItemDatabase
from ..core.hotkeys import HotkeyWatcher
from ..core.logger import FileLogger
from ..core.ocr import format_price
from ..core.settings import SettingsStore
from .styles import OVERLAY_QSS
from .tab_auto import AutoTab
from .tab_db import DbTab
from .tab_home import HomeTab
from .tab_settings import SettingsTab
from .tab_svito import SvitoTab


class OverlayWindow(QWidget):
    def __init__(
        self,
        db: ItemDatabase,
        settings: SettingsStore,
        logger: FileLogger,
    ) -> None:
        super().__init__()
        self._db = db
        self._settings = settings
        self._logger = logger
        self._drag_start: Optional[QPoint] = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        pos = settings.get("overlay_position", list(coords.OVERLAY_DEFAULT_POSITION))
        self.move(int(pos[0]), int(pos[1]))
        self.resize(*coords.OVERLAY_SIZE)

        self._build_ui()
        self._wire_auto_buyer()
        self._warn_missing_templates()
        self._wire_hotkeys()

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("OverlayRoot")
        root.setStyleSheet(OVERLAY_QSS)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)

        vbox = QVBoxLayout(root)
        vbox.setContentsMargins(6, 4, 6, 6)
        vbox.setSpacing(4)

        self._header = QLabel(self._header_text())
        self._header.setObjectName("HeaderLabel")
        vbox.addWidget(self._header)

        body = QHBoxLayout()
        vbox.addLayout(body, 1)

        self._tabs_list = QListWidget()
        self._tabs_list.setObjectName("TabsList")
        self._tabs_list.setFixedWidth(80)
        for title in (TAB_HOME, TAB_SVITO, TAB_DB, TAB_AUTO, TAB_SETTINGS, TAB_EXIT):
            self._tabs_list.addItem(QListWidgetItem(title))
        self._tabs_list.currentRowChanged.connect(self._on_tab_changed)
        body.addWidget(self._tabs_list)

        self._stack = QStackedWidget()
        body.addWidget(self._stack, 1)

        self._home_tab = HomeTab()
        self._svito_tab = SvitoTab(self._db)
        self._db_tab = DbTab(self._db)
        self._auto_tab = AutoTab()
        self._settings_tab = SettingsTab(self._settings)
        self._exit_tab = self._build_exit_tab()

        for w in (
            self._home_tab,
            self._svito_tab,
            self._db_tab,
            self._auto_tab,
            self._settings_tab,
            self._exit_tab,
        ):
            self._stack.addWidget(w)

        self._tabs_list.setCurrentRow(0)

        self._svito_tab.db_changed.connect(self._on_db_changed)
        self._svito_tab.already_in_db.connect(self._on_already_in_db)
        self._svito_tab.scan_failed.connect(
            lambda err: self._on_log(f"Скан не выполнен: {err}", LOG_ERROR)
        )
        self._db_tab.db_changed.connect(self._on_db_changed)
        self._svito_tab.toggle_auto.connect(self._on_toggle_auto)
        self._auto_tab.toggle_auto.connect(self._on_toggle_auto)
        self._auto_tab.test_clicked.connect(self._on_test_clicked)

    def _build_exit_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        btn = QPushButton("Закрыть приложение")
        btn.clicked.connect(self._confirm_close)
        lay.addStretch(1)
        lay.addWidget(btn)
        lay.addStretch(1)
        return w

    def _header_text(self) -> str:
        return f"{APP_TITLE_PREFIX}   Кол-во товаров в базе: {self._db.count()} шт."

    def _refresh_header(self) -> None:
        self._header.setText(self._header_text())

    def _wire_auto_buyer(self) -> None:
        self._auto_buyer = AutoBuyer(self._db, self._build_timings)
        self._auto_buyer.log_message.connect(self._on_log)
        self._auto_buyer.state_changed.connect(self._on_state_changed)
        self._auto_buyer.test_result.connect(self._on_test_result)
        self._auto_buyer.test_failed.connect(
            lambda err: self._on_log(f"Тест не выполнен: {err}", LOG_ERROR)
        )

    def _wire_hotkeys(self) -> None:
        self._hotkeys = HotkeyWatcher()
        self._hotkeys.stop_requested.connect(self._on_hotkey_stop)
        self._hotkeys.start()

    def _on_hotkey_stop(self) -> None:
        if self._auto_buyer.is_enabled:
            self._on_toggle_auto(False)
            self._on_log("Svito+ остановлен хоткеем Ctrl+Shift+Q", LOG_INFO)

    def _build_timings(self) -> Timings:
        return Timings.from_settings(self._settings.all())

    def _warn_missing_templates(self) -> None:
        # без части шаблонов отключаются проверки — сразу пишем в лог,
        # чтобы пользователь видел, а не гадал почему покупки не идут
        required = [
            "logo_marketplace.png",
            "btn_search.png",
            "btn_buy_card.png",
            "confirm_buy.png",
            "error_no_money.png",
            "error_item_gone.png",
            "success_marker.png",
            "page_loaded_marker.png",
        ]
        for name in required:
            if not matcher.has_template(name):
                self._on_log(MSG_TEMPLATE_MISSING.format(name=name), LOG_WARN)

    def _on_tab_changed(self, row: int) -> None:
        self._stack.setCurrentIndex(row)
        # Svito не обновляем на каждой смене — OCR тяжёлый, только по кнопке
        if self._stack.currentWidget() is self._db_tab:
            self._db_tab.refresh()

    def _on_db_changed(self) -> None:
        self._refresh_header()
        self._db_tab.refresh()

    def _on_already_in_db(self, _title: str) -> None:
        self._on_log(MSG_ITEM_ALREADY_IN_DB, LOG_WARN)

    def _on_toggle_auto(self, checked: bool) -> None:
        if checked:
            started = self._auto_buyer.start()
            if not started:
                self._on_log(MSG_AUTO_ALREADY_ON, LOG_WARN)
        else:
            self._auto_buyer.stop()
        self._svito_tab.set_auto_checked(checked)
        self._auto_tab.set_checked(checked)

    def _on_test_clicked(self) -> None:
        self._on_log("[тест] запуск…", LOG_INFO)
        self._auto_buyer.request_test_cycle()

    def _on_test_result(self, items: list) -> None:
        self._svito_tab.populate(items)
        for it in items:
            if it.is_valid:
                self._on_log(f"[тест] {it.title}, {format_price(it.price)}", LOG_INFO)
            else:
                self._on_log("[тест] (карточка не распознана)", LOG_WARN)

    def _on_log(self, message: str, level: str = LOG_INFO) -> None:
        self._home_tab.append(message)
        if level == "BUY":
            self._logger.buy(message)
        elif level == LOG_WARN:
            self._logger.warn(message)
        elif level == LOG_ERROR:
            self._logger.error(message)
        else:
            self._logger.info(message)

    def _on_state_changed(self, state: str) -> None:
        self._auto_tab.set_state(state)
        if state in ("stopped", "error"):
            self._svito_tab.set_auto_checked(False)
            self._auto_tab.set_checked(False)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_start = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            e.accept()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._drag_start is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            self.move(e.globalPosition().toPoint() - self._drag_start)
            e.accept()

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        self._drag_start = None

    def _confirm_close(self) -> None:
        reply = QMessageBox.question(
            self,
            "Выход",
            "Закрыть приложение?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.close()

    def closeEvent(self, e: QCloseEvent) -> None:  # noqa: N802
        # синхронный teardown: QueuedConnection тут уже не отработает — event
        # loop в процессе остановки, иначе получим "QThread: Destroyed while
        # thread is still running"
        try:
            self._auto_buyer.shutdown(timeout_ms=3000)
        except Exception:
            pass
        try:
            self._hotkeys.shutdown(timeout_ms=1000)
        except Exception:
            pass
        self._settings.set("overlay_position", [self.x(), self.y()])
        try:
            self._settings.save()
        except Exception:
            pass
        super().closeEvent(e)
