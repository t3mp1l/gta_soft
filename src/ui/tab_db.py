from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedLayout,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..config.constants import MSG_DB_EMPTY_HINT
from ..core.db import DbItem, ItemDatabase
from ..core.ocr import format_price


class DbRowWidget(QWidget):
    edit_requested = pyqtSignal(str, int)
    delete_requested = pyqtSignal(str)

    def __init__(self, item: DbItem) -> None:
        super().__init__()
        self._item = item

        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)

        self._stack.addWidget(self._build_view_mode())
        self._stack.addWidget(self._build_edit_mode())

    def _build_view_mode(self) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 2, 4, 2)

        self._title_label = QLabel(self._item.title)
        self._price_label = QLabel(format_price(self._item.limit_price))

        edit_btn = QPushButton("✎")
        edit_btn.setFixedWidth(22)
        edit_btn.clicked.connect(self._enter_edit_mode)

        del_btn = QPushButton("🗑")
        del_btn.setFixedWidth(22)
        del_btn.clicked.connect(self._confirm_delete)

        h.addWidget(self._title_label, 1)
        h.addWidget(self._price_label)
        h.addWidget(edit_btn)
        h.addWidget(del_btn)
        return w

    def _build_edit_mode(self) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 2, 4, 2)

        label = QLabel(self._item.title)
        self._price_edit = QLineEdit(str(self._item.limit_price))
        self._price_edit.setFixedWidth(70)

        ok_btn = QPushButton("✓")
        ok_btn.setFixedWidth(22)
        ok_btn.clicked.connect(self._submit_edit)

        cancel_btn = QPushButton("✕")
        cancel_btn.setFixedWidth(22)
        cancel_btn.clicked.connect(self._cancel_edit)

        h.addWidget(label, 1)
        h.addWidget(self._price_edit)
        h.addWidget(ok_btn)
        h.addWidget(cancel_btn)
        return w

    def _enter_edit_mode(self) -> None:
        self._price_edit.setText(str(self._item.limit_price))
        self._stack.setCurrentIndex(1)
        self._price_edit.setFocus()
        self._price_edit.selectAll()

    def _cancel_edit(self) -> None:
        self._stack.setCurrentIndex(0)

    def _submit_edit(self) -> None:
        try:
            new_price = int(self._price_edit.text().replace(" ", ""))
            if new_price < 0:
                raise ValueError
        except ValueError:
            return
        self._stack.setCurrentIndex(0)
        self._price_label.setText(format_price(new_price))
        self.edit_requested.emit(self._item.id, new_price)

    def _confirm_delete(self) -> None:
        reply = QMessageBox.question(
            self,
            "Удалить?",
            f"Удалить «{self._item.title}» из базы?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.delete_requested.emit(self._item.id)


class DbTab(QWidget):
    db_changed = pyqtSignal()

    def __init__(self, db: ItemDatabase) -> None:
        super().__init__()
        self._db = db

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Поиск по названию")
        self._search.textChanged.connect(self._refresh)
        layout.addWidget(self._search)

        self._list = QListWidget()
        self._list.setObjectName("DbList")

        self._empty_hint = QLabel(MSG_DB_EMPTY_HINT)
        self._empty_hint.setObjectName("DbEmptyHint")
        self._empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_hint.setWordWrap(True)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._list)
        self._stack.addWidget(self._empty_hint)
        layout.addWidget(self._stack, 1)

        self._refresh()

    def refresh(self) -> None:
        self._refresh()

    def _refresh(self) -> None:
        self._list.clear()
        # переключаем по count(), а не по длине отфильтрованного списка —
        # иначе подсказка будет всплывать при пустом результате поиска,
        # когда в базе на самом деле есть товары
        self._stack.setCurrentIndex(1 if self._db.count() == 0 else 0)
        needle = self._search.text().strip().lower()
        for item in self._db.all():
            if needle and needle not in item.title.lower():
                continue
            row = DbRowWidget(item)
            row.edit_requested.connect(self._on_edit)
            row.delete_requested.connect(self._on_delete)
            qitem = QListWidgetItem()
            qitem.setSizeHint(row.sizeHint())
            self._list.addItem(qitem)
            self._list.setItemWidget(qitem, row)

    def _on_edit(self, item_id: str, new_price: int) -> None:
        self._db.update_price(item_id, new_price)
        self.db_changed.emit()

    def _on_delete(self, item_id: str) -> None:
        self._db.remove(item_id)
        self._refresh()
        self.db_changed.emit()
