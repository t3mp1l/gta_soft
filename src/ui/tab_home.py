from __future__ import annotations

from datetime import datetime

from PyQt6.QtWidgets import QTextEdit, QVBoxLayout, QWidget


class HomeTab(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self._log = QTextEdit()
        self._log.setObjectName("LogView")
        self._log.setReadOnly(True)
        layout.addWidget(self._log)

    def append(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self._log.append(f"{ts} {message}")
        sb = self._log.verticalScrollBar()
        sb.setValue(sb.maximum())
