# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec для сборки helper.exe."""
from pathlib import Path

block_cipher = None

SRC = Path(SPECPATH) / "src"  # type: ignore[name-defined]
ASSETS = SRC / "assets"

# Копируем только рантайм-шаблоны. ref_marketplace_full.png (~1.6 МБ) — это
# эталон для калибровки, в рантайме не нужен; исключаем из бандла.
_RUNTIME_ASSETS = [
    "logo_5vito.png",
    "btn_search.png",
    "btn_buy_card.png",
    "confirm_buy.png",
    "error_no_money.png",
    "error_item_gone.png",
    "success_marker.png",
    "page_loaded_marker.png",
]
asset_datas = [
    (str(ASSETS / name), "assets")
    for name in _RUNTIME_ASSETS
    if (ASSETS / name).exists()
]

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(Path(SPECPATH))],  # type: ignore[name-defined]
    binaries=[],
    datas=asset_datas,
    hiddenimports=[
        "PyQt6.sip",
        "easyocr",
        # easyocr тянет torch/torchvision, PyInstaller не всегда цепляет их
        # автодетектом (особенно lazy-imports внутри torch._C). Прибиваем явно.
        "torch",
        "torchvision",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="helper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
