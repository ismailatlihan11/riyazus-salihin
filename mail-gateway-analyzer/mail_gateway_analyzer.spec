# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for a windowed Windows build.

Run on Windows from this directory:
    pyinstaller mail_gateway_analyzer.spec
"""

from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules("matplotlib") + [
    "openpyxl",
    "reportlab",
    "pandas",
    "matplotlib.backends.backend_qtagg",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6.QtWebEngine", "PySide6.QtWebEngineCore", "PySide6.Qt3D"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MailGatewayAnalyzer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MailGatewayAnalyzer",
)
