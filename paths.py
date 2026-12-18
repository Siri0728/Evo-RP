"""Central path, version, and Windows Known-Folder resolver for EVO-RP.

Works identically when:
  - Running from source (`pythonw eifel_career_overlay.pyw`)
  - Running as a PyInstaller compiled bundle (`EVO-RP.exe`, `--onedir` or `--onefile`)
  - Running in Portable Mode (drop an empty `portable.flag` file next to `EVO-RP.exe`)

User saves & settings (`career_save.json`, `config.json`, `acevo_races_cache.json`)
are stored in `%LOCALAPPDATA%\\EVO-RP` by default so updating or reinstalling
the app NEVER overwrites or wipes your career progress.
"""

import ctypes
import os
import shutil
import sys
import uuid

APP_NAME = "EVO-RP"
APP_VERSION = "0.4.0"
GITHUB_REPO = "Siri0728/EVO-RP"

IS_FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = os.path.dirname(os.path.abspath(sys.executable if IS_FROZEN else __file__))
BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR) if IS_FROZEN else APP_DIR

PORTABLE_MODE = os.path.exists(os.path.join(APP_DIR, "portable.flag"))


def _resolve_data_dir() -> str:
    if PORTABLE_MODE:
        return APP_DIR
    local_app = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    d = os.path.join(local_app, APP_NAME)
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return APP_DIR
    # One-time non-destructive migration of existing save/config from APP_DIR -> %LOCALAPPDATA%\EVO-RP
    for fname in ("career_save.json", "config.json", "acevo_races_cache.json"):
        src = os.path.join(APP_DIR, fname)
        dst = os.path.join(d, fname)
        if os.path.exists(src) and not os.path.exists(dst):
            try:
                shutil.copy2(src, dst)
            except Exception:
                pass
    return d


DATA_DIR = _resolve_data_dir()


def bundle_path(filename: str) -> str:
    """Resolves a read-only bundled asset (UI, speed limits, road graph, car variants).

    Checks APP_DIR first so modders/power-users can drop overrides next to EVO-RP.exe,
    then falls back to the PyInstaller bundle directory (`_internal` / `_MEIPASS`).
    """
    p_app = os.path.join(APP_DIR, filename)
    if os.path.exists(p_app):
        return p_app
    p_bun = os.path.join(BUNDLE_DIR, filename)
    if os.path.exists(p_bun):
        return p_bun
    return p_app


def data_path(filename: str) -> str:
    """Resolves a writable user data file inside DATA_DIR (`%LOCALAPPDATA%\\EVO-RP` or portable APP_DIR)."""
    return os.path.join(DATA_DIR, filename)


def get_saved_games_dir() -> str:
    """Returns the user's real Windows 'Saved Games' Known Folder (even if relocated to another drive)."""
    fallback = os.path.join(os.path.expanduser("~"), "Saved Games")
    if os.name != "nt":
        return fallback
    try:
        # FOLDERID_SavedGames = {4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4}
        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", ctypes.c_ulong),
                ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        u = uuid.UUID("{4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4}")
        guid = GUID(
            u.time_low, u.time_mid, u.time_hi_version,
            (ctypes.c_ubyte * 8)(*u.bytes[8:])
        )
        p_path = ctypes.c_wchar_p()
        hr = ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(p_path))
        if hr == 0 and p_path.value:
            val = str(p_path.value)
            ctypes.windll.ole32.CoTaskMemFree(p_path)
            if os.path.isdir(val):
                return val
    except Exception:
        pass
    return fallback
