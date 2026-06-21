from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class AutoTab(QWidget):
    toggle_auto = pyqtSignal(bool)
    test_clicked = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        row = QHBoxLayout()
        self._toggle = QCheckBox("Svito+ (автоскупка)")
        self._toggle.setObjectName("SvitoToggle")
        self._toggle.toggled.connect(self.toggle_auto.emit)
        row.addWidget(self._toggle)
        row.addStretch(1)
        layout.addLayout(row)

        self._state = QLabel("Выключен")
        self._state.setObjectName("StateIndicator")
        self._state.setProperty("state", "stopped")
        layout.addWidget(self._state)

        hint = QLabel(
            "Горячие клавиши:\n"
            "• Alt (зажать) — временно отпустить курсор\n"
            "• Ctrl+Shift+Q — полностью выключить Svito+"
        )
        hint.setObjectName("HotkeyHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addStretch(1)

        test_btn = QPushButton("Тест (один цикл без покупки)")
        test_btn.clicked.connect(self.test_clicked.emit)
        layout.addWidget(test_btn)

    def set_checked(self, checked: bool) -> None:
        self._toggle.blockSignals(True)
        self._toggle.setChecked(checked)
        self._toggle.blockSignals(False)

    def set_state(self, state: str, message: str = "") -> None:
        # state: 'stopped' | 'running' | 'error'
        if state == "error":
            text = f"Ошибка: {message}" if message else "Ошибка"
        else:
            text = {"stopped": "Выключен", "running": "Работает"}.get(state, state)
        self._state.setText(text)
        self._state.setProperty("state", state)
        self._state.style().unpolish(self._state)
        self._state.style().polish(self._state)
