from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QGridLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..core.settings import SettingsStore


_SLIDERS = [
    ("svito_plus_1_ms", "Svito+ 1 (задержка перед «Поиском»)", 0, 2000),
    ("svito_plus_2_ms", "Svito+ 2 (задержка после «Поиска»)", 0, 500),
    ("svito_plus_3_ms", "Svito+ 3 (задержка перед «Купить»)", 0, 500),
    ("svito_plus_4_ms", "Svito+ 4 (пауза между циклами)", 0, 5000),
    ("svito_plus_5_ms", "Svito+ 5 (задержка на открытие страницы товара)", 0, 2000),
]

_SAVE_DEBOUNCE_MS = 200


class SettingsTab(QWidget):
    def __init__(self, settings: SettingsStore) -> None:
        super().__init__()
        self._settings = settings

        # дебаунс записи: valueChanged летит десятками раз в секунду,
        # каждый write в settings.json делать не хочется
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(_SAVE_DEBOUNCE_MS)
        self._save_timer.timeout.connect(self._settings.save)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        grid = QGridLayout()
        outer.addLayout(grid)
        outer.addStretch(1)

        self._sliders: dict[str, QSlider] = {}
        self._value_labels: dict[str, QLabel] = {}

        for row, (key, title, lo, hi) in enumerate(_SLIDERS):
            grid.addWidget(QLabel(title), row, 0)

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(lo, hi)
            slider.setValue(int(self._settings.get(key, 0)))
            slider.valueChanged.connect(lambda v, k=key: self._on_changed(k, v))
            grid.addWidget(slider, row, 1)

            value_label = QLabel(f"{slider.value()} мс")
            value_label.setMinimumWidth(60)
            grid.addWidget(value_label, row, 2)

            self._sliders[key] = slider
            self._value_labels[key] = value_label

    def _on_changed(self, key: str, value: int) -> None:
        self._settings.set(key, int(value))
        self._value_labels[key].setText(f"{value} мс")
        self._save_timer.start()
