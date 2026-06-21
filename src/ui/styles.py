from __future__ import annotations

OVERLAY_QSS = """
QWidget#OverlayRoot {
    background-color: rgba(25, 25, 25, 235);
    border: 1px solid #444;
    border-radius: 6px;
}

QLabel#HeaderLabel {
    color: #e0e0e0;
    font-size: 10px;
    padding: 4px 8px;
    background-color: transparent;
}

QListWidget#TabsList {
    background-color: transparent;
    color: #bbb;
    border: none;
    font-size: 11px;
    outline: 0;
}
QListWidget#TabsList::item {
    padding: 6px 12px;
}
QListWidget#TabsList::item:selected {
    background-color: #2a2a2a;
    color: #fff;
    border-left: 2px solid #4aa3ff;
}
QListWidget#TabsList::item:hover {
    background-color: #1f1f1f;
}

QTextEdit#LogView {
    background-color: #151515;
    color: #c8c8c8;
    border: 1px solid #333;
    font-family: Consolas, "Courier New", monospace;
    font-size: 10px;
}

QLineEdit {
    background-color: #1e1e1e;
    color: #ddd;
    border: 1px solid #3a3a3a;
    padding: 2px 4px;
    font-size: 11px;
}

QPushButton {
    background-color: #2a2a2a;
    color: #ddd;
    border: 1px solid #3a3a3a;
    padding: 4px 10px;
    font-size: 11px;
}
QPushButton:hover { background-color: #333; }
QPushButton:pressed { background-color: #1a1a1a; }

QCheckBox#SvitoToggle {
    color: #ddd;
    spacing: 8px;
}
QCheckBox#SvitoToggle::indicator {
    width: 32px;
    height: 16px;
    border-radius: 8px;
    background: #555;
}
QCheckBox#SvitoToggle::indicator:checked {
    background: #3caf62;
}

QSlider::groove:horizontal {
    border: 1px solid #333;
    height: 4px;
    background: #222;
}
QSlider::handle:horizontal {
    background: #4aa3ff;
    border: none;
    width: 10px;
    margin: -4px 0;
    border-radius: 5px;
}

QListWidget#ItemsList, QListWidget#DbList {
    background-color: #151515;
    color: #c8c8c8;
    border: 1px solid #333;
    font-size: 10px;
}
QListWidget#ItemsList::item, QListWidget#DbList::item {
    border-bottom: 1px solid #222;
    padding: 2px 0;
}

QLabel#StateIndicator {
    color: #aaa;
    font-size: 11px;
}
QLabel#StateIndicator[state="running"] { color: #3caf62; }
QLabel#StateIndicator[state="error"]   { color: #d25050; }
"""
