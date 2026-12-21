# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for compiling EVO-RP into a standalone Windows bundle (--onedir).

Build with:
    python build.py
or directly:
    pyinstaller --clean --noconfirm EVO-RP.spec
"""

import os
from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(SPECPATH)

datas = [
    (os.path.join(ROOT, "ui.html"), "."),
    (os.path.join(ROOT, "styles.css"), "."),
    (os.path.join(ROOT, "i18n.js"), "."),
    (os.path.join(ROOT, "app.js"), "."),
    (os.path.join(ROOT, "evo_rp.ico"), "."),
    (os.path.join(ROOT, "eifel_locations.json"), "."),
    (os.path.join(ROOT, "eifel_road_graph.json"), "."),
    (os.path.join(ROOT, "eifel_speed_limits.json"), "."),
    (os.path.join(ROOT, "eifel_car_variants.json"), "."),
    (os.path.join(ROOT, "eifel_rp_data.json"), "."),
    (os.path.join(ROOT, "balance.json"), "."),
    (os.path.join(ROOT, "launch_with_game.vbs"), "."),
    (os.path.join(ROOT, "fonts"), "fonts"),
]
for _opt_f in ("evo-rp icon.png", "eifel_cars_override.json", "eifel_sponsors.json", "eifel_progression.json"):
    if os.path.exists(os.path.join(ROOT, _opt_f)):
        datas.append((os.path.join(ROOT, _opt_f), "."))
binaries = []
hiddenimports = [
    "webview",
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "pythonnet",
    "clr_loader",
    "clr",
    "bottle",
    "proxy_tools",
    "cffi",
]

for pkg in ("webview", "pythonnet", "clr_loader"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

icon_file = os.path.join(ROOT, "evo_rp.ico")

a = Analysis(
    [os.path.join(ROOT, "eifel_career_overlay.pyw")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "scipy", "pandas", "PIL", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EVO-RP",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # Avoid UPX to prevent Windows Defender false positives
    console=False,
    disable_windowed_traceback=False,
    icon=icon_file if os.path.exists(icon_file) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="EVO-RP",
)
