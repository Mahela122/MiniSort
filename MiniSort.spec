# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build specification for MiniSort — Smart Spreadsheet Organizer."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files

project_root = Path(SPECPATH).resolve()

ctk_datas = collect_data_files("customtkinter")
dnd_datas, dnd_binaries, dnd_hidden = collect_all("tkinterdnd2")

asset_datas = [
    (str(project_root / "assets" / "theme_bw.json"), "assets"),
    (str(project_root / "assets" / "icons"), "assets/icons"),
    (str(project_root / "assets" / "images"), "assets/images"),
]

all_datas = ctk_datas + dnd_datas + asset_datas
all_binaries = list(dnd_binaries)
all_hidden = list(
    set(
        dnd_hidden
        + [
            "customtkinter",
            "darkdetect",
            "openpyxl",
            "xlrd",
            "PIL._tkinter_finder",
            "pandas._libs.tslibs.base",
        ]
    )
)

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=all_binaries,
    datas=all_datas,
    hiddenimports=all_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "scipy", "pytest", "IPython", "notebook", "jupyter"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MiniSort",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / "assets" / "images" / "minisort.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MiniSort",
)
