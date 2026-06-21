from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from ..config.constants import MSG_ITEM_ALREADY_IN_DB
from ..core.db import ItemDatabase
from ..core.ocr import format_price
from ..core.parser import ParsedItem
from ..core import scan_worker
from ..core.scan_worker import ScanSignals


class SvitoRowWidget(QWidget):
    added_to_db = pyqtSignal(str, int)
    edited = pyqtSignal(str, int)
    deleted = pyqtSignal(str)
    already_in_db = pyqtSignal(str)

    def __init__(self, parsed: ParsedItem, db: ItemDatabase) -> None:
        super().__init__()
        self._parsed = parsed
        self._db = db

        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._stack.addWidget(self._build_view())
        self._stack.addWidget(self._build_edit())

    def _build_view(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 2, 4, 2)
        v.setSpacing(1)

        title = self._parsed.title or "(не распознано)"
        self._label = QLabel(title)
        self._label.setTextFormat(Qt.TextFormat.PlainText)
        self._label.setWordWrap(True)
        # без Ignored горизонтальной политики QLabel удерживает минимальную ширину
        # по длине текста и выпихивает кнопки за viewport QListWidget
        self._label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        v.addWidget(self._label)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)

        price_label = QLabel(f"цена: {format_price(self._parsed.price)}")
        price_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(price_label, 1)

        db_item = self._db.find_by_title(self._parsed.title) if self._parsed.title else None
        if db_item is None:
            row.addWidget(QLabel("🔒"))
            add_btn = QPushButton("🛒")
            add_btn.setFixedWidth(22)
            add_btn.setToolTip("Добавить в базу")
            add_btn.clicked.connect(self._enter_edit_mode)
            row.addWidget(add_btn)
        else:
            row.addWidget(QLabel(f"🛒 {format_price(db_item.limit_price)}"))
            edit_btn = QPushButton("✎")
            edit_btn.setFixedWidth(22)
            edit_btn.clicked.connect(self._enter_edit_mode)
            row.addWidget(edit_btn)
            del_btn = QPushButton("🗑")
            del_btn.setFixedWidth(22)
            del_btn.clicked.connect(self._confirm_delete)
            row.addWidget(del_btn)
        v.addLayout(row)
        return w

    def _build_edit(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 2, 4, 2)
        v.setSpacing(1)

        title_label = QLabel(self._parsed.title or "")
        title_label.setWordWrap(True)
        title_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        v.addWidget(title_label)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self._price_input = QLineEdit()
        self._price_input.setPlaceholderText("лимит, $")
        row.addWidget(self._price_input, 1)
        ok = QPushButton("✓")
        ok.setFixedWidth(22)
        ok.clicked.connect(self._submit)
        cancel = QPushButton("✕")
        cancel.setFixedWidth(22)
        cancel.clicked.connect(lambda: self._stack.setCurrentIndex(0))
        row.addWidget(ok)
        row.addWidget(cancel)
        v.addLayout(row)
        return w

    def _enter_edit_mode(self) -> None:
        db_item = self._db.find_by_title(self._parsed.title) if self._parsed.title else None
        if db_item is not None:
            self._price_input.setText(str(db_item.limit_price))
        else:
            self._price_input.clear()
        self._stack.setCurrentIndex(1)
        self._price_input.setFocus()

    def _submit(self) -> None:
        try:
            limit = int(self._price_input.text().replace(" ", ""))
            if limit < 0:
                raise ValueError
        except ValueError:
            return
        title = self._parsed.title
        if not title:
            return
        db_item = self._db.find_by_title(title)
        if db_item is not None:
            self._db.update_price(db_item.id, limit)
            self.edited.emit(db_item.id, limit)
        else:
            new_item = self._db.add(title, limit)
            if new_item is None:
                self.already_in_db.emit(title)
            else:
                self.added_to_db.emit(title, limit)
        self._stack.setCurrentIndex(0)

    def _confirm_delete(self) -> None:
        db_item = self._db.find_by_title(self._parsed.title)
        if db_item is None:
            return
        reply = QMessageBox.question(
            self,
            "Удалить?",
            f"Удалить «{db_item.title}» из базы?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._db.remove(db_item.id)
            self.deleted.emit(db_item.id)


class SvitoTab(QWidget):
    db_changed = pyqtSignal()
    toggle_auto = pyqtSignal(bool)
    already_in_db = pyqtSignal(str)
    scan_failed = pyqtSignal(str)

    def __init__(self, db: ItemDatabase) -> None:
        super().__init__()
        self._db = db
        self._scan_signals: ScanSignals | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        top = QHBoxLayout()
        self._auto_checkbox = QCheckBox("Svito+")
        self._auto_checkbox.setObjectName("SvitoToggle")
        self._auto_checkbox.toggled.connect(self.toggle_auto.emit)

        self._refresh_btn = QPushButton("Обновить")
        self._refresh_btn.clicked.connect(self.refresh_listings)

        top.addWidget(self._auto_checkbox)
        top.addStretch(1)
        top.addWidget(self._refresh_btn)
        layout.addLayout(top)

        self._list = QListWidget()
        self._list.setObjectName("ItemsList")
        layout.addWidget(self._list, 1)

    def set_auto_checked(self, checked: bool) -> None:
        self._auto_checkbox.blockSignals(True)
        self._auto_checkbox.setChecked(checked)
        self._auto_checkbox.blockSignals(False)

    def refresh_listings(self) -> None:
        if self._scan_signals is not None:
            return
        self._refresh_btn.setEnabled(False)
        self._scan_signals = scan_worker.start_scan()
        self._scan_signals.finished.connect(self._on_scan_finished)
        self._scan_signals.failed.connect(self._on_scan_failed)

    def _on_scan_finished(self, items: list) -> None:
        self.populate(items)
        self._scan_signals = None
        self._refresh_btn.setEnabled(True)

    def _on_scan_failed(self, err: str) -> None:
        self._scan_signals = None
        self._refresh_btn.setEnabled(True)
        self.scan_failed.emit(err)

    def populate(self, items: list[ParsedItem]) -> None:
        self._list.clear()
        for it in items:
            row = SvitoRowWidget(it, self._db)
            row.added_to_db.connect(lambda *_: self._emit_changed())
            row.edited.connect(lambda *_: self._emit_changed())
            row.deleted.connect(lambda *_: self._emit_changed())
            row.already_in_db.connect(self.already_in_db.emit)
            qitem = QListWidgetItem()
            qitem.setSizeHint(row.sizeHint())
            self._list.addItem(qitem)
            self._list.setItemWidget(qitem, row)

    def _emit_changed(self) -> None:
        # не трогаем refresh_listings(), иначе OCR пойдёт на каждое изменение
        self.db_changed.emit()
