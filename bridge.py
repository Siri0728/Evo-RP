import ctypes
from ctypes import wintypes
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time

from catalog_data import (
    CAR_BY_ID, CAR_CATALOG, EIFEL_SPRINT_ROUTES, TIME_TRIAL_ROUTES
)
from dispatch import DispatchManager, STOP_HOLD_SECONDS, _hold_action_text
from economy import CONFIG_FILE, CareerEconomy, ROAD_ROUTER, compute_level_from_xp, compute_paintshop_diff_items, format_mmss, format_variant_trim, get_car_variants, match_catalog_car_from_shm, save_json
from gforce_hud import NativeGForceOverlay
from paths import APP_DIR, APP_VERSION, DATA_DIR, PORTABLE_MODE, bundle_path
from telemetry import ACEvoTelemetryReader
from updater import UpdateManager

APP_TITLE = "ASSETTO CORSA EVO 0.10 // EIFEL PHONE HUD"
PILLS_TITLE = "ASSETTO CORSA EVO 0.10 // EIFEL DRIVING PILLS"
POPUP_TITLE = "ASSETTO CORSA EVO 0.10 // EIFEL SERVICE POPUP"
SIGN_TITLE = "ASSETTO CORSA EVO 0.10 // EIFEL SPEED SIGN"
ALERT_TITLE = "ASSETTO CORSA EVO 0.10 // EIFEL FLASH ALERT"
CIRCLES_TITLE = "ASSETTO CORSA EVO 0.10 // EIFEL FEEDBACK CIRCLES"

# Use a private WinDLL instance for user32 so our explicit argtypes NEVER collide with
# pywebview's shared ctypes.windll.user32 (which passes None for cx/cy in BrowserForm.move)!
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32
winmm = ctypes.windll.winmm
dwmapi = ctypes.windll.dwmapi

HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_SHOWMINNOACTIVE = 7
SW_RESTORE = 9
WS_POPUP = 0x80000000
WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
LWA_COLORKEY = 0x00000001
LWA_ALPHA = 0x00000002
HUD_ALPHA = 196    # ~77% opacity — sleek semi-transparent acevo.gg HUD while keeping #010203 100% clear
POPUP_ALPHA = 214  # ~84% opacity — sleek semi-transparent clickable service popup
PHONE_ALPHA = 244  # ~96% opacity — subtle glass translucency on the smartphone shell
WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMWCP_DONOTROUND = 1
DWMWCP_ROUND = 2
DWMWA_COLOR_NONE = 0xFFFFFFFE
DWMSBT_NONE = 1
COMPACT_TOP_Y = 46

user32.ReleaseCapture.argtypes = []
user32.ReleaseCapture.restype = wintypes.BOOL
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = ctypes.c_ssize_t
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = wintypes.LONG
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
user32.SetWindowLongW.restype = wintypes.LONG
user32.GetLayeredWindowAttributes.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.COLORREF), ctypes.POINTER(wintypes.BYTE), ctypes.POINTER(wintypes.DWORD)]
user32.GetLayeredWindowAttributes.restype = wintypes.BOOL
user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.COLORREF, wintypes.BYTE, wintypes.DWORD]
user32.SetLayeredWindowAttributes.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int

_ACEVO_HWND_CACHE = {"hwnd": 0, "pid": 0, "ts": 0.0}
_OWN_PID = os.getpid()


def _find_acevo_window() -> tuple[int, int]:
    """Finds Assetto Corsa EVO's live top-level window (hwnd, pid), cached for 2.0s."""
    if os.name != "nt":
        return 0, 0
    now = time.time()
    c_h = _ACEVO_HWND_CACHE["hwnd"]
    if c_h and (now - _ACEVO_HWND_CACHE["ts"] < 2.0) and user32.IsWindow(c_h):
        return c_h, _ACEVO_HWND_CACHE["pid"]
    found = [0, 0]
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        ln = user32.GetWindowTextLengthW(hwnd)
        if ln <= 0 or ln > 120:
            return True
        buf = ctypes.create_unicode_buffer(ln + 1)
        user32.GetWindowTextW(hwnd, buf, ln + 1)
        t = buf.value.strip().lower()
        if t.startswith("assetto corsa evo") and "eifel" not in t and "hud" not in t and "overlay" not in t:
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value and pid.value != _OWN_PID:
                found[0] = int(hwnd)
                found[1] = int(pid.value)
                return False
        return True

    try:
        user32.EnumWindows(WNDENUMPROC(_cb), 0)
    except Exception:
        pass
    _ACEVO_HWND_CACHE["hwnd"] = found[0]
    _ACEVO_HWND_CACHE["pid"] = found[1]
    _ACEVO_HWND_CACHE["ts"] = now
    return found[0], found[1]


class JOYINFOEX(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("dwXpos", wintypes.DWORD),
        ("dwYpos", wintypes.DWORD),
        ("dwZpos", wintypes.DWORD),
        ("dwRpos", wintypes.DWORD),
        ("dwUpos", wintypes.DWORD),
        ("dwVpos", wintypes.DWORD),
        ("dwButtons", wintypes.DWORD),
        ("dwButtonNumber", wintypes.DWORD),
        ("dwPOV", wintypes.DWORD),
        ("dwReserved1", wintypes.DWORD),
        ("dwReserved2", wintypes.DWORD),
    ]


def get_wheel_button_mask() -> int:
    mask = 0
    info = JOYINFOEX()
    info.dwSize = ctypes.sizeof(JOYINFOEX)
    info.dwFlags = 0x00000080
    for jid in range(4):
        try:
            if winmm.joyGetPosEx(jid, ctypes.byref(info)) == 0:
                mask |= (int(info.dwButtons) << (jid * 32))
        except Exception:
            pass
    return mask


_VK_SPECIAL_NAMES = {
    0x08: "Backspace", 0x09: "TAB", 0x0D: "Enter", 0x13: "Pause", 0x14: "CapsLock",
    0x20: "Space", 0x21: "PgUp", 0x22: "PgDn", 0x23: "End", 0x24: "Home",
    0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down",
    0x2D: "Insert", 0x2E: "Delete",
    0x6A: "Num *", 0x6B: "Num +", 0x6D: "Num -", 0x6E: "Num .", 0x6F: "Num /",
    0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/", 0xC0: "`",
    0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'",
}


def vk_to_label(vk: int) -> str:
    if vk in _VK_SPECIAL_NAMES:
        return _VK_SPECIAL_NAMES[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x60 <= vk <= 0x69:
        return f"Num {vk - 0x60}"
    if 0x70 <= vk <= 0x7B:
        return f"F{vk - 0x6F}"
    return f"Key 0x{vk:02X}"


def is_binding_pressed(binding: dict | None, joy_mask: int) -> bool:
    if not isinstance(binding, dict):
        return False
    btype = binding.get("type")
    code = int(binding.get("code", -1))
    if btype == "key" and code > 0:
        return bool(user32.GetAsyncKeyState(code) & 0x8000)
    if btype == "joy" and code >= 0:
        return bool(joy_mask & (1 << code))
    return False


def scan_any_pressed_key() -> int:
    """Returns the first currently pressed non-modifier, non-mouse keyboard VK code (0 if none)."""
    skip = {0x10, 0x11, 0x12, 0x1B, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}
    for vk in range(0x08, 0xE0):
        if vk in skip:
            continue
        if user32.GetAsyncKeyState(vk) & 0x8000:
            return vk
    return 0


def get_logical_screen_size(hwnd: int) -> tuple[int, int]:
    sw_phys = user32.GetSystemMetrics(0)
    sh_phys = user32.GetSystemMetrics(1)
    scale = 1.0
    try:
        dpi = 0
        if hwnd and user32.IsWindow(hwnd):
            dpi = int(user32.GetDpiForWindow(hwnd) or 0)
        if dpi < 96:
            dpi = int(user32.GetDpiForSystem() or 96)
        if dpi >= 96:
            scale = dpi / 96.0
    except Exception:
        pass
    return max(640, int(round(sw_phys / scale))), max(480, int(round(sh_phys / scale)))


def get_logical_screen_width(hwnd: int) -> int:
    return get_logical_screen_size(hwnd)[0]


def _set_window_app_icon(hwnd: int, form=None):
    """Applies EVO-RP's evo_rp.ico to both the Win32 HWND (taskbar/Alt+Tab) and WinForms Form."""
    if os.name != "nt" or not hwnd:
        return
    ico_path = bundle_path("evo_rp.ico")
    if not os.path.exists(ico_path):
        return
    try:
        h_big = user32.LoadImageW(0, ico_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
        h_sml = user32.LoadImageW(0, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        if h_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
        if h_sml:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_sml)
    except Exception:
        pass
    if form is not None:
        try:
            from System.Drawing import Icon
            form.Icon = Icon(ico_path)
        except Exception:
            pass


def _copy_to_clipboard_win32(text: str) -> bool:
    """Copies Unicode text to the Windows clipboard via Win32 API (works cleanly in pythonw & frozen .exe)."""
    if os.name != "nt":
        return False
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    try:
        data = (text + "\0").encode("utf-16-le")
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h_mem:
            return False
        ptr = kernel32.GlobalLock(h_mem)
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(h_mem)
        if not user32.OpenClipboard(0):
            return False
        try:
            user32.EmptyClipboard()
            user32.SetClipboardData(CF_UNICODETEXT, h_mem)
        finally:
            user32.CloseClipboard()
        return True
    except Exception:
        return False


def apply_window_style(window, hwnd: int, compact: bool, interactive: bool = False, keep_hidden: bool = False, alpha: int = 255, show_in_taskbar: bool = False, rounded: bool = False, allow_taskbar_toggle: bool = False) -> int:
    """Applies Win32 topmost, chroma-key/alpha translucency, corner rounding, and taskbar/Alt+Tab visibility. Returns the live HWND."""
    result_hwnd = [int(hwnd or 0)]

    def _apply_win32(h: int):
        if not h:
            return
        result_hwnd[0] = h
        try:
            backdrop = ctypes.c_int(DWMSBT_NONE)
            dwmapi.DwmSetWindowAttribute(h, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
            pref = ctypes.c_int(DWMWCP_ROUND if rounded else DWMWCP_DONOTROUND)
            dwmapi.DwmSetWindowAttribute(h, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(pref), ctypes.sizeof(pref))
            if compact or alpha < 255 or rounded:
                no_border = ctypes.c_int(DWMWA_COLOR_NONE)
                dwmapi.DwmSetWindowAttribute(h, DWMWA_BORDER_COLOR, ctypes.byref(no_border), ctypes.sizeof(no_border))
        except Exception:
            pass
        try:
            # Windows Alt+Tab ONLY unregisters a window when WS_EX_TOOLWINDOW is applied while hidden!
            was_vis = bool(user32.IsWindowVisible(h))
            if was_vis:
                user32.ShowWindow(h, SW_HIDE)
            ex_style = user32.GetWindowLongW(h, GWL_EXSTYLE)
            if show_in_taskbar:
                ex_style = (ex_style | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
            else:
                ex_style = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
            a_val = max(40, min(255, int(alpha)))
            if compact:
                ex_style |= WS_EX_LAYERED
                if interactive:
                    ex_style &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
                else:
                    ex_style |= (WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
                user32.SetWindowLongW(h, GWL_EXSTYLE, ex_style)
                flags = (LWA_COLORKEY | LWA_ALPHA) if a_val < 255 else LWA_COLORKEY
                user32.SetLayeredWindowAttributes(h, 0x00030201, a_val, flags)
            elif a_val < 255:
                ex_style = (ex_style | WS_EX_LAYERED) & ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
                user32.SetWindowLongW(h, GWL_EXSTYLE, ex_style)
                user32.SetLayeredWindowAttributes(h, 0, a_val, LWA_ALPHA)
            else:
                ex_style &= ~(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
                user32.SetWindowLongW(h, GWL_EXSTYLE, ex_style)
            user32.SetWindowPos(
                h, HWND_TOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED
            )
            if not keep_hidden:
                user32.ShowWindow(h, SW_SHOWNOACTIVATE)
        except Exception:
            pass

    if window is not None and getattr(window, "native", None) is not None:
        try:
            from System import Action
            from System.Drawing import Color
            form = window.native
            def _update_form():
                key = Color.FromArgb(1, 2, 3)  # #010203 -> COLORREF 0x00030201
                # Only flip ShowInTaskbar on the Phone window — flipping it on hidden HUD/popup forms
                # destroys & recreates WinForms' HWND mid-WebView2 init, leaving WebView2 blank/black!
                # Win32 WS_EX_TOOLWINDOW already keeps all HUD/popup windows out of Taskbar & Alt+Tab cleanly.
                want_tb = bool(show_in_taskbar)
                if allow_taskbar_toggle and getattr(form, "ShowInTaskbar", True) != want_tb:
                    form.ShowInTaskbar = want_tb
                if rounded or want_tb:
                    _set_window_app_icon(form.Handle.ToInt32(), form)
                if compact:
                    if form.BackColor != key:
                        form.BackColor = key
                    if form.TransparencyKey != key:
                        form.TransparencyKey = key
                    # Ensure WebView2 control paints transparent over WinForms' exact #010203 chroma-key surface
                    try:
                        for ctrl in form.Controls:
                            if hasattr(ctrl, "DefaultBackgroundColor") and ctrl.DefaultBackgroundColor != Color.Transparent:
                                ctrl.DefaultBackgroundColor = Color.Transparent
                    except Exception:
                        pass
                else:
                    if form.TransparencyKey != Color.Empty:
                        form.TransparencyKey = Color.Empty
                live_h = form.Handle.ToInt32()
                _apply_win32(live_h)
            form.Invoke(Action(_update_form))
            return result_hwnd[0]
        except Exception:
            pass
    _apply_win32(hwnd)
    return result_hwnd[0]


def _flash_fullscreen_overlay_win32(color_bgr: int = 0x002124E5, peak_alpha: int = 148, fade_in_s: float = 0.0, hold_s: float = 0.0, fade_out_s: float = 0.46):
    """Spawns a zero-focus, click-through full-screen Win32 layered overlay (red camera flash or slow black micro-sleep)."""
    if os.name != "nt":
        return
    try:
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
            ]

        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f"EVORPScreenFlash_{os.getpid()}_{threading.get_ident()}"
        brush = gdi32.CreateSolidBrush(color_bgr)

        def _proc(hwnd, msg, wp, lp):
            return user32.DefWindowProcW(hwnd, msg, wp, lp)

        wp_cb = WNDPROC(_proc)
        wc = WNDCLASSW()
        wc.lpfnWndProc = wp_cb
        wc.hInstance = hinst
        wc.hbrBackground = brush
        wc.lpszClassName = cls_name
        user32.RegisterClassW(ctypes.byref(wc))

        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        ex = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | 0x00000008
        hwnd = user32.CreateWindowExW(ex, cls_name, "", WS_POPUP, 0, 0, sw, sh, 0, 0, hinst, None)
        if hwnd:
            start_a = 0 if fade_in_s > 0.01 else peak_alpha
            user32.SetLayeredWindowAttributes(hwnd, 0, start_a, LWA_ALPHA)
            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, sw, sh, SWP_NOACTIVATE | SWP_SHOWWINDOW)
            user32.UpdateWindow(hwnd)
            if fade_in_s > 0.01:
                steps_in = max(8, int(fade_in_s / 0.025))
                dt_in = fade_in_s / steps_in
                for i in range(1, steps_in + 1):
                    time.sleep(dt_in)
                    t = i / steps_in
                    a = int(round(peak_alpha * (t * t)))
                    user32.SetLayeredWindowAttributes(hwnd, 0, min(255, max(0, a)), LWA_ALPHA)
            if hold_s > 0.01:
                time.sleep(hold_s)
            steps = max(10, int(fade_out_s / 0.025))
            step_dt = fade_out_s / steps
            for i in range(1, steps + 1):
                time.sleep(step_dt)
                t = i / steps
                a = int(round(peak_alpha * ((1.0 - t) ** 1.6)))
                user32.SetLayeredWindowAttributes(hwnd, 0, max(0, a), LWA_ALPHA)
            user32.DestroyWindow(hwnd)
        user32.UnregisterClassW(cls_name, hinst)
        if brush:
            gdi32.DeleteObject(brush)
    except Exception:
        pass


class OverlayBridge:
    def __init__(self, eco: CareerEconomy, disp: DispatchManager, telemetry: ACEvoTelemetryReader, worker_starter):
        self._eco = eco
        self._disp = disp
        self._telemetry = telemetry
        self._worker_starter = worker_starter
        self._window = None        # Phone HUD window
        self._pills_win = None     # Always-visible transparent compact status HUD window
        self._popup_win = None     # Natively clickable under-HUD Service Action Popup window
        self._sign_win = None      # Bottom-right German Speed Limit Sign above speedometer
        self._alert_win = None     # Center-screen speed camera radar bar window
        self._circles_win = None   # Center-screen feedback circles window (separate layer!)
        self._gforce_overlay = NativeGForceOverlay(logical_size=136)
        self._hwnd = 0             # Phone HWND
        self._pills_hwnd = 0       # Pills HWND
        self._popup_hwnd = 0       # Popup HWND
        self._sign_hwnd = 0        # Speed Sign HWND
        self._alert_hwnd = 0       # Radar Bar HWND
        self._circles_hwnd = 0     # Feedback Circles HWND
        self._visible = True       # Master visibility (Shift+Tab)
        self._phone_visible = True # Phone visibility (Tab)
        self._phone_active_app = "home"
        self._pills_visible = True # Pills/HUD visibility (Phone top button)
        self._last_caught_flash_ts = 0.0
        self._last_sleep_blackout_ts = 0.0
        self._dream_hud_hidden = False
        self._preview_hidden = False
        self._showroom_confirm = None
        self._popup_visible = False
        self._sign_shown = False    # Speed sign physically hidden via SW_HIDE when idle (zero grey squares!)
        self._alert_shown = False   # Radar bar physically hidden via SW_HIDE when idle
        self._circles_shown = False # Feedback circles physically hidden via SW_HIDE when idle
        self._gforce_shown = False  # Native per-pixel alpha G-Force meter visibility state
        self._has_banner_now = False
        self._compact_interactive = False
        self._last_pill_w = 0
        self._last_pill_h = 0
        self._last_popup_w = 0
        self._last_popup_h = 0
        self._last_popup_y = -1
        self._last_tab_ts = 0.0
        self._last_hide_ts = 0.0
        self._phone_animating = False
        self._phone_anchor_xy = None
        self._phone_toggle_grace_until = 0.0
        self._pills_canvas_w = 0
        self._pills_canvas_h = 0
        self._alt_tabbed_out = False
        self._cmd_queue = queue.Queue()
        self._cmd_lock = threading.Lock()
        self._tray = None
        self._updater = UpdateManager(eco.config.get("update_repo", ""))
        if self._updater.repo:
            self._updater.check_async(on_done=self._on_update_check_done)

    def _on_update_check_done(self, info: dict):
        if info.get("status") == "available":
            self._eco.notify(
                f"UPDATE AVAILABLE: EVO-RP v{info['latest_version']} is out! Open Settings to update.",
                "info", False,
            )

    def _center_layer_phys(self, hwnd: int, y_phys: int, offset_x_phys: int = 0):
        """Centers any Win32 top-level overlay window horizontally in exact physical screen pixels (DPI-immune!)."""
        if os.name != "nt" or not hwnd or not user32.IsWindow(hwnd):
            return
        sw_phys = int(user32.GetSystemMetrics(0))
        sh_phys = int(user32.GetSystemMetrics(1))
        rc = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return
        rw = max(1, rc.right - rc.left)
        rh = max(1, rc.bottom - rc.top)
        x_phys = max(0, min(sw_phys - rw, int((sw_phys - rw) // 2) + int(offset_x_phys)))
        y_clamped = max(0, min(sh_phys - rh, int(y_phys)))
        user32.SetWindowPos(hwnd, HWND_TOPMOST, x_phys, y_clamped, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)

    def _dpi_scale_factor(self) -> float:
        try:
            dpi = int(user32.GetDpiForSystem() or 96)
        except Exception:
            dpi = 96
        return max(1.0, dpi / 96.0)

    def _position_sign_and_alert(self):
        cfg = self._eco.config
        safe_x = max(0, int(cfg.get("hud_safe_x", 0)))
        safe_y = max(0, int(cfg.get("hud_safe_y", 0)))
        scale = self._dpi_scale_factor()
        sh_phys = int(user32.GetSystemMetrics(1))
        base_y_px = int(sh_phys * 0.05) + int(round((safe_y // 2) * scale))
        if self._sign_win and self._sign_hwnd:
            sw, sh = get_logical_screen_size(self._sign_hwnd)
            sr = int(cfg.get("sign_right", 190))
            sb = int(cfg.get("sign_bottom", 175))
            sx = max(0, min(sw - 184, sw - sr - safe_x - 148))
            sy = max(0, min(sh - 184, sh - sb - safe_y - 148))
            self._sign_win.move(sx, sy)
        # 3 independent center layers — all centered in exact physical screen pixels (0 px DPI drift!):
        # 1) Speed Camera Radar Bar (fixed top-center)
        if self._alert_hwnd and user32.IsWindow(self._alert_hwnd):
            self._center_layer_phys(self._alert_hwnd, base_y_px, 0)
        # 2) Feedback Circles (own position sliders)
        if self._circles_hwnd and user32.IsWindow(self._circles_hwnd):
            cox_px = int(round(int(cfg.get("circles_offset_x", 0)) * scale))
            coy_px = int(round(int(cfg.get("circles_offset_y", 0)) * scale))
            self._center_layer_phys(self._circles_hwnd, base_y_px + int(round(76 * scale)) + coy_px, cox_px)
        # 3) Native G-Force Meter (own position sliders)
        gx, gy = self._compute_gforce_xy()
        self._gforce_overlay.set_position(gx, gy, phys_xy=True)
        self._ensure_phone_on_top()

    def _compute_gforce_xy(self) -> tuple[int, int]:
        cfg = self._eco.config
        scale = self._dpi_scale_factor()
        sw_phys = int(user32.GetSystemMetrics(0))
        sh_phys = int(user32.GetSystemMetrics(1))
        sz_px = self._gforce_overlay.pixel_size
        safe_y_px = int(round((max(0, int(cfg.get("hud_safe_y", 0))) // 2) * scale))
        gox_px = int(round(int(cfg.get("gforce_offset_x", 0)) * scale))
        goy_px = int(round(int(cfg.get("gforce_offset_y", 0)) * scale))
        base_y_px = int(sh_phys * 0.05) + safe_y_px
        gx = max(0, min(sw_phys - sz_px, int((sw_phys - sz_px) // 2) + gox_px))
        gy = max(0, min(sh_phys - sz_px, base_y_px + int(round(166 * scale)) + goy_px))
        return gx, gy

    def update_gforce_overlay(self, tel):
        """Feeds the native Win32 per-pixel alpha G-Force meter directly at ~15 Hz from telemetry_worker."""
        if os.name != "nt":
            return
        want_base = bool(
            self._visible
            and self._pills_visible
            and getattr(self._eco, "is_awake", False)
            and not self._alt_tabbed_out
            and tel.connected
            and not tel.is_paused
            and tel.graphics_status not in (0, 1, 3)
        )
        job = self._eco.save.get("active_job") if want_base else None
        if not job or job.get("stage") != "dropoff" or (job.get("hold_kind") == "dropoff" and job.get("hold_start_ts")):
            if self._gforce_shown:
                self._gforce_shown = False
                self._gforce_overlay.hide()
            return
        jk = job.get("kind", "")
        ju = job.get("urgency", "")
        gf_mode = None
        gf_thr = None
        if jk == "taxi" and ju == "chauffeur":
            gf_mode, gf_thr = "limit", self._disp.get_smoothness_g_limit("chauffeur")
        elif jk == "taxi" and ju == "regular":
            gf_mode, gf_thr = "limit", self._disp.get_smoothness_g_limit("regular")
        elif jk == "freight" and ju == "fragile":
            gf_mode, gf_thr = "limit", self._disp.get_smoothness_g_limit("fragile")
        elif jk in ("taxi", "tf_taxi", "tf_client_car") and ju == "daredevil":
            gf_mode, gf_thr = "target", self._disp.get_daredevil_g_target(jk in ("tf_taxi", "tf_client_car"))
        if not gf_mode or not gf_thr:
            if self._gforce_shown:
                self._gforce_shown = False
                self._gforce_overlay.hide()
            return
        lat_g = float(tel.acc_g[0]) if tel.acc_g else 0.0
        lon_g = float(tel.acc_g[2]) if tel.acc_g else 0.0
        mag_g = float(getattr(self._disp, "_smooth_mag_g", 0.0)) if gf_mode == "limit" else math.hypot(lat_g, lon_g)
        gx, gy = self._compute_gforce_xy()
        was_shown = self._gforce_shown
        self._gforce_shown = True
        self._gforce_overlay.update(True, lat_g, lon_g, mag_g, float(gf_thr), gf_mode, gx, gy, phys_xy=True)
        if not was_shown:
            self._ensure_phone_on_top()

    def _ensure_phone_on_top(self):
        """Keeps the Phone window strictly above all HUD windows (Speed Sign, Radar, Pills, Popups)."""
        if self._alt_tabbed_out:
            return
        if os.name == "nt" and self._phone_visible and self._hwnd and user32.IsWindow(self._hwnd):
            try:
                user32.SetWindowPos(self._hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            except Exception:
                pass

    def _focus_acevo(self):
        """Returns Windows keyboard focus cleanly back to Assetto Corsa EVO so TAB/M work immediately."""
        if os.name != "nt":
            return
        try:
            ace_hwnd, _ = _find_acevo_window()
            if ace_hwnd and user32.IsWindow(ace_hwnd) and not user32.IsIconic(ace_hwnd):
                user32.SetForegroundWindow(ace_hwnd)
        except Exception:
            pass

    def focus_game_key(self, key_name: str = ""):
        """Called when user hits a game key (like M for Map) while Phone has focus: returns focus to AC EVO."""
        self._focus_acevo()
        if os.name == "nt" and key_name and len(key_name) == 1:
            try:
                vk = ord(key_name.upper())
                time.sleep(0.03)
                user32.keybd_event(vk, 0, 0, 0)
                user32.keybd_event(vk, 0, 0x0002, 0)
            except Exception:
                pass

    def _sync_foreground_visibility(self):
        """Hides HUD overlays when user Alt-Tabs away from AC EVO to another app, and restores them on return."""
        if os.name != "nt" or self._phone_animating or time.time() < self._phone_toggle_grace_until:
            return
        ace_hwnd, ace_pid = _find_acevo_window()
        if not ace_hwnd:
            if self._alt_tabbed_out:
                self._alt_tabbed_out = False
            return
        fg = user32.GetForegroundWindow()
        if not fg:
            return
        fg_pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(fg, ctypes.byref(fg_pid))
        is_game_or_self = (int(fg_pid.value) in (_OWN_PID, ace_pid))
        if not is_game_or_self and not self._alt_tabbed_out:
            self._alt_tabbed_out = True
            for h in (self._pills_hwnd, self._popup_hwnd, self._sign_hwnd, self._alert_hwnd, self._circles_hwnd):
                if h and user32.IsWindow(h):
                    try:
                        user32.ShowWindow(h, SW_HIDE)
                    except Exception:
                        pass
            self._gforce_overlay.hide()
            self._gforce_shown = False
            if self._hwnd and self._phone_visible and user32.IsWindow(self._hwnd):
                try:
                    user32.SetWindowPos(self._hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
                except Exception:
                    pass
        elif is_game_or_self and self._alt_tabbed_out:
            self._alt_tabbed_out = False
            awake = bool(getattr(self._eco, "is_awake", False))
            if self._visible and self._pills_visible and awake:
                if self._pills_hwnd and user32.IsWindow(self._pills_hwnd):
                    user32.ShowWindow(self._pills_hwnd, SW_SHOWNOACTIVATE)
                if self._popup_visible and self._popup_hwnd and user32.IsWindow(self._popup_hwnd):
                    user32.ShowWindow(self._popup_hwnd, SW_SHOWNOACTIVATE)
                if self._sign_shown and self._sign_hwnd and user32.IsWindow(self._sign_hwnd):
                    user32.ShowWindow(self._sign_hwnd, SW_SHOWNOACTIVATE)
                if self._alert_shown and self._alert_hwnd and user32.IsWindow(self._alert_hwnd):
                    user32.ShowWindow(self._alert_hwnd, SW_SHOWNOACTIVATE)
                if self._circles_shown and self._circles_hwnd and user32.IsWindow(self._circles_hwnd):
                    user32.ShowWindow(self._circles_hwnd, SW_SHOWNOACTIVATE)
            if self._hwnd and self._phone_visible and user32.IsWindow(self._hwnd):
                user32.SetWindowPos(self._hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _attach_windows(self, phone_win, pills_win, popup_win=None, sign_win=None, alert_win=None, gforce_win=None, circles_win=None):
        self._window = phone_win
        self._pills_win = pills_win
        self._popup_win = popup_win
        self._sign_win = sign_win
        self._alert_win = alert_win
        self._circles_win = circles_win
        self._gforce_overlay.start()
        time.sleep(0.45)
        try:
            self._hwnd = phone_win.native.Handle.ToInt32()
        except Exception:
            self._hwnd = user32.FindWindowW(None, APP_TITLE)
        try:
            self._pills_hwnd = pills_win.native.Handle.ToInt32()
        except Exception:
            self._pills_hwnd = user32.FindWindowW(None, PILLS_TITLE)
        if popup_win is not None:
            try:
                popup_win.events.loaded.wait(timeout=3.5)
            except Exception:
                pass
            try:
                self._popup_hwnd = popup_win.native.Handle.ToInt32()
            except Exception:
                self._popup_hwnd = user32.FindWindowW(None, POPUP_TITLE)
            self._popup_hwnd = apply_window_style(self._popup_win, self._popup_hwnd, False, keep_hidden=True, alpha=POPUP_ALPHA)
            if self._popup_hwnd:
                user32.ShowWindow(self._popup_hwnd, SW_HIDE)
            self._popup_visible = False
        if sign_win is not None:
            try:
                self._sign_hwnd = sign_win.native.Handle.ToInt32()
            except Exception:
                self._sign_hwnd = user32.FindWindowW(None, SIGN_TITLE)
            self._sign_hwnd = apply_window_style(self._sign_win, self._sign_hwnd, True, interactive=False, keep_hidden=True)
            if self._sign_hwnd:
                user32.ShowWindow(self._sign_hwnd, SW_HIDE)
            self._sign_shown = False
        if alert_win is not None:
            try:
                self._alert_hwnd = alert_win.native.Handle.ToInt32()
            except Exception:
                self._alert_hwnd = user32.FindWindowW(None, ALERT_TITLE)
            self._alert_hwnd = apply_window_style(self._alert_win, self._alert_hwnd, True, interactive=False, keep_hidden=True)
            if self._alert_hwnd:
                user32.ShowWindow(self._alert_hwnd, SW_HIDE)
            self._alert_shown = False
            if self._circles_hwnd:
                user32.ShowWindow(self._circles_hwnd, SW_HIDE)
            self._circles_shown = False
        if circles_win is not None:
            try:
                self._circles_hwnd = circles_win.native.Handle.ToInt32()
            except Exception:
                self._circles_hwnd = user32.FindWindowW(None, CIRCLES_TITLE)
            self._circles_hwnd = apply_window_style(self._circles_win, self._circles_hwnd, True, interactive=False, keep_hidden=True)
            if self._circles_hwnd:
                user32.ShowWindow(self._circles_hwnd, SW_HIDE)
            self._circles_shown = False
        try:
            self._position_sign_and_alert()
        except Exception:
            pass
        try:
            # Wait briefly for phone HTML/CSS to finish painting so it appears cleanly with zero blank flash
            try:
                phone_win.events.loaded.wait(timeout=2.5)
            except Exception:
                pass
            show_tb = bool(self._eco.config.get("show_taskbar_icon", False))
            # Capture canonical on-screen physical resting anchor ONCE (only updated by explicit user drag!)
            self._hwnd = apply_window_style(self._window, self._hwnd, False, keep_hidden=True, alpha=PHONE_ALPHA, show_in_taskbar=show_tb, rounded=True, allow_taskbar_toggle=True)
            _set_window_app_icon(self._hwnd)
            self._phone_anchor_xy = self._clamp_phone_phys_xy(*self._get_phys_xy())
            if self._hwnd:
                px0, py0 = self._phone_anchor_xy
                user32.SetWindowPos(self._hwnd, HWND_TOPMOST, px0, py0, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
                user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE)
            self._compact_interactive = False
            keep_pills_hidden = not getattr(self._eco, "is_awake", False)
            self._pills_hwnd = apply_window_style(self._pills_win, self._pills_hwnd, True, interactive=False, keep_hidden=keep_pills_hidden, alpha=HUD_ALPHA)
            if keep_pills_hidden and self._pills_hwnd:
                user32.ShowWindow(self._pills_hwnd, SW_HIDE)
                self._dream_hud_hidden = True
        except Exception:
            pass
        self._worker_starter(self)

        # Re-assert taskbar/TOOLWINDOW & chroma-key once WebView2 finishes mounting Chromium child windows
        def _post_mount_fix():
            time.sleep(1.8)
            try:
                tb_now = bool(self._eco.config.get("show_taskbar_icon", False))
                awake_now = bool(getattr(self._eco, "is_awake", False))
                if not self._phone_animating:
                    self._hwnd = apply_window_style(self._window, self._hwnd, False, keep_hidden=not self._phone_visible, alpha=PHONE_ALPHA, show_in_taskbar=tb_now, rounded=True, allow_taskbar_toggle=True)
                    _set_window_app_icon(self._hwnd)
                    if self._phone_visible and self._phone_anchor_xy is None:
                        self._phone_anchor_xy = self._clamp_phone_phys_xy(*self._get_phys_xy())
                self._pills_hwnd = apply_window_style(self._pills_win, self._pills_hwnd, True, interactive=False, keep_hidden=not (self._visible and self._pills_visible and awake_now), alpha=HUD_ALPHA)
                if self._sign_win:
                    self._sign_hwnd = apply_window_style(self._sign_win, self._sign_hwnd, True, interactive=False, keep_hidden=not self._sign_shown)
                if self._alert_win:
                    self._alert_hwnd = apply_window_style(self._alert_win, self._alert_hwnd, True, interactive=False, keep_hidden=not self._alert_shown)
                if self._circles_win:
                    self._circles_hwnd = apply_window_style(self._circles_win, self._circles_hwnd, True, interactive=False, keep_hidden=not self._circles_shown)
                if self._popup_win:
                    self._popup_hwnd = apply_window_style(self._popup_win, self._popup_hwnd, False, keep_hidden=not (self._popup_visible and not self._alt_tabbed_out), alpha=POPUP_ALPHA)
                self._ensure_phone_on_top()
            except Exception:
                pass
        import threading
        threading.Thread(target=_post_mount_fix, daemon=True).start()

    def set_sign_visible(self, show: bool):
        """Physically hides/shows the Speed Sign window so idle frames can NEVER paint a grey square."""
        if not self._sign_win or not self._sign_hwnd:
            return
        want = bool(show and self._visible and self._pills_visible and getattr(self._eco, "is_awake", False) and not self._alt_tabbed_out)
        if want == self._sign_shown:
            return
        self._sign_shown = want
        try:
            if want:
                self._sign_hwnd = apply_window_style(self._sign_win, self._sign_hwnd, True, interactive=False, keep_hidden=True)
                user32.ShowWindow(self._sign_hwnd, SW_SHOWNOACTIVATE)
                self._ensure_phone_on_top()
            else:
                user32.ShowWindow(self._sign_hwnd, SW_HIDE)
        except Exception:
            pass

    def set_alert_visible(self, show: bool):
        """Physically hides/shows the Center Alert & Speed Camera Radar window so idle frames NEVER paint a grey square."""
        if not self._alert_win or not self._alert_hwnd:
            return
        want = bool(show and self._visible and self._pills_visible and getattr(self._eco, "is_awake", False) and not self._alt_tabbed_out)
        if want == self._alert_shown:
            return
        self._alert_shown = want
        try:
            if want:
                self._alert_hwnd = apply_window_style(self._alert_win, self._alert_hwnd, True, interactive=False, keep_hidden=True)
                self._position_sign_and_alert()
                user32.ShowWindow(self._alert_hwnd, SW_SHOWNOACTIVATE)
                self._ensure_phone_on_top()
            else:
                user32.ShowWindow(self._alert_hwnd, SW_HIDE)
        except Exception:
            pass

    def set_circles_visible(self, show: bool):
        """Physically hides/shows the dedicated Feedback Circles layer so idle frames NEVER paint artifacts."""
        if not self._circles_win or not self._circles_hwnd:
            return
        want = bool(show and self._visible and self._pills_visible and getattr(self._eco, "is_awake", False) and not self._alt_tabbed_out)
        if want == self._circles_shown:
            return
        self._circles_shown = want
        try:
            if want:
                self._circles_hwnd = apply_window_style(self._circles_win, self._circles_hwnd, True, interactive=False, keep_hidden=True)
                self._position_sign_and_alert()
                user32.ShowWindow(self._circles_hwnd, SW_SHOWNOACTIVATE)
                self._ensure_phone_on_top()
            else:
                user32.ShowWindow(self._circles_hwnd, SW_HIDE)
        except Exception:
            pass

    def set_gforce_visible(self, show: bool):
        """Legacy JS no-op: G-Force meter is now rendered natively via Win32 UpdateLayeredWindow."""
        if not show:
            self._gforce_shown = False
            self._gforce_overlay.hide()

    def _process_pending_commands(self):
        if self._cmd_queue.empty():
            return
        with self._cmd_lock:
            cmds = []
            while not self._cmd_queue.empty():
                try:
                    cmds.append(self._cmd_queue.get_nowait())
                except queue.Empty:
                    break
            ran_phone = False
            for cmd in cmds:
                if cmd in ("toggle_phone", "toggle_compact"):
                    if not ran_phone:
                        ran_phone = True
                        self._do_toggle_phone()
                elif cmd == "toggle_pills":
                    self._do_toggle_pills()
                elif cmd == "toggle_hide":
                    self._do_toggle_hide()

    def _dist_km(self, x: float, z: float) -> float:
        px, _, pz = self._telemetry.state.coords
        mult = self._eco.config.get("world_distance_mult", 1.25)
        if math.hypot(px, pz) <= 10.0:
            return max(0.1, round(math.hypot(x - px, z - pz) / 1000.0 * mult, 1))
        return max(0.1, round(ROAD_ROUTER.route_km(px, pz, x, z, mult), 1))

    def _compute_pills_xy(self, desired_w: int) -> tuple[int, int]:
        ref_hwnd = self._pills_hwnd or self._hwnd
        sw, sh = get_logical_screen_size(ref_hwnd)
        cfg = self._eco.config
        safe_x = max(0, int(cfg.get("hud_safe_x", 0)))
        safe_y = max(0, int(cfg.get("hud_safe_y", 0)))
        py = max(0, min(sh - 100, int(cfg.get("pills_y", COMPACT_TOP_Y)) + safe_y))
        if cfg.get("pills_align") == "left" and cfg.get("pills_x") is not None:
            px = max(0, min(sw - desired_w, int(cfg["pills_x"]) + safe_x))
        else:
            rg = int(cfg.get("pills_right_gap", 16))
            px = max(0, min(sw - desired_w, sw - desired_w - rg - safe_x))
        return px, py

    def _sync_popup_position(self):
        """Repositions the visible popup cleanly beneath pills content without flickering."""
        if not self._popup_win or not self._popup_hwnd or not self._popup_visible:
            return
        sw, sh = get_logical_screen_size(self._pills_hwnd or self._hwnd)
        desired_w = self._last_popup_w or 340
        desired_h = self._last_popup_h or 90
        safe_x = max(0, int(self._eco.config.get("hud_safe_x", 0)))
        safe_y = max(0, int(self._eco.config.get("hud_safe_y", 0)))
        pills_y = max(0, int(self._eco.config.get("pills_y", COMPACT_TOP_Y)) + safe_y)
        banner_offset = max(24, self._last_pill_h + 6) if self._last_pill_h > 20 else 6
        py = max(12, min(sh - desired_h - 8, pills_y + banner_offset))
        if self._eco.config.get("pills_align") == "left" and self._eco.config.get("pills_x") is not None:
            px = max(0, min(sw - desired_w, int(self._eco.config["pills_x"]) + safe_x))
        else:
            rg = int(self._eco.config.get("pills_right_gap", 16))
            px = max(0, min(sw - desired_w, sw - desired_w - rg - safe_x))
        if abs(py - self._last_popup_y) >= 3:
            self._last_popup_y = py
            try:
                self._popup_win.move(px, py)
            except Exception:
                pass

    def fit_compact_size(self, w: int, h: int):
        """Tracks live HUD content height for popup stacking WITHOUT resizing pills_win (eliminates WebView2 flicker!)."""
        if not self._pills_win or not self._visible:
            return
        sw, sh = get_logical_screen_size(self._pills_hwnd or self._hwnd)
        desired_w = max(240, min(sw - 24, int(math.ceil(w))))
        desired_h = max(20, min(max(240, sh - 80), 760, int(math.ceil(h))))
        h_changed = abs(desired_h - self._last_pill_h) >= 4
        if h_changed:
            self._last_pill_h = desired_h
            self._sync_popup_position()
        # Only allocate/grow the transparent click-through canvas if width grew beyond current canvas or uninitialized
        canvas_w = max(360, desired_w)
        canvas_h = min(740, max(420, sh - 80))
        if self._pills_canvas_w < canvas_w or self._pills_canvas_h == 0:
            self._pills_canvas_w = canvas_w
            self._pills_canvas_h = canvas_h
            self._last_pill_w = canvas_w
            px, py = self._compute_pills_xy(canvas_w)
            self._pills_win.resize(canvas_w, canvas_h)
            self._pills_win.move(px, py)

    def _hide_popup(self):
        if self._popup_hwnd and self._popup_visible:
            try:
                user32.ShowWindow(self._popup_hwnd, SW_HIDE)
            except Exception:
                pass
        self._popup_visible = False
        self._last_popup_sig = ""
        self._popup_ack_sig = ""
        self._popup_push_count = 0

    def fit_popup_size(self, w: int, h: int, show: bool = True, from_js: bool = True):
        if not self._popup_win or not self._popup_hwnd:
            return
        if not show or not self._visible or not self._pills_visible or not getattr(self._eco, "is_awake", False) or self._alt_tabbed_out:
            self._hide_popup()
            return
        if from_js:
            self._popup_ack_sig = getattr(self, "_last_popup_sig", "")
        # Always query DPI from an on-screen HWND (pills/phone) — never off-screen (-2400,-2400) _popup_hwnd!
        sw, sh = get_logical_screen_size(self._pills_hwnd or self._hwnd)
        desired_w = max(340, min(sw - 24, int(math.ceil(w))))
        desired_h = max(56, min(max(240, sh - 100), 680, int(math.ceil(h)) + 2))
        safe_x = max(0, int(self._eco.config.get("hud_safe_x", 0)))
        safe_y = max(0, int(self._eco.config.get("hud_safe_y", 0)))
        pills_y = max(0, int(self._eco.config.get("pills_y", COMPACT_TOP_Y)) + safe_y)
        banner_offset = max(24, self._last_pill_h + 6) if self._last_pill_h > 20 else 6
        py = max(12, min(sh - desired_h - 8, pills_y + banner_offset))
        if self._eco.config.get("pills_align") == "left" and self._eco.config.get("pills_x") is not None:
            px = max(0, min(sw - desired_w, int(self._eco.config["pills_x"]) + safe_x))
        else:
            rg = int(self._eco.config.get("pills_right_gap", 16))
            px = max(0, min(sw - desired_w, sw - desired_w - rg - safe_x))
        if (
            abs(desired_w - self._last_popup_w) >= 4
            or abs(desired_h - self._last_popup_h) >= 4
            or abs(py - self._last_popup_y) >= 4
            or not self._popup_visible
        ):
            self._last_popup_w = desired_w
            self._last_popup_h = desired_h
            self._last_popup_y = py
            self._popup_win.resize(desired_w, desired_h)
            self._popup_win.move(px, py)
        if not self._popup_visible:
            self._popup_visible = True
            try:
                self._popup_hwnd = apply_window_style(self._popup_win, self._popup_hwnd, False, keep_hidden=False, alpha=POPUP_ALPHA)
                user32.ShowWindow(self._popup_hwnd, SW_SHOWNOACTIVATE)
                user32.SetWindowPos(
                    self._popup_hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
                )
                self._ensure_phone_on_top()
            except Exception:
                pass

    def _init_pills_bar_size(self, has_banner: bool):
        if not self._pills_win or not self._visible or self._pills_canvas_w > 0:
            return
        sw, sh = get_logical_screen_size(self._pills_hwnd or self._hwnd)
        canvas_w = 360
        canvas_h = min(740, max(420, sh - 80))
        self._pills_canvas_w = canvas_w
        self._pills_canvas_h = canvas_h
        self._last_pill_w = canvas_w
        self._last_pill_h = 160 if has_banner else 96
        px, py = self._compute_pills_xy(canvas_w)
        self._pills_win.resize(canvas_w, canvas_h)
        self._pills_win.move(px, py)

    def start_phone_drag(self):
        """Native Win32 drag for the Phone window from its status bar, then persists final position."""
        if not self._window or getattr(self._window, "native", None) is None:
            return
        try:
            from System import Action
            form = self._window.native
            hwnd = self._hwnd or form.Handle.ToInt32()
            def _native_drag():
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
            form.Invoke(Action(_native_drag))
            self._phone_anchor_xy = self._clamp_phone_phys_xy(*self._get_phys_xy())
            self._eco.config["window_x"] = int(self._window.x)
            self._eco.config["window_y"] = int(self._window.y)
            save_json(CONFIG_FILE, self._eco.config)
            self._ensure_phone_on_top()
        except Exception:
            pass

    def start_pills_drag(self):
        """Native Win32 drag for the entire Driving Pills bar as one unit, then persists position."""
        if not self._pills_win or getattr(self._pills_win, "native", None) is None:
            return
        try:
            from System import Action
            form = self._pills_win.native
            hwnd = self._pills_hwnd or form.Handle.ToInt32()
            def _native_drag():
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
            form.Invoke(Action(_native_drag))
            # Persist final position & left/right anchor after mouse release
            sw = get_logical_screen_width(hwnd)
            nx = int(self._pills_win.x)
            ny = max(0, int(self._pills_win.y))
            cur_w = self._last_pill_w or int(self._pills_win.width)
            self._eco.config["pills_x"] = max(0, min(sw - cur_w, nx))
            self._eco.config["pills_y"] = ny
            self._eco.config["pills_right_gap"] = max(0, sw - (nx + cur_w))
            self._eco.config["pills_align"] = "left" if (nx + cur_w / 2.0) < (sw / 2.0) else "right"
            save_json(CONFIG_FILE, self._eco.config)
        except Exception:
            pass

    def reset_pills_pos(self):
        self._eco.config["pills_x"] = None
        self._eco.config["pills_y"] = COMPACT_TOP_Y
        self._eco.config["pills_right_gap"] = 16
        self._eco.config["pills_align"] = "right"
        save_json(CONFIG_FILE, self._eco.config)
        if self._pills_win:
            cur_w = self._last_pill_w or self._pills_win.width
            px, py = self._compute_pills_xy(cur_w)
            self._pills_win.move(px, py)
        self._eco.notify("HUD position reset to top-right.", "ok")

    def _reposition_all_hud(self):
        if self._pills_win and self._pills_hwnd:
            cur_w = self._last_pill_w or int(self._pills_win.width)
            px, py = self._compute_pills_xy(cur_w)
            self._pills_win.move(px, py)
        self._position_sign_and_alert()
        if self._popup_win and self._popup_hwnd and self._popup_visible:
            self._last_popup_y = -1
            self.fit_popup_size(self._last_popup_w or 340, self._last_popup_h or 90, True)

    def nudge_sign(self, d_right: int, d_bottom: int):
        sw, sh = get_logical_screen_size(self._sign_hwnd or self._hwnd)
        cur_r = int(self._eco.config.get("sign_right", 190))
        cur_b = int(self._eco.config.get("sign_bottom", 175))
        self._eco.config["sign_right"] = max(-80, min(sw - 60, cur_r + int(d_right)))
        self._eco.config["sign_bottom"] = max(-80, min(sh - 60, cur_b + int(d_bottom)))
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()

    def set_sign_pos(self, sign_right: int, sign_bottom: int):
        sw, sh = get_logical_screen_size(self._sign_hwnd or self._hwnd)
        self._eco.config["sign_right"] = max(-80, min(sw - 60, int(sign_right)))
        self._eco.config["sign_bottom"] = max(-80, min(sh - 60, int(sign_bottom)))
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()

    def reset_sign_pos(self):
        self._eco.config["sign_right"] = 190
        self._eco.config["sign_bottom"] = 175
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()
        self._eco.notify("Speed Sign reset to default (R 190 · B 175).", "ok")

    def set_gforce_pos(self, offset_x: int, offset_y: int):
        self._eco.config["gforce_offset_x"] = max(-800, min(800, int(offset_x)))
        self._eco.config["gforce_offset_y"] = max(-200, min(750, int(offset_y)))
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()

    def reset_gforce_pos(self):
        self._eco.config["gforce_offset_x"] = 0
        self._eco.config["gforce_offset_y"] = 0
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()
        self._eco.notify("G-Force Meter position reset to center.", "ok")

    def set_circles_pos(self, offset_x: int, offset_y: int):
        self._eco.config["circles_offset_x"] = max(-800, min(800, int(offset_x)))
        self._eco.config["circles_offset_y"] = max(-200, min(750, int(offset_y)))
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()

    def reset_circles_pos(self):
        self._eco.config["circles_offset_x"] = 0
        self._eco.config["circles_offset_y"] = 0
        save_json(CONFIG_FILE, self._eco.config)
        self._position_sign_and_alert()
        self._eco.notify("Feedback Circles position reset to center.", "ok")

    def set_hud_safezone(self, safe_x: int, safe_y: int):
        self._eco.config["hud_safe_x"] = max(0, min(500, int(safe_x)))
        self._eco.config["hud_safe_y"] = max(0, min(360, int(safe_y)))
        save_json(CONFIG_FILE, self._eco.config)
        self._reposition_all_hud()

    def reset_hud_safezone(self):
        self._eco.config["hud_safe_x"] = 0
        self._eco.config["hud_safe_y"] = 0
        save_json(CONFIG_FILE, self._eco.config)
        self._reposition_all_hud()
        self._eco.notify("HUD Safezone reset to 0 px.", "ok")

    def set_show_hud_stats(self, val: bool):
        self._eco.config["show_hud_stats"] = bool(val)
        save_json(CONFIG_FILE, self._eco.config)

    def set_text_scale(self, val: int):
        try:
            v = int(val)
        except Exception:
            v = 100
        if v not in (85, 100, 115, 130):
            v = 100
        self._eco.config["text_scale"] = v
        save_json(CONFIG_FILE, self._eco.config)
        # Force popup/pills re-measure on next tick
        self._last_popup_w = 0
        self._last_popup_h = 0
        self._last_pill_w = 0
        self._last_pill_h = 0

    def set_distance_unit(self, unit: str):
        u = "mi" if str(unit or "").lower() in ("mi", "miles", "mph") else "km"
        self._eco.config["distance_unit"] = u
        save_json(CONFIG_FILE, self._eco.config)
        self._last_popup_sig = ""

    def set_language(self, lang: str):
        lg = str(lang or "en").lower()
        if lg not in ("en", "de", "fr", "es", "it"):
            lg = "en"
        self._eco.config["language"] = lg
        save_json(CONFIG_FILE, self._eco.config)
        self._last_popup_sig = ""

    def set_show_taskbar_icon(self, val: bool):
        want = bool(val)
        self._eco.config["show_taskbar_icon"] = want
        save_json(CONFIG_FILE, self._eco.config)
        if self._window and self._hwnd:
            self._hwnd = apply_window_style(
                self._window, self._hwnd, False,
                keep_hidden=not (self._phone_visible and self._visible),
                alpha=PHONE_ALPHA,
                show_in_taskbar=want,
                rounded=True,
                allow_taskbar_toggle=True,
            )
            _set_window_app_icon(self._hwnd)
        self._eco.notify("Taskbar icon " + ("enabled." if want else "hidden (System Tray only)."), "info", False)

    def reset_warnings(self):
        self._eco.save["warning_counts"] = {}
        self._eco.persist(immediate=True)
        self._eco.notify("Auto-muted yellow mission warnings have been reset.", "ok", False)

    def note_damage_icon_seen(self):
        if getattr(self._eco, "is_awake", False):
            self._eco.notify_warning(
                "damage_icons_info",
                "DAMAGE ICONS: Amber wrench = light damage, Red = heavy (25%+), Green = free Not-At-Fault repair at any garage.",
                max_shows=3,
            )

    def nudge_pills_refresh(self):
        """Nudges pills_win to repaint promptly when WebView2 throttles background timers behind fullscreen AC EVO."""
        if not self._pills_win or not self._visible or not self._pills_visible or self._alt_tabbed_out:
            return
        if not getattr(self._eco, "is_awake", False):
            return
        now = time.time()
        if now - float(getattr(self, "_last_pills_nudge_ts", 0.0)) < 0.45:
            return
        self._last_pills_nudge_ts = now
        pw = self._pills_win
        threading.Thread(
            target=lambda: pw.evaluate_js("if(typeof refreshState==='function')refreshState();"),
            daemon=True,
        ).start()

    def trigger_screen_flash(self):
        threading.Thread(target=_flash_fullscreen_overlay_win32, args=(0x002124E5, 148, 0.0, 0.0, 0.46), daemon=True).start()

    def trigger_sleep_blackout(self):
        threading.Thread(target=_flash_fullscreen_overlay_win32, args=(0x00000000, 220, 1.35, 0.55, 1.65), daemon=True).start()

    def _sync_hud_windows_for_awake(self):
        awake = bool(getattr(self._eco, "is_awake", False))
        if not awake:
            if self._pills_hwnd:
                try:
                    user32.ShowWindow(self._pills_hwnd, SW_HIDE)
                except Exception:
                    pass
            if self._sign_hwnd:
                try:
                    user32.ShowWindow(self._sign_hwnd, SW_HIDE)
                except Exception:
                    pass
            self._sign_shown = False
            if self._alert_hwnd:
                try:
                    user32.ShowWindow(self._alert_hwnd, SW_HIDE)
                except Exception:
                    pass
            if self._circles_hwnd:
                try:
                    user32.ShowWindow(self._circles_hwnd, SW_HIDE)
                except Exception:
                    pass
            self._alert_shown = False
            self._gforce_overlay.hide()
            self._gforce_shown = False
            self._hide_popup()
            self._dream_hud_hidden = True
        elif self._dream_hud_hidden:
            self._dream_hud_hidden = False
            if self._pills_win and self._visible and self._pills_visible:
                try:
                    self._last_pill_w = 0
                    self._pills_canvas_w = 0
                    self._pills_canvas_h = 0
                    self._init_pills_bar_size(False)
                    self._pills_hwnd = apply_window_style(self._pills_win, self._pills_hwnd, True, interactive=False, keep_hidden=False, alpha=HUD_ALPHA)
                    if self._pills_hwnd:
                        user32.ShowWindow(self._pills_hwnd, SW_SHOWNOACTIVATE)
                    self._ensure_phone_on_top()
                    pw = self._pills_win
                    threading.Thread(
                        target=lambda: pw.evaluate_js("if(typeof refreshState==='function')refreshState();"),
                        daemon=True,
                    ).start()
                except Exception:
                    pass

    def wake_up_slot(self, slot: int):
        ok, msg = self._eco.wake_up_slot(int(slot))
        self._sync_hud_windows_for_awake()
        return {"ok": ok, "msg": msg}

    def enter_dreaming(self):
        ok, msg = self._eco.enter_dreaming()
        self._sync_hud_windows_for_awake()
        return {"ok": ok, "msg": msg}

    def rename_slot(self, slot: int, new_name: str):
        ok, msg = self._eco.rename_slot(int(slot), str(new_name or ""))
        return {"ok": ok, "msg": msg}

    def copy_slot(self, src_slot: int, dst_slot: int):
        ok, msg = self._eco.copy_slot(int(src_slot), int(dst_slot))
        return {"ok": ok, "msg": msg}

    def delete_slot(self, slot: int):
        ok, msg = self._eco.delete_slot(int(slot))
        self._sync_hud_windows_for_awake()
        return {"ok": ok, "msg": msg}

    def reset_slot(self, slot: int):
        ok, msg = self._eco.reset_slot(int(slot))
        return {"ok": ok, "msg": msg}

    def trigger_flashback(self):
        ok, msg = self._eco.trigger_flashback()
        if not ok:
            self._eco.notify(msg, "amber", False)
        return {"ok": ok, "msg": msg}

    def get_state(self):
        self._process_pending_commands()
        s = self._eco.save
        tel = self._telemetry.state
        lvl, xp_in_lvl, xp_next_lvl = compute_level_from_xp(s.get("xp", 0))
        lic = self._eco.get_current_license()
        rating = self._eco.get_driver_rating()
        veh = self._eco.get_active_vehicle_info(tel)
        active_dmg = veh.get("damage_pct", 0.0) if veh else 0.0
        v_seats = int(veh["seats"]) if veh else 0
        seat_txt = f"{v_seats} {'seat' if v_seats == 1 else 'seats'}"
        veh_sum = (
            f"{veh['name'][:22]} [CARGO:{veh['cargo'].upper()} | {seat_txt} | DMG:{active_dmg:.0f}%]"
            if veh else "NO CAR // CARGO: NONE | 0 seats | DMG: 0%"
        )
        v_mode = veh.get("mode", "none") if veh else "none"
        v_tag = veh.get("status_tag", "NO VEHICLE") if veh else "NO VEHICLE"
        veh_info = {
            "name": (veh.get("short_name") or veh["name"]) if veh else "No Active Vehicle",
            "cargo": veh["cargo"].capitalize() if veh else "None",
            "seats": v_seats,
            "dmg_pct": round(active_dmg, 0),
            "mode": v_mode,
            "status_tag": v_tag,
            "is_rental": v_mode in ("rental", "race_rental"),
            "rent_per_min": int(veh.get("rent_per_min", 0)) if veh else 0,
            "has_car": bool(veh),
        }

        dr = s.get("active_daily_race")
        rental = s.get("active_rental")
        job = s.get("active_job")
        btg = s.get("tf_active_run")
        dist_mult = self._eco.config.get("world_distance_mult", 1.45)

        has_banner = bool(self._eco.banner["msg"] and (time.time() - self._eco.banner["ts"] < 14.5))
        self._has_banner_now = has_banner

        # Strict non-overlapping Action Popup Hierarchy:
        # 1. Active Shift Next-Job / No-Jobs Card
        # 2. Full Cover Garage Repair Settlement Choice (Claim vs Pay Cash)
        # 3. StVO Speed Camera Fine
        # 4. Race Finish Purse Claim
        # 5. Physics-Gated MP Crash Dispute
        # 6. First-Time Tutorial Tip
        # 7. Parked Venue (Hotel/Restaurant/Gas) — NEVER shown while on an active job!
        # Hide shift offer HUD popup whenever Phone is visible (Phone already shows it inline or via #phone-offer-banner)
        park_prompt = None
        # Priority 0: Completed Job Receipt — stays up until user dismisses, THEN next shift job appears!
        pjr = getattr(self._eco, "pending_job_receipt", None)
        if pjr and (time.time() - float(pjr.get("ts", 0.0)) <= 90.0):
            st_n = max(1, min(5, int(round(float(pjr.get("stars", 5))))))
            stars_s = "★" * st_n + "☆" * (5 - st_n)
            tips_t = round(float(pjr.get("speed_tip", 0.0)) + float(pjr.get("comfort_tip", 0.0)))
            j_lines = [
                {"label": f"{pjr.get('title', 'Job')} → {pjr.get('dest', '')}", "amount": pjr.get("time_mmss", ""), "pos": True},
                {"label": "Base Fare", "amount": f"+{float(pjr.get('base', 0.0)):,.0f} €", "pos": True},
            ]
            if tips_t > 0:
                j_lines.append({"label": "Speed & Smooth Tips", "amount": f"+{tips_t:,.0f} €", "pos": True})
            if float(pjr.get("deductions", 0.0)) > 0:
                j_lines.append({"label": "Penalties / Damage", "amount": f"-{float(pjr['deductions']):,.0f} €", "pos": False})
            if float(pjr.get("loan_paid", 0.0)) > 0:
                j_lines.append({"label": "Bank Loan Auto-Pay (25%)", "amount": f"-{float(pjr['loan_paid']):,.0f} €", "pos": False})
            park_prompt = {
                "zone_id": "__job_receipt__", "kind": "shift",
                "title": f"JOB COMPLETE · {stars_s}",
                "lines": j_lines,
                "total_line": {"label": f"Total Credited (+{int(pjr.get('xp', 0))} XP)", "amount": f"+{float(pjr.get('total', 0.0)):,.0f} €", "pos": True},
                "info": "",
                "actions": [
                    {"label": "OK", "cls": "green", "cmd": "ack_job_receipt"},
                ]
            }
        elif pjr and (time.time() - float(pjr.get("ts", 0.0)) > 90.0):
            self._eco.pending_job_receipt = None

        # Priority 0b: Unified End-of-Event Cash Receipt — waits 2.5s after returning to Free Roam so fuel & repair costs settle first!
        per = getattr(self._eco, "pending_event_receipt", None)
        ev_settled_ok = (
            self._eco.active_event is None
            and (time.time() - float(getattr(self._eco, "_last_event_end_ts", 0.0)) >= 2.5)
        )
        if park_prompt is None and per and ev_settled_ok and (time.time() - float(per.get("ts", 0.0)) <= 120.0):
            ev_net = float(per.get("net_total", 0.0))
            ev_sign = "+" if ev_net >= 0 else "-"
            park_prompt = {
                "zone_id": "__event_receipt__", "kind": "event",
                "title": per.get("title", "EVENT RECEIPT"),
                "lines": list(per.get("lines") or []),
                "total_line": {"label": f"Total Credited (+{int(per.get('xp', 0))} XP)", "amount": f"{ev_sign}{abs(ev_net):,.0f} €", "pos": ev_net >= 0},
                "info": per.get("subtitle", ""),
                "actions": [
                    {"label": "OK", "cls": "green", "cmd": "ack_event_receipt"},
                ]
            }
        elif per and (time.time() - float(per.get("ts", 0.0)) > 120.0):
            self._eco.pending_event_receipt = None

        sh_live = s.get("active_shift")
        if park_prompt is None and isinstance(sh_live, dict) and not job and not self._phone_visible:
            po = sh_live.get("pending_offer")
            if isinstance(po, dict):
                strk_p = min(25, int(sh_live.get("streak", 0)) * 5)
                strk_txt = f" · +{strk_p}%" if strk_p > 0 else ""
                po_tags = list(po.get("tags") or []) or [po.get("tier", "REGULAR")]
                pk_km = float(po.get("pickup_km") or 0.0)
                pk_txt = f"Pickup {pk_km:.1f} km · " if pk_km > 0.0 else ""
                park_prompt = {
                    "zone_id": "__shift_offer__", "kind": "shift",
                    "title": sh_live.get("name", "SHIFT").upper(),
                    "pay_badge": f"{po.get('payout', 0):,.0f} €",
                    "tags": po_tags,
                    "item_line": po.get("title", ""),
                    "route_line": f"{pk_txt}{po.get('route', '')} ({po.get('dist_km', 0)} km{strk_txt})",
                    "actions": [
                        {"label": "Accept", "cls": "green", "cmd": "shift_accept"},
                        {"label": "Decline", "cls": "amber", "cmd": "shift_decline"},
                        {"label": "End Shift", "cls": "red", "cmd": "shift_stop"},
                    ]
                }
            elif sh_live.get("no_jobs_msg"):
                park_prompt = {
                    "zone_id": "__shift_none__", "kind": "shift",
                    "title": f"{sh_live.get('name', 'SHIFT').upper()} · ON DUTY",
                    "info": "No other jobs available right now.",
                    "actions": [
                        {"label": "Wait", "cls": "cyan", "cmd": "shift_retry"},
                        {"label": "End Shift", "cls": "red", "cmd": "shift_stop"},
                    ]
                }

        rc = self._eco.pending_repair_choice
        if park_prompt is None and rc:
            if time.time() - float(rc.get("ts", 0.0)) <= 45.0:
                tag_str = (" · " + " · ".join(rc.get("tags") or [])) if rc.get("tags") else ""
                park_prompt = {
                    "zone_id": "__repair_choice__", "kind": "repair",
                    "title": f"REPAIR · {rc['cash_cost']:,.0f} €",
                    "lines": rc.get("lines") or [],
                    "info": f"{rc['car_name']}{tag_str} · Claim (-2 Rating) or Pay Cash?",
                    "actions": [
                        {"label": f"Full Cover (-{rc['deductible']:.0f}€)", "cls": "amber", "cmd": "repair_claim"},
                        {"label": f"Pay Cash (-{rc['cash_cost']:,.0f}€)", "cls": "green", "cmd": "repair_cash"},
                    ]
                }
            else:
                # Timed out -> default to Full Cover claim so repair is never left unpaid
                self._eco.resolve_repair_choice("claim")

        ppa = getattr(self._eco, "pending_payment_ack", None)
        if park_prompt is None and ppa and (time.time() - float(ppa.get("ts", 0.0)) <= 35.0):
            r_lines = [
                {"label": it["label"], "amount": (f"-{it['amount']:,.0f} €" if float(it.get("amount", 0)) > 0 else "")}
                for it in (ppa.get("items") or [])
            ]
            park_prompt = {
                "zone_id": "__payment__", "kind": "payment",
                "title": f"{ppa.get('title', 'PAYMENT RECEIPT')} · -{ppa['total']:,.0f} €",
                "lines": r_lines,
                "total_line": {"label": f"Balance: {ppa.get('balance', 0):,.0f} €", "amount": f"-{ppa['total']:,.0f} €"},
                "info": ppa.get("info", ""),
                "actions": [
                    {"label": "OK", "cls": "cyan", "cmd": "ack_payment"},
                ]
            }
        elif ppa and (time.time() - float(ppa.get("ts", 0.0)) > 35.0):
            self._eco.pending_payment_ack = None

        prc = self._eco.pending_race_claim
        if park_prompt is None and prc and (time.time() - float(prc.get("ts", 0.0)) <= 120.0):
            bp, cls_l = self._disp.get_race_base_purse(prc.get("car_id", ""), prc.get("kind", "circuit_race"))
            park_prompt = {
                "zone_id": "__race_claim__", "kind": "race",
                "title": f"{prc.get('name', 'RACE').upper()} FINISHED",
                "info": f"{cls_l} · Select your finishing tier to collect purse:",
                "actions": [
                    {"label": f"Top Half ({bp:,}€)", "cls": "cyan", "cmd": "race_top_half"},
                    {"label": f"Podium ({round(bp*1.75):,}€)", "cls": "amber", "cmd": "race_podium"},
                    {"label": f"Win P1 ({round(bp*2.6):,}€)", "cls": "green", "cmd": "race_win"},
                ]
            }
        cd = self._eco.last_crash_dispute
        if park_prompt is None and cd and (time.time() - cd["ts"] <= 25.0):
            if self._eco.get_dispute_cooldown_sec() == 0:
                pen_txt = f"Job penalty -{cd['penalty']:.0f} € · " if cd.get("penalty", 0) > 0 else ""
                park_prompt = {
                    "zone_id": "__crash_dispute__", "kind": "crash",
                    "title": f"IMPACT ({cd['dmg_pct']:.0f}% DMG)",
                    "info": f"{pen_txt}Ignore for solo crash. Hit by another driver?",
                    "actions": [
                        {"label": "Dispute Claim", "cls": "amber", "cmd": "claim_no_fault"},
                    ]
                }
            else:
                self._eco.last_crash_dispute = None
        elif cd and (time.time() - cd["ts"] > 25.0):
            self._eco.last_crash_dispute = None

        pt = self._eco.pending_tutorial
        if park_prompt is None and pt and not job:
            park_prompt = {
                "zone_id": "__tutorial__", "kind": "tutorial",
                "title": f"TIP · {pt['title']}",
                "info": pt["body"],
                "actions": [
                    {"label": "Got It", "cls": "green", "cmd": f"tut_ok:{pt['key']}"},
                    {"label": "Hide Tips", "cls": "", "cmd": f"tut_off:{pt['key']}"},
                ]
            }

        # Live Paintshop Price Preview — shown ONLY in the customization screen (NOT in the car list!)
        pw = getattr(self._eco, "paintshop_watcher", None)
        in_cs_now = bool(pw is not None and getattr(pw, "in_car_select", False))
        if not (pw is not None and getattr(pw, "in_paintshop", False) and not in_cs_now):
            self._preview_hidden = False
            self._showroom_confirm = None
        paintshop_preview = None
        if pw is not None and getattr(pw, "in_paintshop", False) and not in_cs_now:
            log_cat = match_catalog_car_from_shm(pw.last_car_seen) if getattr(pw, "last_car_seen", "") else None
            shm_cat = match_catalog_car_from_shm(tel.car_model) if (tel.connected and tel.car_model and tel.car_model != "Not Connected") else None
            live_cat = log_cat or shm_cat
            owned_live_pp = (
                next((c for c in s.get("owned_cars", []) if c["car_id"] == live_cat["id"]), None)
                if live_cat is not None else None
            )
            items_keyed_pp = list(getattr(pw, "pending", None).items()) if getattr(pw, "pending", None) else []
            rem_cnt_pp = int(getattr(pw, "removed_custom_count", 0) or 0)
            p_items = [{"label": str(lbl), "amount": round(float(amt), 2)} for _, (lbl, amt) in items_keyed_pp]
            opts_total = round(sum(it["amount"] for it in p_items), 2)
            if self._showroom_confirm and (live_cat is None or self._showroom_confirm.get("car_id") != live_cat["id"] or owned_live_pp is not None):
                self._showroom_confirm = None
            if owned_live_pp is None and live_cat is not None:
                # New / unowned showroom car -> always show Base Price (+ any Options) with Buy Cash / Finance right on card!
                base_p = int(live_cat.get("price", 0))
                tot_p = round(base_p + opts_total)
                down_p = round(tot_p * 0.25)
                paintshop_preview = {"items": p_items, "total": tot_p, "base_price": base_p, "options_total": opts_total, "is_new_car": True}
                if park_prompt is None:
                    sc = self._showroom_confirm
                    if sc and sc.get("car_id") == live_cat["id"]:
                        opts_c = int(sc.get("opts", opts_total))
                        tot_c = round(base_p + opts_c)
                        if sc.get("mode") == "fin":
                            down_c = round(tot_c * 0.25)
                            rem_c = max(0, tot_c - down_c)
                            fin_c = round(rem_c * 1.055)
                            fee_c = max(0, fin_c - rem_c)
                            park_prompt = {
                                "zone_id": f"__sr_confirm__|{live_cat['id']}|{opts_c}|fin", "kind": "payment",
                                "title": f"FINANCE {live_cat['name'].upper()}?",
                                "lines": [
                                    {"label": "Car Price", "amount": f"{tot_c:,.0f} €"},
                                    {"label": "Down Payment (25% now)", "amount": f"-{down_c:,.0f} €", "pos": True},
                                    {"label": "Remaining Principal", "amount": f"{rem_c:,.0f} €"},
                                    {"label": "Financing Fee (5.5%)", "amount": f"+{fee_c:,.0f} €"},
                                ],
                                "total_line": {"label": "Total Loan", "amount": f"{fin_c:,.0f} €"},
                                "info": "25% of every job, race & Time Attack payout auto-pays it off.",
                                "actions": [
                                    {"label": "Cancel", "cls": "", "cmd": "showroom_confirm_cancel"},
                                    {"label": f"Finance ({down_c:,.0f} €)", "cls": "cyan", "cmd": "showroom_confirm_exec", "disabled": float(s.get("balance", 0)) < down_c},
                                ],
                            }
                        else:
                            bal_after = round(float(s.get("balance", 0)) - tot_c)
                            park_prompt = {
                                "zone_id": f"__sr_confirm__|{live_cat['id']}|{opts_c}|cash", "kind": "payment",
                                "title": f"BUY {live_cat['name'].upper()}?",
                                "lines": [
                                    {"label": "Car Price", "amount": f"{tot_c:,.0f} €"},
                                ],
                                "total_line": {"label": "Balance After", "amount": f"{bal_after:,.0f} €", "pos": bal_after >= 0},
                                "info": "Pay cash now from your balance?",
                                "actions": [
                                    {"label": "Cancel", "cls": "", "cmd": "showroom_confirm_cancel"},
                                    {"label": f"Buy ({tot_c:,.0f} €)", "cls": "green", "cmd": "showroom_confirm_exec", "disabled": float(s.get("balance", 0)) < tot_c},
                                ],
                            }
                    elif self._preview_hidden:
                        park_prompt = {
                            "zone_id": "__paintshop_chip__", "kind": "payment",
                            "title": "CUSTOMIZATION",
                            "actions": [{"label": "Show Summary", "cls": "cyan", "cmd": "show_preview"}],
                        }
                    else:
                        lines_new = [{"label": f"{live_cat['name']} (Base)", "amount": f"{base_p:,.0f} €"}] + [
                            {"label": f"+ {it['label']}", "amount": f"{it['amount']:,.0f} €"} for it in p_items
                        ]
                        tot_lbl_new = "Total (Base + Options)" if p_items else "Default Setup Price"
                        park_prompt = {
                            "zone_id": f"{live_cat['id']}|{int(round(opts_total))}", "kind": "payment",
                            "title": f"NEW CAR · {live_cat['name']}",
                            "lines": lines_new,
                            "total_line": {"label": tot_lbl_new, "amount": f"{tot_p:,.0f} €"},
                            "info": f"Down Payment (25%): {down_p:,.0f} € · Buy directly or keep customizing.",
                            "actions": [
                                {"label": "BUY CASH", "cls": "green", "cmd": "showroom_buy_cash", "disabled": float(s.get("balance", 0)) < tot_p},
                                {"label": "FINANCE (25% DOWN)", "cls": "cyan", "cmd": "showroom_buy_fin", "disabled": float(s.get("balance", 0)) < down_p},
                                {"label": "Hide", "cls": "", "cmd": "ack_preview"},
                            ],
                        }
            elif owned_live_pp is not None or live_cat is not None:
                act_oc = owned_live_pp or (self._eco.get_active_owned_car(tel) if hasattr(self._eco, "get_active_owned_car") else None)
                is_free_setup = bool(act_oc is not None and not act_oc.get("initial_setup_done", True))
                car_disp = (live_cat["name"] if live_cat is not None else (act_oc.get("name") if act_oc else "CURRENT CAR"))
                # Price-difference billing for all categories EXCEPT exterior_paint (always full cost).
                diff_lines, diff_total, _ = compute_paintshop_diff_items(
                    items_keyed_pp,
                    (act_oc or {}).get("installed_part_costs") if act_oc else None,
                    rem_cnt_pp,
                )
                p_items_diff = [{"label": str(lbl), "amount": round(float(amt), 2)} for lbl, amt in diff_lines]
                p_total = 0.0 if is_free_setup else diff_total
                paintshop_preview = {"items": p_items_diff, "total": p_total, "free_setup": is_free_setup, "owned": True}
                if park_prompt is None:
                    if self._preview_hidden:
                        park_prompt = {
                            "zone_id": "__paintshop_chip__", "kind": "payment",
                            "title": "CUSTOMIZATION",
                            "tags": ["OWNED"],
                            "actions": [{"label": "Show Summary", "cls": "cyan", "cmd": "show_preview"}],
                        }
                    elif p_items_diff or is_free_setup and p_items:
                        if is_free_setup:
                            tot_lbl, tot_amt, tot_pos = "Pending Total (billed on Save)", "0 €", True
                            title_pp = f"{car_disp} · FREE SETUP"
                            lines_pp = [{"label": it["label"], "amount": f"{it['amount']:,.0f} € (incl.)"} for it in p_items]
                        elif p_total < 0:
                            tot_lbl, tot_amt, tot_pos = "Pending Refund (on Save)", f"+{abs(p_total):,.0f} €", True
                            title_pp = f"{car_disp} · +{abs(p_total):,.0f} € REFUND"
                            lines_pp = [{"label": it["label"], "amount": (f"+{abs(it['amount']):,.0f} €" if it["amount"] < 0 else (f"{it['amount']:,.0f} €" if it["amount"] > 0 else "0 €")), "pos": it["amount"] <= 0} for it in p_items_diff]
                        else:
                            tot_lbl, tot_amt, tot_pos = "Pending Total (billed on Save)", f"{p_total:,.0f} €", (p_total == 0)
                            title_pp = f"{car_disp} · {p_total:,.0f} €"
                            lines_pp = [{"label": it["label"], "amount": (f"+{abs(it['amount']):,.0f} €" if it["amount"] < 0 else (f"{it['amount']:,.0f} €" if it["amount"] > 0 else "0 €")), "pos": it["amount"] <= 0} for it in p_items_diff]
                        park_prompt = {
                            "zone_id": "__paintshop_preview__", "kind": "payment",
                            "title": title_pp,
                            "tags": ["OWNED"],
                            "lines": lines_pp,
                            "total_line": {"label": tot_lbl, "amount": tot_amt, "pos": tot_pos},
                            "info": "Price difference vs installed parts (paint is always full cost). Billed on Save.",
                            "actions": [{"label": "Hide", "cls": "", "cmd": "ack_preview"}],
                        }
                    else:
                        if is_free_setup and (not tel.connected or not tel.car_model or tel.car_model == "Not Connected"):
                            park_prompt = None
                        else:
                            park_prompt = {
                                "zone_id": "__paintshop_preview__", "kind": "payment",
                                "title": car_disp,
                                "tags": ["OWNED"],
                                "info": (
                                    "Initial factory setup is FREE (0 €) on your first Save."
                                    if is_free_setup
                                    else "Already in your garage · Changes are billed by price difference (paint is always full cost)."
                                ),
                                "actions": [{"label": "Hide", "cls": "", "cmd": "ack_preview"}],
                            }

        # Garage Damage Evaluation (when parked at a garage with damage > 0)
        damage_eval = None
        if not job and tel.connected and tel.speed_kmh < 5.0 and tel.session_type != 2 and self._eco.current_garage:
            cg_ev = self._eco.current_garage[0]
            uid = s.get("active_car_uid")
            act_oc = next((c for c in s.get("owned_cars", []) if c.get("uid") == uid), None)
            rental = s.get("active_rental")
            rep_cid = (act_oc["car_id"] if act_oc else (rental["car_id"] if rental else ""))
            at_owned = cg_ev["id"] in (s.get("owned_garages") or [])
            if rep_cid and float(getattr(tel, "total_damage", 0.0)) >= 0.005:
                damage_eval = self._eco.evaluate_damage_zones(tel.damage, rep_cid, at_owned, act_oc)
                if damage_eval and park_prompt is None and self._eco.dismissed_park_zone != f"__dmg_{cg_ev['id']}":
                    tag_str = " · ".join(damage_eval["tags"]) if damage_eval["tags"] else "Standard Rate"
                    park_prompt = {
                        "zone_id": f"__dmg_{cg_ev['id']}", "kind": "repair",
                        "title": f"DAMAGE EVALUATION · {damage_eval['total_pct']:.0f}%",
                        "lines": [{"label": f"{z['name']} ({z['pct']:.0f}%)", "amount": f"{z['cost']:,.0f} €" if z["cost"] > 0 else "incl."} for z in damage_eval["zones"]],
                        "total_line": {"label": tag_str, "amount": f"{damage_eval['final_cost']:,.0f} €"},
                        "info": f"{cg_ev['name']} · Repair inside AC EVO garage to apply.",
                        "actions": [{"label": "Dismiss", "cls": "", "cmd": "ack_preview"}],
                    }

        # Never show Hotel / Restaurant / Tankstelle popups while on an active mission!
        if park_prompt is None and not job and tel.connected and tel.speed_kmh < 5.0 and tel.session_type != 2:
            cz = self._eco.current_zone[0] if self._eco.current_zone else None
            if cz and self._eco.dismissed_park_zone != cz["id"]:
                zt = cz["type"]
                bal_now = float(s.get("balance", 0.0))
                if zt == "Hotel":
                    p_nap = int(round(float(self._eco.bal("price_hotel_nap") or 45)))
                    p_rm = int(round(float(self._eco.bal("price_hotel_room") or 120)))
                    p_st = int(round(float(self._eco.bal("price_hotel_suite") or 280)))
                    park_prompt = {
                        "zone_id": cz["id"], "kind": "hotel",
                        "title": f"HOTEL: {cz['name']}",
                        "lines": [
                            {"label": "Power Nap (+45% Energy)", "amount": f"{p_nap} €", "cmd": "sleep_hotel_nap", "cls": "amber", "disabled": bal_now < p_nap},
                            {"label": "Standard Room (100% Energy, +30% Food)", "amount": f"{p_rm} €", "cmd": "sleep_hotel_std", "cls": "green", "disabled": bal_now < p_rm},
                            {"label": "Suite (100% Energy, +30% Food, +15m Boost)", "amount": f"{p_st} €", "cmd": "sleep_hotel_suite", "cls": "cyan", "disabled": bal_now < p_st},
                        ],
                        "actions": []
                    }
                elif zt == "Restaurant":
                    p_esp = int(round(float(self._eco.bal("price_espresso") or 6)))
                    p_snk = int(round(float(self._eco.bal("price_snack") or 12)))
                    p_ml = int(round(float(self._eco.bal("price_meal") or 35)))
                    park_prompt = {
                        "zone_id": cz["id"], "kind": "restaurant",
                        "title": f"RESTAURANT: {cz['name']}",
                        "lines": [
                            {"label": "Espresso (+18% Energy)", "amount": f"{p_esp} €", "cmd": "eat_espresso", "cls": "cyan", "disabled": bal_now < p_esp},
                            {"label": "Road Snacks (+25% Nutrition)", "amount": f"{p_snk} €", "cmd": "eat_snack", "cls": "amber", "disabled": bal_now < p_snk},
                            {"label": "Hot Meal (+80% Nutrition, +15m Boost)", "amount": f"{p_ml} €", "cmd": "eat_meal", "cls": "green", "disabled": bal_now < p_ml},
                        ],
                        "actions": []
                    }
                elif zt == "Gas Station":
                    rate = float(self._eco.bal("fuel_price_per_liter") or 1.85)
                    p_en = int(round(float(self._eco.bal("price_energy_drink") or 8)))
                    p_snk = int(round(float(self._eco.bal("price_snack") or 12)))
                    missing_l = max(0.0, tel.max_fuel - tel.fuel)
                    est_cost = round(missing_l * rate)
                    fuel_line = (
                        {"label": f"Pump Fuel (~{missing_l:.0f} L @ {rate:.2f} €/L, auto-billed)", "amount": f"~{est_cost} €"}
                        if missing_l >= 1.5 else {"label": f"Tank Full ({tel.fuel:.1f}/{tel.max_fuel:.0f} L)", "amount": "0 €"}
                    )
                    park_prompt = {
                        "zone_id": cz["id"], "kind": "gas",
                        "title": f"FUEL STATION: {cz['name']}",
                        "lines": [
                            fuel_line,
                            {"label": "Energy Drink (+22% Energy)", "amount": f"{p_en} €", "cmd": "eat_energy", "cls": "cyan", "disabled": bal_now < p_en},
                            {"label": "Road Snacks (+25% Nutrition)", "amount": f"{p_snk} €", "cmd": "eat_snack", "cls": "green", "disabled": bal_now < p_snk},
                        ],
                        "actions": []
                    }

        self._eco.sync_map_open_from_telemetry(tel)
        map_open = self._eco.is_map_open()
        if map_open and tel.connected and not tel.is_paused and tel.graphics_status == 2 and (tel.speed_kmh >= 2.0 or getattr(tel, "gas", 0.0) > 0.12):
            self._eco.paintshop_watcher.map_open = False
            map_open = False
        pw_nav = getattr(self._eco, "paintshop_watcher", None)
        in_garage_ui = self._eco.is_in_garage_ui(tel)
        leaderboard_open = bool(pw_nav and getattr(pw_nav, "leaderboard_open", False))
        in_car_select = bool(pw_nav and getattr(pw_nav, "in_car_select", False))
        if tel.connected and not tel.is_paused and tel.graphics_status == 2 and tel.speed_kmh >= 3.0:
            leaderboard_open = False
            in_car_select = False
            if pw_nav:
                pw_nav.leaderboard_open = False
                pw_nav.in_car_select = False
        in_active_event = bool(self._eco.active_event is not None or (tel.connected and tel.session_type == 2))
        on_eifel = self._eco.is_on_eifel_map(tel)
        driving_ok = bool(
            tel.connected and not tel.is_paused and tel.graphics_status == 2
            and not map_open and not in_garage_ui and not leaderboard_open and not in_car_select
        )
        if not self._eco.is_awake:
            self._sync_hud_windows_for_awake()
        else:
            if self._dream_hud_hidden:
                self._sync_hud_windows_for_awake()
            sb_ts = float(getattr(self._eco, "sleep_blackout_ts", 0.0))
            if sb_ts > 0.0 and sb_ts != self._last_sleep_blackout_ts:
                self._last_sleep_blackout_ts = sb_ts
                self.trigger_sleep_blackout()

        # Defer ALL dialog popups during active Races / Sprints / Time Attacks until back in Free Roam!
        if in_active_event:
            now_df = time.time()
            for attr in ("pending_job_receipt", "pending_event_receipt", "pending_payment_ack", "pending_repair_choice", "pending_race_claim"):
                d_obj = getattr(self._eco, attr, None)
                if isinstance(d_obj, dict):
                    d_obj["ts"] = now_df
            park_prompt = None
        # Keep the live Paintshop/Garage customization card (and its collapsed restore chip) visible even while AC EVO pauses telemetry inside the garage UI!
        is_paintshop_card = bool(park_prompt and (
            park_prompt.get("zone_id") in ("__paintshop_preview__", "__paintshop_chip__")
            or (pw_nav and getattr(pw_nav, "in_paintshop", False) and (paintshop_preview is not None))
        ))
        if map_open or leaderboard_open or (tel.is_paused and not is_paintshop_card) or not self._eco.is_awake:
            park_prompt = None
        if self._pills_win and self._visible and self._pills_visible and self._eco.is_awake:
            # Pills stay 100% transparent & click-through; clickable buttons live in dedicated popup_win!
            self._init_pills_bar_size(has_banner)
        if not park_prompt or not self._visible or not self._pills_visible or not self._eco.is_awake:
            self._hide_popup()
        elif self._popup_win:
            # Show & push directly from Python so hidden WebView2 timer throttling can NEVER block HUD job cards/popups!
            now_w = time.time()
            pp_tot = (park_prompt.get("total_line") or {}).get("amount", "")
            pp_tags = ",".join(park_prompt.get("tags") or [])
            pp_sig = f"{park_prompt.get('zone_id')}|{park_prompt.get('title')}|{pp_tags}|{park_prompt.get('route_line','')}|{len(park_prompt.get('lines') or [])}|{pp_tot}|{int(self._preview_hidden)}"
            sig_changed = (pp_sig != getattr(self, "_last_popup_sig", ""))
            if sig_changed:
                self._last_popup_sig = pp_sig
                self._popup_push_count = 0
                self._last_popup_h = 0
            unacked = (getattr(self, "_popup_ack_sig", "") != pp_sig and getattr(self, "_popup_push_count", 0) < 6)
            need_push = (not self._popup_visible) or sig_changed or unacked
            if need_push and (now_w - float(getattr(self, "_last_popup_wake_ts", 0.0)) >= 0.40) and not getattr(self, "_popup_eval_busy", False):
                self._last_popup_wake_ts = now_w
                self._popup_push_count = getattr(self, "_popup_push_count", 0) + 1
                self._popup_eval_busy = True
                if not self._popup_visible:
                    self.fit_popup_size(self._last_popup_w or 360, self._last_popup_h or 110, True, from_js=False)
                pw_ref = self._popup_win
                pp_js = json.dumps(park_prompt, ensure_ascii=False)
                def _push_pp():
                    try:
                        pw_ref.evaluate_js(f"if(typeof renderParkPopups==='function')renderParkPopups({pp_js});")
                    except Exception:
                        pass
                    finally:
                        self._popup_eval_busy = False
                threading.Thread(target=_push_pp, daemon=True).start()

        job_out = None
        if job:
            job_out = job.copy()
            el = max(0.0, time.time() - (job.get("pickup_ts") or time.time())) if job.get("stage") == "dropoff" else 0.0
            rem = max(0, int(job["time_limit"] - el)) if job.get("stage") == "dropoff" else job["time_limit"]
            job_out["elapsed_mmss"] = format_mmss(el)
            job_out["rem_mmss"] = format_mmss(rem)
            job_out["limit_mmss"] = format_mmss(job["time_limit"])
            h_sec = float(job.get("hold_sec", 0.0))
            h_kind = job.get("hold_kind", "")
            job_out["hold_pct"] = min(100.0, round((h_sec / STOP_HOLD_SECONDS) * 100.0, 1)) if h_sec > 0.0 else 0.0
            job_out["hold_rem_sec"] = max(0, int(math.ceil(STOP_HOLD_SECONDS - h_sec))) if h_sec > 0.0 else 0
            job_out["hold_label"] = (
                f"{_hold_action_text(job, h_kind or job.get('stage', 'pickup'))} · {job_out['hold_rem_sec']}s"
                if h_sec > 0.0 else ""
            )

        def build_car_variants(c: dict) -> list:
            vlist = get_car_variants(c["id"])
            out = []
            for vi, v in enumerate(vlist):
                v_mult = float(v.get("mult", 1.0))
                trims_out = []
                for ti, t in enumerate(v.get("trims") or [{"name": "Standard", "mult": 1.0}]):
                    t_mult = float(t.get("mult", 1.0))
                    t_price = int(round((c["price"] * v_mult * t_mult) / 100.0) * 100)
                    trims_out.append({
                        "idx": ti,
                        "name": t["name"],
                        "price": t_price,
                        "seats": c["seats"],
                    })
                out.append({
                    "idx": vi,
                    "name": v["name"],
                    "mult": v_mult,
                    "trims": trims_out,
                })
            return out

        dealer_out = [{
            "id": u["uid"],
            "name": f"[USED {u['mileage_km']//1000}k km · -{u['discount_pct']}%] {u['name']}",
            "price": u["used_price"],
            "rent": CAR_BY_ID.get(u["car_id"], {}).get("rent", 20),
            "cargo": u["cargo"], "seats": u["seats"], "legal": True, "new": False, "is_used": True,
            "variants": [{
                "idx": 0,
                "name": u.get("variant_name", "Standard"),
                "mult": 1.0,
                "trims": [{"idx": 0, "name": u["trim_name"], "price": u["used_price"], "seats": u["seats"]}]
            }],
            "trims": [{"idx": 0, "name": format_variant_trim(u.get("variant_name", "Standard"), u["trim_name"]), "price": u["used_price"], "seats": u["seats"]}]
        } for u in self._eco.used_cars] + [{
            "id": c["id"], "name": c["name"], "price": c["price"], "rent": c["rent"],
            "cargo": c["cargo"], "seats": c["seats"], "legal": c["legal"], "new": c["new"], "is_used": False,
            "variants": build_car_variants(c),
            "trims": build_car_variants(c)[0]["trims"],
        } for c in CAR_CATALOG]

        owned_out = []
        for oc in s["owned_cars"]:
            eff = self._eco.get_owned_car_effective_specs(oc)
            g_name = next((g["name"] for g in self._eco.garages if g["id"] == oc["garage_id"]), oc["garage_id"])
            oil_h = round(max(0.0, 100.0 - float(eff["wear_pct"])), 1)
            owned_out.append({
                "uid": oc["uid"], "name": eff["short_name"],
                "variant_name": eff.get("variant_name", "Standard"), "trim_name": eff["trim_name"],
                "paint_color": eff["paint_color"], "mech_preset": eff["mech_preset"],
                "workshop_spend": eff["workshop_spend"], "workshop_history": eff["workshop_history"],
                "mods": eff["mods"], "custom_parts_count": int(oc.get("custom_parts_count", 0)), "resale": eff["resale"],
                "odometer_km": eff["odometer_km"], "wear_pct": eff["wear_pct"],
                "oil_health_pct": oil_h, "service_cost": self._eco.calc_service_cost(oc["car_id"]),
                "damage_pct": eff["damage_pct"],
                "garage_name": g_name[:14],
                "state": "ACT" if oc["uid"] == s["active_car_uid"] and not rental else "Park"
            })

        garages_out = []
        for g in self._eco.garages:
            owned = g["id"] in s["owned_garages"]
            used = sum(1 for c in s["owned_cars"] if c["garage_id"] == g["id"])
            garages_out.append({
                "id": g["id"], "name": g["name"], "slots": g["slots"], "price": g["price"],
                "state": f"OWN({used}/{g['slots']})" if owned else ("PIT" if g.get("trackside") else "SALE")
            })

        visited_set = set(s.get("visited_pois", []))
        pois_out = [{
            "id": g["id"], "name": g["name"], "type": "Garage", "town": g.get("town", "Eifel"),
            "from_me": self._dist_km(g["x"], g["z"]), "x": g["x"], "z": g["z"],
            "visited": g["id"] in visited_set,
        } for g in self._eco.garages] + [{
            "id": z["id"], "name": z["name"], "type": z["type"], "town": z.get("town", "Eifel"),
            "from_me": self._dist_km(z["x"], z["z"]), "x": z["x"], "z": z["z"],
            "visited": z["id"] in visited_set,
        } for z in self._eco.zones]
        discovery_info = {
            "visited": len(visited_set),
            "total": len(pois_out),
            "pct": round(min(100.0, (len(visited_set) / max(1, len(pois_out))) * 100.0), 1),
        }

        laps_txt = "SEASON PASS" if s.get("tf_season_pass") else f"{s.get('tf_laps', 0)} Laps"
        # Overall BTG Best across ALL cars & laps (Free Roam TF, Ring Taxi, Ring Coach, Car Collection)
        btg_candidates = []
        for cid_k, sec_v in (s.get("tf_records") or {}).items():
            if isinstance(sec_v, (int, float)) and sec_v > 0:
                btg_candidates.append((float(sec_v), cid_k))
        for cid_k, rec_v in (s.get("car_collection") or {}).items():
            bs = (rec_v or {}).get("best_btg")
            if isinstance(bs, (int, float)) and bs > 0:
                btg_candidates.append((float(bs), cid_k))
        if btg_candidates:
            best_s, best_cid = min(btg_candidates, key=lambda x: x[0])
            c_short = CAR_BY_ID.get(best_cid, {}).get("name", "")
            t_fmt = f"{int(best_s // 60)}:{best_s % 60:05.2f}"
            btg_best = f"{t_fmt} ({c_short})" if c_short else t_fmt
        else:
            btg_best = "--:--.--"

        sf_info = self._eco.get_sf_info()
        act_uid = s.get("active_car_uid")
        ins_cars = []
        for oc in s.get("owned_cars", []):
            ci = self._eco.get_car_insurance(oc)
            spec_c = CAR_BY_ID.get(oc["car_id"], {"name": oc["car_id"], "price": 25000, "legal": True})
            ins_cars.append({
                "uid": oc["uid"],
                "car_id": oc["car_id"],
                "name": spec_c["name"],
                "is_active": oc["uid"] == act_uid,
                "tier": ci["tier"],
                "label": ci["label"],
                "short_label": ci["short_label"],
                "active": ci["active"],
                "road_valid": ci["road_valid"],
                "track_exempt": ci["track_exempt"],
                "remaining_km": ci["remaining_km"],
                "used_km": ci["used_km"],
                "total_km": ci["total_km"],
                "pct": ci["pct"],
                "used_pct": ci["used_pct"],
                "auto_renew": ci["auto_renew"],
                "liab_price": self._eco.calc_car_ins_quote(oc["car_id"], "liability"),
                "vk_price": self._eco.calc_car_ins_quote(oc["car_id"], "vollkasko"),
                "upg_vk_price": self._eco.calc_upgrade_full_cover_quote(oc),
            })
        ins_cars.sort(key=lambda r: (1 if r["is_active"] else 0, 1 if r["active"] else 0, r["name"]), reverse=True)
        road_ins_cars = [c for c in ins_cars if not c["track_exempt"]]
        act_oc_i = next((c for c in s.get("owned_cars", []) if c["uid"] == act_uid), None) if not s.get("active_rental") else None
        act_ci = self._eco.get_car_insurance(act_oc_i)
        ins_info = {
            "sf": sf_info,
            "cars": ins_cars,
            "all_auto_renew": bool(road_ins_cars and all(c["auto_renew"] for c in road_ins_cars)),
            "has_vollkasko": self._eco.has_any_vollkasko(),
            "active": act_ci["active"],
            "tier": act_ci["label"],
            "remaining_km": act_ci["remaining_km"],
            "total_km": act_ci["total_km"],
            "pct": act_ci["pct"],
            "free_tow": act_ci["free_tow"],
        }
        ins_text = (
            "Track Exempt (Sponsor Cover)" if act_ci["track_exempt"]
            else (
                f"{act_ci['short_label']} ({act_ci['remaining_km']:.0f} km · {sf_info['sf_label']})"
                if act_ci["active"] else f"EXPIRED — Renew Liability ({sf_info['sf_label']})"
            )
        )

        km_tot = s.get("stats", {}).get("km_driven", 0.0)
        credit_limit = self._eco.get_loan_credit_limit()
        total_debt = self._eco.get_total_debt()
        loans_list = [{
            "id": ln["id"], "label": ln["label"],
            "remaining": round(float(ln["remaining"]), 2),
            "original": round(float(ln.get("original", ln["remaining"])), 2)
        } for ln in s.get("loans", [])]
        loans_info = {
            "total_debt": total_debt,
            "credit_limit": credit_limit,
            "avail_credit": max(0.0, round(credit_limit - total_debt, 2)),
            "loans": loans_list
        }
        loans_text = " | ".join([f"{l['label']}: {l['remaining']:,.0f} EUR" for l in loans_list]) or f"Odometer: {km_tot:.1f} km"

        zone_lbl = f"Nearest: {self._eco.nearest_poi[0]} ({self._eco.nearest_poi[1]:.0f}m)"
        if self._eco.current_garage:
            zone_lbl = f"Garage: {self._eco.current_garage[0]['name']}"
        elif self._eco.current_zone:
            zone_lbl = f"{self._eco.current_zone[0]['type']}: {self._eco.current_zone[0]['name']}"

        # Structured Eifel Pit context (parked venue, nearest Food/Hotel/Garage/Gas, fuel %, boost)
        cg_cur = self._eco.current_garage[0] if self._eco.current_garage else None
        cz_cur = self._eco.current_zone[0] if self._eco.current_zone else None
        is_parked = bool(tel.connected and tel.speed_kmh <= 5.0)
        at_food = bool(is_parked and cz_cur and cz_cur["type"] in ("Restaurant", "Gas Station"))
        at_hotel = bool(is_parked and cz_cur and cz_cur["type"] == "Hotel")
        at_owned_garage = bool(is_parked and cg_cur and cg_cur["id"] in s["owned_garages"])
        at_gas = bool(is_parked and cz_cur and cz_cur["type"] == "Gas Station")

        def _nearest_of(types_set, owned_only=False):
            cands = []
            if "Garage" in types_set:
                for g in self._eco.garages:
                    if owned_only and g["id"] not in s["owned_garages"]:
                        continue
                    cands.append((self._dist_km(g["x"], g["z"]), g["name"]))
            for z in self._eco.zones:
                if z["type"] in types_set:
                    cands.append((self._dist_km(z["x"], z["z"]), z["name"]))
            if not cands:
                return None
            cands.sort(key=lambda x: x[0])
            return {"name": cands[0][1], "dist_km": cands[0][0]}

        boost_sec = max(0.0, self._eco.energy_boost_until - time.time())
        fuel_pct = round(min(100.0, max(0.0, (tel.fuel / max(1.0, tel.max_fuel)) * 100.0)), 1)
        pit_info = {
            "parked": is_parked,
            "zone_lbl": zone_lbl,
            "at_food": at_food,
            "at_food_name": cz_cur["name"] if at_food else "",
            "at_hotel": at_hotel,
            "at_hotel_name": cz_cur["name"] if at_hotel else "",
            "at_owned_garage": at_owned_garage,
            "at_owned_garage_name": cg_cur["name"] if at_owned_garage else "",
            "at_gas": at_gas,
            "at_gas_name": cz_cur["name"] if at_gas else "",
            "nearest_food": _nearest_of({"Restaurant", "Gas Station"}),
            "nearest_hotel": _nearest_of({"Hotel"}),
            "nearest_owned_garage": _nearest_of({"Garage"}, owned_only=True),
            "nearest_gas": _nearest_of({"Gas Station"}),
            "boost_min": int(math.ceil(boost_sec / 60.0)) if boost_sec > 5.0 else 0,
            "fuel_l": round(tel.fuel, 1),
            "max_fuel_l": round(tel.max_fuel, 0),
            "fuel_pct": fuel_pct,
            "fill_cost": round(max(0.0, tel.max_fuel - tel.fuel) * 1.85),
        }

        # Build structured AC EVO Active Mission Card payload (None in Free Roam!)
        # time_pct grows 0% -> 100% as time elapses; dist_pct grows 0% -> 100% as distance completes
        hud_mission = None
        ev_live = self._eco.active_event
        if ev_live:
            ek = ev_live.get("kind", "time_attack")
            lights_out = bool(ev_live.get("lights_out", ek == "circuit_race"))
            ev_start = ev_live.get("start_ts")
            el_ev = max(0.0, time.time() - float(ev_start)) if (lights_out and ev_start is not None) else 0.0
            ev_dmg = round(min(100.0, float(ev_live.get("race_damage", 0.0)) * 100.0), 1)
            if ek == "time_attack":
                refs = ev_live.get("lb_refs") or {}
                wr_s = min((float(v["sec"]) for v in refs.values() if float(v.get("sec", 0)) > 5.0), default=0.0)
                tt_match = next((t for t in TIME_TRIAL_ROUTES if t["id"] == ev_live.get("tt_id")), None)
                # Pace bar targets realistic GOLD (111% WR) matching medal threshold & TA live chip!
                gold_s = round(wr_s * 1.11, 1) if wr_s > 0 else (float(tt_match["gold_sec"]) * 1.25 if tt_match else 0.0)
                tier_txt = f"GOLD {format_mmss(gold_s)}" if gold_s > 0 else "TIME ATTACK"

                # Live stage distance progress (moves immediately from meter 1!)
                driven_ta = float(ev_live.get("ta_driven_km", 0.0))
                d_pct_ta = 0.0
                d_lbl_ta = f"{ev_live.get('lb_entries', 0)} entries" if ev_live.get("lb_entries") else ""
                if tt_match and tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                    dkm_ta = ROAD_ROUTER.route_km(tel.coords[0], tel.coords[2], float(tt_match["ex"]), float(tt_match["ez"]), dist_mult)
                    d_lbl_ta = f"{dkm_ta:.1f} km"
                    if lights_out:
                        start_ta = max(0.5, float(ev_live.get("ta_start_km") or dkm_ta))
                        rem_f = max(0.0, 1.0 - (dkm_ta / start_ta))
                        if driven_ta > 0.01:
                            drv_f = driven_ta / (driven_ta + max(0.05, dkm_ta))
                            d_pct_ta = round(max(0.0, min(100.0, max(rem_f, drv_f) * 100.0)), 1)
                        else:
                            d_pct_ta = round(max(0.0, min(100.0, rem_f * 100.0)), 1)
                elif lights_out and driven_ta > 0.01:
                    ms_c = int(ev_live.get("microsectors", 0))
                    est_km = max(1.0, (ms_c * 10.0) / 1000.0) if ms_c > 20 else max(2.0, (gold_s / 3600.0) * 105.0 if gold_s > 0 else 4.0)
                    d_pct_ta = round(min(99.0, (driven_ta / est_km) * 100.0), 1)
                    d_lbl_ta = f"{max(0.0, est_km - driven_ta):.1f} km"

                hud_mission = {
                    "title": "TIME ATTACK",
                    "tier": tier_txt if lights_out else "LIGHTS...",
                    "tier_color": "#F59E0B",
                    "subject": ev_live.get("name", "Time Attack"),
                    "route": ev_live.get("car_name", "Active Car"),
                    "stage": "TIMED" if lights_out else "READY",
                    "has_pace_bar": bool(lights_out and gold_s > 0),
                    "time_label": (f"{format_mmss(el_ev)}" + (f" / {format_mmss(gold_s)}" if gold_s > 0 else "")) if lights_out else (f"Target {format_mmss(gold_s)}" if gold_s > 0 else "WAIT FOR LIGHTS"),
                    "time_pct": min(100.0, round((el_ev / gold_s) * 100.0, 1)) if (lights_out and gold_s > 0) else 0.0,
                    "dist_label": d_lbl_ta,
                    "dist_pct": d_pct_ta,
                    "cond_label": "CAR",
                    "cond_pct": max(0.0, round(100.0 - ev_dmg, 1)),
                    "cond_regen": False,
                }
            else:
                sr_match = next((r for r in EIFEL_SPRINT_ROUTES if r["id"] == ev_live.get("sr_id")), None) if ek == "sprint" else None
                d_lbl_sr = ""
                d_pct_sr = 0.0
                if sr_match and tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                    dkm_sr = ROAD_ROUTER.route_km(tel.coords[0], tel.coords[2], float(sr_match["ex"]), float(sr_match["ez"]), dist_mult)
                    d_lbl_sr = f"{dkm_sr:.1f} km"
                    if lights_out:
                        start_sr = max(0.5, float(ev_live.get("ta_start_km") or dkm_sr))
                        driven_sr = float(ev_live.get("ta_driven_km", 0.0))
                        rem_f = max(0.0, 1.0 - (dkm_sr / start_sr))
                        drv_f = driven_sr / (driven_sr + max(0.05, dkm_sr)) if driven_sr > 0.01 else 0.0
                        d_pct_sr = round(max(0.0, min(100.0, max(rem_f, drv_f) * 100.0)), 1)
                hud_mission = {
                    "title": "EIFEL SPRINT" if ek == "sprint" else "CIRCUIT RACE",
                    "tier": "LIVE" if lights_out else "LIGHTS...",
                    "tier_color": "#E60012",
                    "subject": ev_live.get("name", "Race"),
                    "route": ev_live.get("car_name", "Active Car"),
                    "stage": "ACTIVE" if lights_out else "READY",
                    "has_pace_bar": bool(ek == "sprint" and sr_match and lights_out),
                    "time_label": format_mmss(el_ev) if lights_out else "WAIT FOR LIGHTS",
                    "time_pct": 0.0,
                    "dist_label": d_lbl_sr,
                    "dist_pct": d_pct_sr,
                    "cond_label": "CAR",
                    "cond_pct": max(0.0, round(100.0 - ev_dmg, 1)),
                    "cond_regen": False,
                }
        elif dr:
            hud_mission = {
                "title": "DAILY RACE",
                "tier": "RACE",
                "tier_color": "#E60012",
                "subject": dr["name"],
                "route": "Log finish in Daily Races app",
                "stage": "ACTIVE",
                "has_pace_bar": False,
                "time_label": "CIRCUIT",
                "time_pct": 0.0,
                "dist_label": "",
                "dist_pct": 0.0,
                "cond_label": "CAR",
                "cond_pct": max(0.0, round(100.0 - active_dmg, 1)),
                "cond_regen": False,
            }
        elif btg:
            el_btg = max(0.0, time.time() - btg["start_ts"])
            drv_btg = float(btg.get("lap_driven_km", 0.0))
            rem_btg = max(0.0, 20.8 - drv_btg)
            tf_recs = s.get("tf_records") or {}
            cur_cid_btg = (btg.get("car_id") or (veh["car_id"] if veh else "") or "")
            pb_sec = float(tf_recs.get(cur_cid_btg) or 0.0)
            if pb_sec <= 0.0:
                pb_sec = min((float(v) for v in tf_recs.values() if isinstance(v, (int, float)) and v > 0.0), default=0.0)
            if pb_sec > 0.0:
                exp_sec = pb_sec * (drv_btg / 20.8)
                if drv_btg >= 0.2:
                    delta_s = el_btg - exp_sec
                    d_sign = "+" if delta_s >= 0 else "-"
                    t_lbl = f"{format_mmss(el_btg)} · {d_sign}{format_mmss(abs(delta_s))}"
                else:
                    t_lbl = f"{format_mmss(el_btg)} · PB {format_mmss(pb_sec)}"
                t_pct = min(100.0, round((el_btg / pb_sec) * 100.0, 1))
                tier_lbl = "VS PB"
            else:
                t_lbl = f"{format_mmss(el_btg)} · NO PB"
                t_pct = min(100.0, round((el_btg / 600.0) * 100.0, 1))
                tier_lbl = "BTG LAP"
            hud_mission = {
                "title": "NORDSCHLEIFE",
                "tier": tier_lbl,
                "tier_color": "#38BDF8",
                "subject": veh["name"] if veh else "Touristenfahrten",
                "route": "Finish at Audi Gantry",
                "stage": "ON RING",
                "has_pace_bar": True,
                "time_label": t_lbl,
                "time_pct": t_pct,
                "dist_label": f"{rem_btg:.1f} km",
                "dist_pct": max(0.0, min(100.0, round((drv_btg / 20.8) * 100.0, 1))),
                "cond_label": "CAR",
                "cond_pct": max(0.0, round(100.0 - active_dmg, 1)),
                "cond_regen": False,
            }
        elif job:
            k = job.get("kind", "taxi")
            urg_k = job.get("urgency", "regular")
            urg_l = job.get("urgency_label", "REGULAR")
            st = job.get("stage", "pickup")
            is_loading = bool(st == "pickup" and job.get("hold_kind") == "pickup" and job.get("hold_start_ts"))
            is_unloading = bool(st == "dropoff" and job.get("hold_kind") == "dropoff" and job.get("hold_start_ts"))
            if st == "dropoff":
                if is_unloading and job.get("frozen_elapsed") is not None:
                    el_j = float(job["frozen_elapsed"])
                else:
                    el_j = max(0.0, time.time() - (job.get("pickup_ts") or time.time()))
            else:
                el_j = 0.0
            lim_j = max(1.0, float(job["time_limit"]))
            rem_j = max(0.0, lim_j - el_j) if st == "dropoff" else lim_j
            tx_j = float(job["origin_x"]) if st == "pickup" else float(job["dest_x"])
            tz_j = float(job["origin_z"]) if st == "pickup" else float(job["dest_z"])
            dkm_j = ROAD_ROUTER.route_km(tel.coords[0], tel.coords[2], tx_j, tz_j, dist_mult)
            # Live compass direction arrow relative to car nose (0 deg = straight ahead, +90 = right, -90 = left)
            nav_angle = None
            nav_dist = ""
            if tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                straight_m = math.hypot(tx_j - tel.coords[0], tz_j - tel.coords[2])
                nav_dist = f"{int(round(straight_m))} m" if straight_m < 1000.0 else f"{dkm_j:.1f} km"
                h_xz = getattr(tel, "heading_xz", None) or getattr(self._eco, "_move_heading", None)
                if h_xz is not None and straight_m > 5.0:
                    dx_n, dz_n = tx_j - tel.coords[0], tz_j - tel.coords[2]
                    hx_n, hz_n = float(h_xz[0]), float(h_xz[1])
                    nav_angle = round(math.degrees(math.atan2(hx_n * dz_n - hz_n * dx_n, hx_n * dx_n + hz_n * dz_n)), 1)

            tier_colors = {
                "regular": "#38BDF8",
                "chauffeur": "#A78BFA",
                "daredevil": "#F97316",
                "hurry": "#F59E0B",
                "fragile": "#FB923C",
                "express": "#F59E0B",
                "sightseeing": "#10B981",
                "hotlap": "#F59E0B",
            }
            tc = tier_colors.get(urg_k, "#38BDF8")

            m_subj_sub = ""
            if k == "taxi":
                m_title = "TAXI"
                m_subj = job.get("item_name") or "Passenger Shuttle"
                m_route = f"Pickup: {job['origin_name']}" if st == "pickup" else job["dest_name"]
                if urg_k == "daredevil":
                    c_lbl = "ADRENALINE"
                    c_pct = round(float(job.get("adrenaline", 25.0)), 1)
                    c_reg = bool(st == "dropoff" and job.get("adrenaline_surging", False))
                elif urg_k == "hurry":
                    c_lbl = "CAR"
                    c_pct = max(0.0, round(100.0 - active_dmg, 1))
                    c_reg = False
                else:
                    c_lbl = "COMFORT"
                    c_pct = round(float(job.get("comfort", 100.0)), 1)
                    c_reg = bool(st == "dropoff" and float(job.get("clean_drive_sec", 0.0)) >= 15.0 and c_pct < 100.0)
            elif k == "freight":
                m_title = "CARGO"
                m_subj = job.get("item_name") or "Cargo Delivery"
                m_route = f"Load: {job['origin_name']}" if st == "pickup" else job["dest_name"]
                c_lbl = "CARGO"
                c_pct = round(float(job.get("comfort", 100.0)), 1)
                c_reg = False
            elif k == "car_delivery":
                is_trk_d = bool(job.get("is_track_delivery"))
                m_title = "PIT DELIVERY" if is_trk_d else "CAR DELIVERY"
                vt_m = format_variant_trim(job.get("delivery_variant", ""), job.get("delivery_trim", ""))
                m_subj = job.get("delivery_car_name") or "Customer Car"
                m_subj_sub = vt_m if (job.get("delivery_variant") or job.get("delivery_trim")) else ""
                if st == "pickup":
                    m_route = f"Swap @ {job['origin_name']}"
                elif is_trk_d:
                    m_route = f"{job.get('track_route_label') or 'Forward Lap'} → {job['dest_name']}"
                else:
                    m_route = job["dest_name"]
                c_lbl = "CAR" if st != "pickup" else None
                c_pct = round(float(job.get("car_condition", 100.0)), 1)
                c_reg = False
            elif k == "tf_taxi":
                m_title = "RING TAXI"
                pax_n = job.get("pax", 1)
                m_subj = f"{pax_n} {'Passenger' if pax_n == 1 else 'Passengers'} · Nordschleife"
                m_route = (
                    "Board @ Touristenfahrten" if st == "pickup"
                    else ("Enter TF Gate → Nordschleife" if st == "ready" else "Nordschleife → TF Exit")
                )
                if urg_k == "daredevil":
                    c_lbl = "ADRENALINE"
                    c_pct = round(float(job.get("adrenaline", 25.0)), 1)
                    c_reg = bool(st == "dropoff" and job.get("adrenaline_surging", False))
                else:
                    c_lbl = "CAR" if st != "pickup" else None
                    c_pct = round(float(job.get("car_condition", max(0.0, 100.0 - active_dmg))), 1)
                    c_reg = False
            else:  # tf_client_car
                m_title = "RING COACH"
                vt_m = format_variant_trim(job.get("delivery_variant", ""), job.get("delivery_trim", ""))
                m_subj = job.get("delivery_car_name") or "Client Car"
                m_subj_sub = vt_m if (job.get("delivery_variant") or job.get("delivery_trim")) else ""
                m_route = (
                    "Swap @ TF Garage" if st == "pickup"
                    else ("Enter TF Gate → Nordschleife" if st == "ready" else "Nordschleife → TF Garage")
                )
                if urg_k == "daredevil":
                    c_lbl = "ADRENALINE"
                    c_pct = round(float(job.get("adrenaline", 25.0)), 1)
                    c_reg = bool(st == "dropoff" and job.get("adrenaline_surging", False))
                else:
                    c_lbl = "CAR" if st != "pickup" else None
                    c_pct = round(float(job.get("car_condition", 100.0)), 1)
                    c_reg = False

            # Time elapsed bar grows 0% -> 100% until time is over; distance marker tracks 0% -> 100% completion
            if k in ("tf_taxi", "tf_client_car"):
                live_btg_s = float(job.get("official_btg_sec") or job.get("gantry_lap_sec") or job.get("shm_btg_live_sec") or el_j)
                t_lbl = f"Target {format_mmss(lim_j)}" if st != "dropoff" else f"{format_mmss(live_btg_s)} / {format_mmss(lim_j)}"
                t_pct = 0.0 if st != "dropoff" else max(0.0, min(100.0, round((live_btg_s / lim_j) * 100.0, 1)))
                drv_km = float(job.get("lap_driven_km", 0.0))
                d_pct = 0.0 if st != "dropoff" else max(0.0, min(100.0, round((drv_km / 20.8) * 100.0, 1)))
                d_lbl = f"{dkm_j:.1f} km" if st == "pickup" else (f"20.8 km" if st == "ready" else (f"DONE · PARK @ TF" if (job.get("official_btg_sec") or job.get("gantry_lap_sec")) else f"{max(0.0, 20.8 - drv_km):.1f} km"))
            elif k == "car_delivery" and job.get("is_track_delivery"):
                lap_km = max(1.0, float(job.get("dist_km", 20.8)))
                t_lbl = f"Limit {format_mmss(lim_j)}" if st == "pickup" else (f"Armed {format_mmss(lim_j)}" if st == "ready" else format_mmss(rem_j))
                t_pct = 0.0 if st != "dropoff" else max(0.0, min(100.0, round((el_j / lim_j) * 100.0, 1)))
                driven_j = float(job.get("dropoff_driven_km", 0.0))
                d_pct = 0.0 if st != "dropoff" else max(0.0, min(100.0, round((driven_j / lap_km) * 100.0, 1)))
                d_lbl = f"Pickup {dkm_j:.1f} km" if st == "pickup" else (f"{lap_km:.1f} km" if st == "ready" else f"{max(0.0, lap_km - driven_j):.1f} km")
            else:
                t_lbl = f"Limit {format_mmss(lim_j)}" if st == "pickup" else (f"Armed {format_mmss(lim_j)}" if st == "ready" else format_mmss(rem_j))
                t_pct = 0.0 if st != "dropoff" else max(0.0, min(100.0, round((el_j / lim_j) * 100.0, 1)))
                if st != "dropoff":
                    d_pct = 0.0
                else:
                    start_d = max(0.2, float(job.get("start_dist_km") or job.get("dist_km", 1.0)))
                    driven_j = float(job.get("dropoff_driven_km", 0.0))
                    rem_frac = max(0.0, 1.0 - (dkm_j / start_d))
                    if driven_j > 0.01:
                        route_frac = driven_j / (driven_j + max(0.05, dkm_j))
                        d_pct = round(max(0.0, min(100.0, max(rem_frac, route_frac) * 100.0)), 1)
                    else:
                        d_pct = round(max(0.0, min(100.0, rem_frac * 100.0)), 1)
                d_lbl = f"Pickup {dkm_j:.1f} km" if st == "pickup" else f"{dkm_j:.1f} km"

            h_sec_j = float(job.get("hold_sec", 0.0))
            if job.get("hold_start_ts"):
                h_sec_j = min(STOP_HOLD_SECONDS, max(h_sec_j, time.time() - float(job["hold_start_ts"])))
            h_kind_j = job.get("hold_kind", "")
            h_pct_j = min(100.0, round((h_sec_j / STOP_HOLD_SECONDS) * 100.0, 1)) if (is_loading or is_unloading) else 0.0
            h_lbl_j = _hold_action_text(job, h_kind_j or st) if (is_loading or is_unloading) else ""
            phase_j = "loading" if is_loading else ("unloading" if is_unloading else st)

            # On Ring Daredevil (where primary cond_label is ADRENALINE), also expose car damage row so damage is ALWAYS visible!
            extra_dmg_pct = None
            if k in ("tf_taxi", "tf_client_car") and st != "pickup" and c_lbl != "CAR":
                extra_dmg_pct = round(max(0.0, min(100.0, float(job.get("ring_dmg_pct", active_dmg if k == "tf_taxi" else 0.0)))), 1)

            # Show final drop-off destination during pickup stage so driver knows the full route immediately
            dest_preview = ""
            if st == "pickup" and k in ("taxi", "freight", "car_delivery") and job.get("dest_name"):
                dest_preview = f"{job['dest_name']} ({job.get('dist_km', 0)} km)"

            m_tags = list(job.get("tags") or [])
            if not m_tags and urg_l:
                m_tags = [urg_l]
            streak_mult_j = 1.0 + (int(job.get("shift_streak_pct", 0)) / 100.0)
            est_payout_j = round(float(job.get("base_payout", 0.0)) * streak_mult_j)
            hud_mission = {
                "title": m_title,
                "tier": urg_l,
                "tags": m_tags,
                "tier_color": tc,
                "est_payout": est_payout_j,
                "subject": m_subj,
                "subject_sub": m_subj_sub,
                "route": m_route,
                "dest_preview": dest_preview,
                "stage": "PICKUP" if st == "pickup" else ("ARMED" if st == "ready" else "ACTIVE"),
                "phase": phase_j,
                "frozen": is_unloading,
                "nav_angle": nav_angle,
                "nav_dist": nav_dist,
                "has_pace_bar": (st == "dropoff"),
                "time_label": t_lbl,
                "time_pct": t_pct,
                "dist_label": d_lbl,
                "dist_pct": d_pct,
                "cond_label": c_lbl,
                "cond_pct": c_pct,
                "cond_regen": c_reg,
                "extra_dmg_pct": extra_dmg_pct,
                "hold_pct": h_pct_j,
                "hold_label": h_lbl_j,
                "shift_streak_pct": int(job.get("shift_streak_pct", 0)),
            }

        speed_limit_info = {
            "visible": bool(
                driving_ok
                and on_eifel
                and int(self._eco.current_speed_limit) > 0
                and self._eco.active_event is None
                and dr is None
                and not btg
                and tel.session_type != 2
                and math.hypot(tel.coords[0], tel.coords[2]) > 10.0
            ),
            "limit": int(self._eco.current_speed_limit) if (driving_ok and on_eifel) else 0,
            "speeding": bool(self._eco.is_speeding) if (driving_ok and on_eifel) else False,
            "changed": bool(driving_ok and on_eifel and (time.time() - self._eco.speed_limit_changed_ts < 1.2)),
            "change_ts": float(getattr(self._eco, "speed_limit_changed_ts", 0.0)),
            "change_dir": getattr(self._eco, "speed_limit_change_dir", "down"),
            "source": self._eco.speed_limit_source,
        }

        board_out = [
            {k: v for k, v in o.items() if k != "job_payload"}
            for o in self._disp.get_job_board(tel.coords)
        ] if not job else []

        # Rich Driver & Active Vehicle Profile payload for the expandable bottom Profile Drawer
        stats_d = s.get("stats", {})
        fleet_val = round(sum(float(c["resale"]) for c in owned_out))
        garage_val = round(sum(float(g["price"]) for g in self._eco.garages if g["id"] in s["owned_garages"]))
        total_slots = sum(int(g["slots"]) for g in self._eco.garages if g["id"] in s["owned_garages"])
        sp_act = self._eco.get_active_sponsor_spec()
        sp_disp_name = sp_act["name"] if sp_act else "No Sponsor"
        overall_btg = btg_best

        active_oc = next((oc for oc in s["owned_cars"] if oc["uid"] == s.get("active_car_uid")), None)
        active_cat = CAR_BY_ID.get(veh["car_id"], {}) if veh else {}
        if not veh:
            own_txt = "No vehicle in session"
            v_var, v_trim, v_paint, v_preset = "—", "—", "—", "—"
            v_odo, v_wear, v_crashes, v_resale, v_wspend = 0.0, 0.0, 0, 0, 0
            v_legal = "—"
        elif veh.get("mode") in ("delivery", "client"):
            own_txt = "Ring Coach Client Vehicle (Free)" if veh.get("mode") == "client" else "Delivery Contract Vehicle (Free)"
            v_var = (job or {}).get("delivery_variant") or "Standard"
            v_trim = (job or {}).get("delivery_trim") or "Factory"
            v_paint, v_preset = "Client Spec", "—"
            v_odo, v_wear, v_crashes, v_resale, v_wspend = 0.0, 0.0, 0, 0, 0
            v_legal = "Street Legal" if veh.get("legal", True) else f"Track Only ({active_cat.get('race_class', 'RACE').upper()})"
        elif veh.get("mode") in ("works", "race_rental"):
            own_txt = "Sponsor Works Team Loaner (Free Seat)" if veh.get("mode") == "works" else "Arrive & Drive Race Rental"
            v_var, v_trim, v_paint, v_preset = "Race Spec", "Factory", "Team Livery", "—"
            v_odo, v_wear, v_crashes, v_resale, v_wspend = 0.0, 0.0, 0, 0, 0
            v_legal = "Street Legal" if veh.get("legal", True) else f"Track Only ({active_cat.get('race_class', 'RACE').upper()})"
        elif veh.get("mode") == "rental":
            own_txt = f"Rented · {veh.get('rent_per_min', 0)} €/min (Accrued {veh.get('accrued_rent', 0):.0f} €)"
            v_var, v_trim, v_paint, v_preset = "Rental Spec", "Standard", "Rental", "—"
            v_odo, v_wear, v_crashes, v_resale, v_wspend = 0.0, 0.0, 0, 0, 0
            v_legal = "Street Legal" if veh.get("legal", True) else f"Track Only ({active_cat.get('race_class', 'RACE').upper()})"
        else:
            eff_a = self._eco.get_owned_car_effective_specs(active_oc) if active_oc else {}
            g_home = next((g["name"] for g in self._eco.garages if active_oc and g["id"] == active_oc.get("garage_id")), "Eifel Garage")
            own_txt = f"Owned · {g_home}"
            v_var = eff_a.get("variant_name", "Standard")
            v_trim = eff_a.get("trim_name", "Standard")
            v_paint = eff_a.get("paint_color", "Factory")
            v_preset = eff_a.get("mech_preset") or "Default"
            v_odo = eff_a.get("odometer_km", 0.0)
            v_wear = eff_a.get("wear_pct", 0.0)
            v_crashes = eff_a.get("crashes", 0)
            v_resale = eff_a.get("resale", 0)
            v_wspend = eff_a.get("workshop_spend", 0)
            rc = eff_a.get("race_class", "none")
            v_legal = "Street Legal" if eff_a.get("legal", True) else f"Track Only ({rc.upper()})"

        sc = getattr(self._eco, "session_costs", None) or {}
        c_fuel = round(float(sc.get("fuel", 0.0)))
        c_rep = round(float(sc.get("repairs", 0.0)))
        c_fine = round(float(sc.get("fines", 0.0)))
        c_rent = round(float(sc.get("rentals", 0.0)))
        c_oth = round(float(sc.get("other", 0.0)))
        tot_spent = c_fuel + c_rep + c_fine + c_rent + c_oth
        s_earn = round(float(getattr(self._eco, "session_earned", 0.0)))
        session_summary = {
            "session_min": max(1, int(round((time.time() - float(getattr(self._eco, "session_start_ts", time.time()))) / 60.0))),
            "session_earned": s_earn,
            "session_spent": tot_spent,
            "session_net": s_earn - tot_spent,
            "costs": {"fuel": c_fuel, "repairs": c_rep, "fines": c_fine, "rentals": c_rent, "other": c_oth},
            "session_km": round(float(getattr(self._eco, "session_km", 0.0)), 1),
            "session_jobs": int(getattr(self._eco, "session_jobs", 0)),
        }

        profile = {
            "food_pct": round(max(0.0, min(100.0, 100.0 - float(s["hunger"]))), 1),
            "energy_pct": round(max(0.0, min(100.0, 100.0 - float(s["fatigue"]))), 1),
            "boost_min": pit_info["boost_min"],
            "session": session_summary,
            "xp_total": int(s.get("xp", 0)),
            "xp_in_lvl": int(xp_in_lvl),
            "xp_next_lvl": int(xp_next_lvl),
            "xp_pct": 100.0 if xp_next_lvl <= 0 else round(min(100.0, (xp_in_lvl / xp_next_lvl) * 100.0), 1),
            "license": lic,
            "sponsor": sp_disp_name,
            "ins_summary": ins_text,
            "free_repair": bool(s.get("free_repair_credit", False)),
            "net_worth": round(float(s["balance"]) + fleet_val + garage_val - float(total_debt)),
            "fleet_value": fleet_val,
            "garage_value": garage_val,
            "debt": round(float(total_debt)),
            "cars_owned": len(s["owned_cars"]),
            "total_slots": total_slots,
            "garages_owned": len(s["owned_garages"]),
            "total_garages": len(self._eco.garages),
            "km_driven": round(float(km_tot), 1),
            "drive_sec": round(float(stats_d.get("drive_sec", 0.0)), 1),
            "drive_time_str": (
                f"{int(float(stats_d.get('drive_sec', 0.0)) // 3600)}h {int((float(stats_d.get('drive_sec', 0.0)) % 3600) // 60)}m"
                if float(stats_d.get("drive_sec", 0.0)) >= 3600.0
                else f"{int(float(stats_d.get('drive_sec', 0.0)) // 60)}m"
            ),
            "jobs_completed": int(stats_d.get("jobs_completed", 0)),
            "cars_delivered": int(stats_d.get("cars_delivered", 0)),
            "daily_races": int(stats_d.get("daily_races", 0)),
            "wins": int(s.get("wins", 0)),
            "podiums": int(s.get("podiums", 0)),
            "total_earned": round(float(stats_d.get("total_earned", 0.0))),
            "rated_trips": max(0, int(s.get("rating_count", 1)) - 1),
            "clean_ring_laps": int(stats_d.get("clean_ring_laps", 0)),
            "btg_best": overall_btg,
            "tt_beaten": len(s.get("tt_records", {})),
            "tt_total": len(TIME_TRIAL_ROUTES),
            "pois_found": discovery_info["visited"],
            "pois_total": discovery_info["total"],
            "speed_fines": int(stats_d.get("speed_fines", 0)),
            "level_title": self._eco.get_level_title(lvl),
            "level_milestones": self._eco.get_level_milestones_list(),
            "achievements": self._eco.get_achievements_list(),
            "ach_done": len(s.get("achievements", {})),
            "ach_total": len(self._eco.get_achievements_list()),
            "veh": {
                "has_car": bool(veh),
                "name": (veh.get("short_name") or veh["name"]) if veh else "No Active Vehicle",
                "ownership": own_txt,
                "insurance": ins_text if (veh and veh.get("mode") == "owned") else ("Client Cover" if (veh and veh.get("mode") in ("delivery", "client")) else ("Team Cover" if (veh and veh.get("mode") == "works") else "Rental Cover")),
                "variant": v_var,
                "trim": v_trim,
                "paint": v_paint,
                "preset": v_preset,
                "legal": v_legal,
                "cargo": veh["cargo"].capitalize() if veh else "None",
                "seats_txt": seat_txt,
                "fuel_l": pit_info["fuel_l"],
                "max_fuel_l": pit_info["max_fuel_l"],
                "fuel_pct": pit_info["fuel_pct"],
                "odometer_km": v_odo,
                "wear_pct": v_wear,
                "damage_pct": round(active_dmg, 1),
                "crashes": v_crashes,
                "resale": v_resale,
                "workshop_spend": v_wspend,
            },
        }

        # Auto-scaled Motorsport purse preview + live/recent event state + Eifel Sprints & Time Attack
        ev_out = dict(self._eco.active_event) if isinstance(self._eco.active_event, dict) else None
        if ev_out and ev_out.get("lb_refs"):
            ev_secs = sorted(float(v["sec"]) for v in ev_out["lb_refs"].values() if float(v.get("sec", 0)) > 5.0)
            if ev_secs:
                ev_out["wr_sec"] = round(ev_secs[0], 3)
                ev_out["gold_sec"] = round(ev_secs[0] * 1.11, 3)
        bp_circ, cls_lbl = self._disp.get_race_base_purse("", "circuit_race")
        bp_spr, _ = self._disp.get_race_base_purse("", "sprint")
        motorsport_info = {
            "car_class": cls_lbl,
            "circuit_purses": {"finish": round(bp_circ * 0.35), "top_half": bp_circ, "podium": round(bp_circ * 1.75), "win": round(bp_circ * 2.60)},
            "sprint_purses":  {"finish": round(bp_spr * 0.35),  "top_half": bp_spr,  "podium": round(bp_spr * 1.75),  "win": round(bp_spr * 2.60)},
            "active_event": ev_out,
            "pending_race": self._eco.pending_race_claim,
            "last_ta": self._eco.last_ta_result,
            "history": s.get("event_history", [])[:12],
            "acevo_gg": self._disp.get_acevo_gg_races(),
            "sprint_objectives": self._disp.get_sprint_objectives(tel.coords),
            "ta_objectives": self._disp.get_ta_objectives(tel.coords),
            "licenses": self._eco.get_license_status_list(),
            "sponsor_data": self._eco.get_sponsor_state(),
        }

        # In-game AC EVO GPS destination (shown on Driving HUD in Free Roam when no mission/race/TA/BTG is active)
        hud_gps = None
        if not dr and not btg and not job and not ev_live:
            gt = self._eco.get_game_gps_target()
            if gt:
                dist_txt = ""
                if gt["has_coords"] and tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                    dkm_g = ROAD_ROUTER.route_km(tel.coords[0], tel.coords[2], gt["x"], gt["z"], dist_mult)
                    dist_txt = f"{int(round(dkm_g * 1000))} m" if dkm_g < 1.0 else f"{dkm_g:.1f} km"
                hud_gps = {
                    "name": gt["name"],
                    "type": gt["type"],
                    "dist_label": dist_txt,
                }

        # Minimalistic Circular G-Force Meter (shown ONLY while actively carrying a G-force-impacted job!)
        gforce_hud = None
        if driving_ok and job and job.get("stage") == "dropoff":
            is_unloading_g = bool(job.get("hold_kind") == "dropoff" and job.get("hold_start_ts"))
            if not is_unloading_g:
                jk = job.get("kind", "")
                ju = job.get("urgency", "")
                gf_mode = None
                gf_thr = None
                if jk == "taxi" and ju == "chauffeur":
                    gf_mode, gf_thr = "limit", self._disp.get_smoothness_g_limit("chauffeur")
                elif jk == "taxi" and ju == "regular":
                    gf_mode, gf_thr = "limit", self._disp.get_smoothness_g_limit("regular")
                elif jk == "freight" and ju == "fragile":
                    gf_mode, gf_thr = "limit", self._disp.get_smoothness_g_limit("fragile")
                elif jk in ("taxi", "tf_taxi", "tf_client_car") and ju == "daredevil":
                    gf_mode, gf_thr = "target", self._disp.get_daredevil_g_target(jk in ("tf_taxi", "tf_client_car"))
                if gf_mode and gf_thr:
                    lat_g = float(tel.acc_g[0]) if tel.acc_g else 0.0
                    lon_g = float(tel.acc_g[2]) if tel.acc_g else 0.0
                    gforce_hud = {
                        "visible": True,
                        "lat_g": round(lat_g, 3),
                        "lon_g": round(lon_g, 3),
                        "peak_g": round(max(abs(lat_g), abs(lon_g)), 3),
                        "mag_g": round(math.hypot(lat_g, lon_g), 3),
                        "threshold_g": round(float(gf_thr), 2),
                        "mode": gf_mode,
                    }

        radar_res = None
        rr_raw = getattr(self._eco, "radar_result", None)
        if driving_ok and rr_raw and (time.time() - float(rr_raw.get("ts", 0.0)) < 2.5):
            radar_res = rr_raw
            if rr_raw.get("caught") and float(rr_raw.get("ts", 0.0)) != self._last_caught_flash_ts:
                self._last_caught_flash_ts = float(rr_raw.get("ts", 0.0))
                if self._pills_visible and not self._alt_tabbed_out:
                    self.trigger_screen_flash()

        radar_live = None
        if (
            driving_ok
            and not radar_res
            and self._eco.radar_alert
            and (time.time() - float(self._eco.radar_alert.get("ts", 0.0)) < 1.2)
        ):
            radar_live = self._eco.radar_alert

        # Minimal GPS hint shown ONLY while AC EVO's World Map is open (keeps POI list 100% uncovered):
        # Shows PICKUP while still en route to pickup; switches to DESTINATION once arrived at pickup or in ready/dropoff!
        map_gps_hint = None
        if map_open:
            if job:
                st_m = job.get("stage", "pickup")
                k_m = job.get("kind", "taxi")
                is_tf_m = k_m in ("tf_taxi", "tf_client_car")
                is_car_swap_m = k_m in ("car_delivery", "tf_client_car")
                if is_car_swap_m:
                    matched_m = match_catalog_car_from_shm(tel.car_model) if tel.connected else None
                    car_ok_m = bool(
                        (matched_m and matched_m["id"] == job.get("delivery_car_id"))
                        or job.get("entered_origin_garage")
                        or job.get("swapped_at_origin")
                    )
                    in_pick_m = (
                        math.hypot(tel.coords[0], tel.coords[2]) > 10.0
                        and math.hypot(tel.coords[0] - float(job["origin_x"]), tel.coords[2] - float(job["origin_z"])) <= 150.0
                    )
                    at_pickup = bool(st_m == "pickup" and (float(job.get("hold_sec", 0.0)) > 0.0 or (car_ok_m and in_pick_m)))
                else:
                    pick_rad_m = 140.0 if is_tf_m else self._disp._poi_radius(job.get("origin_name", ""), 65.0)
                    at_pickup = (
                        st_m == "pickup"
                        and (
                            float(job.get("hold_sec", 0.0)) > 0.0
                            or (
                                math.hypot(tel.coords[0], tel.coords[2]) > 10.0
                                and math.hypot(tel.coords[0] - float(job["origin_x"]), tel.coords[2] - float(job["origin_z"])) <= pick_rad_m
                            )
                        )
                    )
                if st_m == "pickup" and not at_pickup:
                    map_gps_hint = {"stage": "PICKUP", "target": job["origin_name"], "next_dest": ""}
                elif is_tf_m:
                    map_gps_hint = {"stage": "DESTINATION", "target": "Touristenfahrten", "next_dest": ""}
                else:
                    map_gps_hint = {"stage": "DESTINATION", "target": job["dest_name"], "next_dest": ""}

        # Live HUD Balance Change Chip (5.5s fade window)
        bd_raw = getattr(self._eco, "balance_delta", None)
        balance_delta = bd_raw if (bd_raw and (time.time() - float(bd_raw.get("ts", 0.0)) < 5.5)) else None

        collection_info = self._eco.get_car_collection_summary()

        cfg_b = self._eco.config
        ph_bind = cfg_b.get("input_phone_toggle")
        hd_bind = cfg_b.get("input_hud_toggle")
        input_binds = {
            "phone": ph_bind.get("label", "TAB") if isinstance(ph_bind, dict) else "TAB",
            "hud": hd_bind.get("label", "Shift+TAB") if isinstance(hd_bind, dict) else "Shift+TAB",
        }
        shift_info = self._disp.get_shift_state()
        if getattr(self._eco, "pending_job_receipt", None) and isinstance(shift_info, dict):
            shift_info = {**shift_info, "pending_offer": None}

        # Format live in-game clock (fallback to local HH:MM) and readable active map/track name
        clk_s = float(getattr(tel, "clock_sec", -1.0))
        clock_is_game = bool(tel.connected and 0.0 <= clk_s < 86400.0)
        if clock_is_game:
            ch = int(clk_s // 3600) % 24
            cm = int((clk_s % 3600) // 60)
            clock_txt = f"{ch:02d}:{cm:02d}"
        else:
            clock_txt = time.strftime("%H:%M")

        raw_trk = (tel.track or "").strip()
        if not tel.connected:
            map_label = "OFFLINE"
        elif on_eifel:
            map_label = "EIFEL"
        else:
            clean_t = re.sub(r"^(ks_|ac_|evo_)", "", raw_trk, flags=re.I)
            clean_t = re.sub(r"[_-]+", " ", clean_t).strip().upper()
            map_label = (clean_t[:18] if clean_t else "CIRCUIT")

        road_ins_ok, _ = self._eco.is_active_car_road_insured()
        active_road_uninsured = bool(veh and veh.get("mode") == "owned" and not road_ins_ok)
        active_road_ins_low_km = 0
        if veh and veh.get("mode") == "owned" and road_ins_ok and active_oc:
            ci_hud = self._eco.get_car_insurance(active_oc)
            if not ci_hud["track_exempt"] and ci_hud["active"]:
                rem_ins = float(ci_hud.get("remaining_km", 0.0))
                if 0.0 < rem_ins <= 30.0:
                    active_road_ins_low_km = max(1, int(round(rem_ins)))
        car_select_hint = None
        if not map_open and job and job.get("kind") in ("car_delivery", "tf_client_car") and job.get("stage") == "pickup":
            vt_sel = format_variant_trim(job.get("delivery_variant", ""), job.get("delivery_trim", ""))
            liv_sel = (job.get("delivery_livery") or "").strip()
            spec_parts = [p for p in (vt_sel if (job.get("delivery_variant") or job.get("delivery_trim")) else job.get("item_sub", ""), liv_sel) if p]
            car_select_hint = {
                "car_name": job.get("delivery_car_name") or job.get("item_name") or "Target Car",
                "variant_trim": " · ".join(spec_parts),
            }
        return {
            "app_version": APP_VERSION,
            "is_awake": bool(self._eco.is_awake),
            "active_slot": self._eco.active_slot,
            "status_label": self._eco.get_status_label(),
            "save_slots": self._eco.get_save_slots_summary(),
            "flashback": self._eco.get_flashback_status(),
            "data_dir": DATA_DIR,
            "portable_mode": PORTABLE_MODE,
            "update_info": self._updater.get_state(),
            "ace_logs": self._eco.paintshop_watcher.get_log_status(),
            "phone_visible": self._phone_visible,
            "phone_active_app": self._phone_active_app,
            "pills_visible": self._pills_visible,
            "clock_txt": clock_txt,
            "clock_is_game": clock_is_game,
            "map_label": map_label,
            "input_binds": input_binds,
            "shift_info": shift_info,
            "free_repair": bool(s.get("free_repair_credit", False)),
            "show_hud_stats": bool(self._eco.config.get("show_hud_stats", False)),
            "is_dev": bool(not getattr(sys, "frozen", False) and os.path.exists(os.path.join(APP_DIR, "admin_panel.pyw"))),
            "show_tutorials": bool(self._eco.config.get("show_tutorials", True)),
            "show_taskbar_icon": bool(self._eco.config.get("show_taskbar_icon", False)),
            "text_scale": int(self._eco.config.get("text_scale", 100)),
            "distance_unit": str(self._eco.config.get("distance_unit", "km")),
            "language": str(self._eco.config.get("language", "en")),
            "sign_right": int(self._eco.config.get("sign_right", 190)),
            "sign_bottom": int(self._eco.config.get("sign_bottom", 175)),
            "gforce_offset_x": int(self._eco.config.get("gforce_offset_x", 0)),
            "gforce_offset_y": int(self._eco.config.get("gforce_offset_y", 0)),
            "circles_offset_x": int(self._eco.config.get("circles_offset_x", 0)),
            "circles_offset_y": int(self._eco.config.get("circles_offset_y", 0)),
            "hud_safe_x": int(self._eco.config.get("hud_safe_x", 0)),
            "hud_safe_y": int(self._eco.config.get("hud_safe_y", 0)),
            "shm_connected": tel.connected,
            "is_paused": tel.is_paused,
            "map_open": map_open,
            "leaderboard_open": leaderboard_open,
            "in_car_select": in_car_select,
            "in_garage_ui": in_garage_ui,
            "car_select_hint": car_select_hint,
            "map_gps_hint": map_gps_hint,
            "balance_delta": balance_delta,
            "collection": collection_info,
            "session_tag": "CIRCUIT" if (tel.connected and not on_eifel) else ("RACE" if tel.session_type == 2 else "EIFEL"),
            "balance": s["balance"],
            "level": lvl,
            "license": lic,
            "rating": rating,
            "profile": profile,
            "wins": s.get("wins", 0),
            "podiums": s.get("podiums", 0),
            "hunger": s["hunger"],
            "fatigue": s["fatigue"],
            "fuel_text": f"Tank: {tel.fuel:.1f} / {tel.max_fuel:.0f} L (~{round(max(0.0, tel.max_fuel - tel.fuel) * 1.85)} EUR to fill at 1.85 €/L)",
            "veh_summary": veh_sum,
            "veh_info": veh_info,
            "pit_info": pit_info,
            "active_dmg_pct": active_dmg,
            "active_road_uninsured": active_road_uninsured,
            "active_road_ins_low_km": active_road_ins_low_km,
            "tx_history": list(s.get("tx_history") or [])[:20],
            "active_rental_rate": rental["rent_per_min"] if rental else 0,
            "active_rental_hud": {
                "name": rental.get("name", "Rental"),
                "rate": int(rental.get("rent_per_min", 0)),
                "elapsed_mmss": format_mmss(float(rental.get("elapsed_sec", 0.0))),
                "in_trial": float(rental.get("elapsed_sec", 0.0)) < float(rental.get("free_sec", float(self._eco.bal("test_drive_free_sec") or 600.0))),
                "trial_rem_mmss": format_mmss(max(0.0, float(rental.get("free_sec", float(self._eco.bal("test_drive_free_sec") or 600.0))) - float(rental.get("elapsed_sec", 0.0)))),
                "accrued": round(float(rental.get("accrued_rent", 0.0))),
            } if rental else None,
            "speed_limit": speed_limit_info,
            "hud_mission": hud_mission,
            "hud_recovery": self._eco.active_recovery,
            "hud_gps": hud_gps,
            "radar_alert": radar_live,
            "radar_result": radar_res,
            "gforce_hud": gforce_hud,
            "discovery": discovery_info,
            "motorsport": motorsport_info,
            "flash_alert": self._eco.flash_alert if (
                driving_ok
                and time.time() - self._eco.flash_alert["ts"] < (3.2 if self._eco.flash_alert.get("kind") == "ok" else 1.8)
            ) else None,
            "active_job": job_out,
            "job_board": board_out,
            "last_receipt": self._eco.last_receipt,
            "pending_job_receipt": getattr(self._eco, "pending_job_receipt", None),
            "pending_event_receipt": getattr(self._eco, "pending_event_receipt", None),
            "sponsor_id": s.get("sponsor_id", "sp_none"),
            "active_daily_race": dr,
            "tf_tickets_txt": laps_txt,
            "btg_best": btg_best,
            "btg_active": bool(btg),
            "btg_elapsed_mmss": format_mmss(max(0.0, time.time() - float(btg["start_ts"]))) if btg else "",
            "dealer_cars": dealer_out,
            "owned_cars": owned_out,
            "garages": garages_out,
            "ins_text": ins_text,
            "ins_info": ins_info,
            "loans_text": loans_text,
            "loans_info": loans_info,
            "tf_season_pass": bool(s.get("tf_season_pass")),
            "tf_laps": int(s.get("tf_laps", 0)),
            "zone_text": f"({tel.coords[0]:.0f}, {tel.coords[2]:.0f}) // {zone_lbl}",
            "pois": pois_out,
            "shm_raw": json.dumps(tel.raw_preview, indent=2) if tel.connected else tel.status_msg,
            "auto_close": self._eco.config.get("auto_close_with_game", False),
            "offsets": self._eco.config["offsets"],
            "log": s["log"],
            "banner": self._eco.banner,
            "park_prompt": park_prompt,
            "mission_history": list(s.get("mission_history") or [])[:25],
            "damage_eval": damage_eval,
            "paintshop_preview": paintshop_preview,
        }

    # --- JS API ENDPOINTS ---
    def push_notice(self, msg: str, kind: str = "info"):
        self._eco.notify(msg, kind, False)

    def abort_btg_lap(self):
        ok, msg = self._eco.abort_btg_lap("Aborted by driver")
        return {"ok": ok, "msg": msg}

    def accept_offer(self, offer_id: str):
        ok, msg = self._disp.accept_board_offer(offer_id, self._telemetry.state.coords)
        if not ok and msg:
            self._eco.notify(msg, "error", False)

    def set_phone_app(self, app_id: str):
        self._phone_active_app = str(app_id or "home")

    def start_shift(self, kind: str):
        ok, msg = self._disp.start_shift(kind, self._telemetry.state.coords)
        if not ok and msg:
            self._eco.notify(msg, "error", False)

    def accept_shift_offer(self):
        ok, msg = self._disp.accept_shift_offer(self._telemetry.state.coords)
        if not ok and msg:
            self._eco.notify(msg, "error", False)
        self._hide_popup()

    def decline_shift_offer(self):
        ok, msg = self._disp.decline_shift_offer()
        if not ok and msg:
            self._eco.notify(msg, "error", False)
        self._hide_popup()

    def retry_shift_search(self):
        ok, msg = self._disp.retry_shift_search()
        if not ok and msg:
            self._eco.notify(msg, "error", False)
        self._hide_popup()

    def stop_shift(self):
        ok, msg = self._disp.stop_shift()
        self._eco.notify(msg, "info" if ok else "error", ok)
        self._hide_popup()

    def resolve_repair_choice(self, mode: str):
        ok, msg = self._eco.resolve_repair_choice(mode)
        if not ok:
            self._eco.notify(msg, "error")
        self._hide_popup()

    def refresh_board(self):
        self._disp.refresh_job_board(self._telemetry.state.coords)
        cnt = len(self._disp.job_board)
        msg = f"Special Contracts refreshed ({cnt} available)." if cnt > 0 else "No special contracts available right now."
        self._eco.notify(msg, "info", False)

    def cancel_job(self):
        job = self._eco.save.get("active_job")
        if job:
            mh = self._eco.save.setdefault("mission_history", [])
            mh.insert(0, {
                "ts": round(time.time(), 1),
                "date": time.strftime("%Y-%m-%d"),
                "kind": job.get("kind", "job"),
                "title": job.get("item_name") or job.get("type", "Job"),
                "route": f"{job.get('origin_name', '')} → {job.get('dest_name', '')}",
                "payout": 0.0,
                "stars": 0,
                "status": "cancelled",
            })
            del mh[25:]
            self._eco.save["active_job"] = None
            self._eco.notify("Active contract cancelled.", "info", True)
            self._eco.persist(immediate=True)

    def accept_sponsor(self, sp_id: str):
        ok, msg = self._eco.accept_sponsor_offer(sp_id)
        if not ok:
            self._eco.notify(msg, "error")

    def terminate_sponsor(self):
        ok, msg = self._eco.terminate_sponsor()
        if not ok:
            self._eco.notify(msg, "error")

    def purchase_license(self, lic_name: str):
        ok, msg = self._eco.purchase_license(lic_name)
        if not ok:
            self._eco.notify(msg, "error")

    def claim_race(self, tier: str, kind_override: str = None):
        ok, msg = self._disp.claim_race_result(tier, kind_override)
        if not ok:
            self._eco.notify(msg, "error")

    def refresh_acevo_races(self):
        self._disp.get_acevo_gg_races(force_refresh=True)
        self._eco.notify("Syncing live race schedule from acevo.gg...", "info", False)

    def buy_car(self, car_uid_or_id: str, trim_idx: int, is_finance: bool, variant_idx: int = 0, extra_options: int = 0):
        is_used = car_uid_or_id.startswith("used_")
        extra_opts = max(0, int(round(float(extra_options or 0))))
        if is_used:
            u = next((x for x in self._eco.used_cars if x["uid"] == car_uid_or_id), None)
            if not u:
                return
            car = CAR_BY_ID[u["car_id"]]
            v_name = u.get("variant_name", "Standard")
            t_name = f"Used ({u['mileage_km']:,} km) · {u['trim_name']}"
            price = u["used_price"]
            tire = u.get("tire", "eco")
        else:
            car = CAR_BY_ID[car_uid_or_id]
            vlist = get_car_variants(car["id"])
            variant_idx = max(0, min(int(variant_idx or 0), len(vlist) - 1))
            v_obj = vlist[variant_idx]
            trims = v_obj.get("trims") or [{"name": "Standard", "mult": 1.0}]
            trim_idx = max(0, min(int(trim_idx or 0), len(trims) - 1))
            t_obj = trims[trim_idx]
            v_name = v_obj["name"]
            t_name = t_obj["name"]
            base_p = int(round((car["price"] * float(v_obj.get("mult", 1.0)) * float(t_obj.get("mult", 1.0))) / 100.0) * 100)
            price = base_p + extra_opts
            tire = "eco"

        free_g = None
        for gid in self._eco.save["owned_garages"]:
            g_obj = next((g for g in self._eco.garages if g["id"] == gid), None)
            if g_obj and sum(1 for c in self._eco.save["owned_cars"] if c["garage_id"] == gid) < g_obj["slots"]:
                free_g = g_obj
                break
        if not free_g:
            self._eco.notify("All owned garages are full! Buy another garage first.", "error")
            return

        upfront = round(price * 0.25) if is_finance else price
        if self._eco.save["balance"] < upfront:
            self._eco.notify(f"Requires {upfront:,} EUR.", "error")
            return

        self._eco.save["balance"] -= upfront
        buy_lbl = f"{car['name']} (25% Down)" if is_finance else car["name"]
        rec_items = [(buy_lbl, upfront)]
        if extra_opts > 0 and not is_finance:
            rec_items = [(f"{car['name']} (Base)", price - extra_opts), ("Selected Options", extra_opts)]
        self._eco.record_tx(-upfront, buy_lbl, "other", items=rec_items, show_receipt=False)
        fin_total = 0
        interest_amt = 0
        if is_finance:
            principal = price - upfront
            fin_total = round(principal * 1.055)
            interest_amt = fin_total - principal
            self._eco.save["loans"].append({
                "id": f"loan_{int(time.time())}", "label": f"Finance: {car['name']}",
                "original": fin_total, "remaining": fin_total, "last_billed_ts": time.time()
            })
        if is_used:
            self._eco.used_cars = [x for x in self._eco.used_cars if x["uid"] != car_uid_or_id]

        from economy import clean_paint_name
        pw = self._eco.paintshop_watcher
        init_paint = clean_paint_name(pw.last_paint_seen) if (pw and pw.last_paint_seen and extra_opts > 0) else "Factory Solid"
        init_raw_paint = pw.last_paint_seen if (pw and pw.last_paint_seen and extra_opts > 0) else ""
        init_preset = pw.last_preset_seen if (pw and pw.last_preset_seen and extra_opts > 0) else ""
        init_parts = int(pw.last_custom_parts or 0) if (pw and extra_opts > 0) else 0
        init_mods = [str(lbl) for lbl, _ in (pw.pending.values() if (pw and extra_opts > 0) else [])]

        uid = f"car_{int(time.time())}_{os.getpid() % 100}"
        init_ins = (
            {"tier": "expired", "remaining_km": 0.0, "total_km": 300.0, "auto_renew": False, "claims_this_term": 0}
            if car.get("legal", True)
            else {"tier": "track_exempt", "remaining_km": 0.0, "total_km": 0.0, "auto_renew": False, "claims_this_term": 0}
        )
        self._eco.save["owned_cars"].append({
            "uid": uid, "car_id": car["id"], "variant_name": v_name, "trim_name": t_name,
            "paint_color": init_paint, "raw_paint_id": init_raw_paint, "mech_preset": init_preset,
            "custom_parts_count": init_parts,
            "purchase_price": price, "garage_id": free_g["id"], "equipped_tire": tire,
            "owned_tires": list({"eco", tire}), "mods": init_mods, "odometer_km": 0.0, "wear_pct": 0.0, "damage_pct": 0.0, "crashes": 0,
            "insurance": init_ins,
            "initial_setup_done": False, "setup_grace_until": time.time() + 900.0,
        })
        cur_r = self._eco.save.get("active_rental")
        if cur_r and cur_r.get("car_id") == car["id"]:
            self._eco.settle_active_rental("CONVERTED TO OWNED")
            self._eco.save["active_car_uid"] = uid
            self._eco.last_shm_car = ""
        elif not self._eco.save["active_car_uid"] and not self._eco.save["active_rental"]:
            self._eco.save["active_car_uid"] = uid
            self._eco.last_shm_car = ""

        self._eco.touch_car_collection(car["id"])
        self._eco.paintshop_watcher.pending.clear()
        ins_hint = " Insure in Finances before road jobs." if car.get("legal", True) else ""
        if is_finance:
            ack_items = [
                {"label": f"Vehicle Price ({car['name']})", "amount": price},
                {"label": "Down Payment (25% Paid Now)", "amount": upfront},
                {"label": "Financed (75% + 5.5% Interest)", "amount": fin_total},
                {"label": "Interest Portion", "amount": interest_amt},
            ]
            ack_info = f"How Financing Works: 25% of every job, race & Time Attack payout automatically pays down this {fin_total:,.0f} € loan until cleared.{ins_hint}"
            ack_title = "CAR FINANCING RECEIPT"
        else:
            ack_items = [{"label": lbl, "amount": amt} for lbl, amt in rec_items]
            ack_info = f"Stored in {free_g['name']}.{ins_hint}"
            ack_title = "CAR PURCHASE RECEIPT"
        self._eco.pending_payment_ack = {
            "ts": time.time(),
            "title": ack_title,
            "items": ack_items,
            "total": upfront,
            "balance": round(float(self._eco.save["balance"]), 2),
            "info": ack_info,
        }
        self._eco.add_log(f"{'Financed' if is_finance else 'Purchased'} {car['name']} (-{upfront:,} EUR){ins_hint}")
        self._eco.persist(immediate=True)

    def activate_car(self, uid: str):
        if self._eco.save.get("active_rental"):
            self._eco.notify("Return your rental first.", "error")
            return
        oc = next((c for c in self._eco.save["owned_cars"] if c["uid"] == uid), None)
        if not oc:
            return
        self._eco.save["active_car_uid"] = uid
        self._eco.notify(f"Now driving: {CAR_BY_ID[oc['car_id']]['name']}", "ok")
        self._eco.persist(immediate=True)

    def service_car(self, uid: str):
        oc = next((c for c in self._eco.save["owned_cars"] if c["uid"] == uid), None)
        if not oc:
            return
        if not self._eco.current_garage:
            self._eco.notify("Oil & Brakes service can only be performed at an Official Garage!", "amber")
            return
        sp = self._eco.get_active_sponsor_spec()
        disc = float(sp["perks"].get("repair_disc", 0.0)) if sp else 0.0
        cost = self._eco.calc_service_cost(oc["car_id"])
        if self._eco.save["balance"] < cost:
            self._eco.notify(f"Oil & Brakes Service costs {cost:,} EUR.", "error")
            return
        self._eco.save["balance"] = round(self._eco.save["balance"] - cost, 2)
        if cost > 0:
            self._eco.record_tx(-cost, "Oil & brakes service", "repairs")
        oc["wear_pct"] = 0.0
        sp_note = f" ({sp['name']} -{int(round(disc*100))}%)" if disc > 0 else ""
        self._eco.notify(f"OIL & BRAKES SERVICED: Health restored to 100% (-{cost:,} EUR{sp_note})!", "ok", True)
        self._eco.persist(immediate=True)

    def sell_car(self, uid: str):
        oc = next((c for c in self._eco.save["owned_cars"] if c["uid"] == uid), None)
        if not oc:
            return
        eff = self._eco.get_owned_car_effective_specs(oc)
        self._eco.save["owned_cars"] = [c for c in self._eco.save["owned_cars"] if c["uid"] != uid]
        if self._eco.save["active_car_uid"] == uid:
            self._eco.save["active_car_uid"] = self._eco.save["owned_cars"][0]["uid"] if self._eco.save["owned_cars"] else None
        self._eco.save["balance"] += eff["resale"]
        self._eco.record_tx(eff["resale"], "Car sale", "earn")
        self._eco.notify(f"Sold {eff['short_name']} for +{eff['resale']:,} EUR!", "ok", True)
        self._eco.persist(immediate=True)

    def buy_garage(self, gid: str):
        if gid in self._eco.save["owned_garages"]:
            self._eco.notify("Already owned.", "info")
            return
        g = next((x for x in self._eco.garages if x["id"] == gid), None)
        if not g or self._eco.save["balance"] < g["price"]:
            self._eco.notify("Insufficient funds.", "error")
            return
        self._eco.save["balance"] -= g["price"]
        self._eco.record_tx(-g["price"], "Garage purchase", "other")
        self._eco.save["owned_garages"].append(gid)
        self._eco.notify(f"Purchased {g['name']} (-{g['price']:,} EUR)!", "ok", True)
        self._eco.persist(immediate=True)

    def buy_car_ins(self, uid: str, tier: str):
        ok, msg = self._eco.buy_car_insurance(uid, tier, 300.0)
        if not ok:
            self._eco.notify(msg, "error")

    def toggle_car_ins_renew(self, uid: str, enabled: bool):
        self._eco.toggle_car_ins_autorenew(uid, bool(enabled))

    def toggle_all_ins_renew(self, enabled: bool):
        self._eco.toggle_all_ins_autorenew(bool(enabled))

    def take_loan(self, amount: float, interest_pct: float = 6.5):
        lvl, _, _ = compute_level_from_xp(self._eco.save.get("xp", 0))
        if amount >= 40000 and lvl < 8:
            self._eco.notify("40,000 EUR Bank Loan unlocks at Level 8.", "error")
            return
        avail = self._eco.get_loan_credit_limit() - self._eco.get_total_debt()
        if amount > avail + 0.01:
            self._eco.notify(f"Exceeds credit limit (Available: {max(0, avail):,.0f} EUR).", "error")
            return
        total_owed = round(amount * (1.0 + interest_pct / 100.0))
        self._eco.save["balance"] = round(self._eco.save["balance"] + amount, 2)
        self._eco.record_tx(amount, "Bank loan", "earn")
        self._eco.save["loans"].append({
            "id": f"loan_{int(time.time())}_{len(self._eco.save['loans'])}",
            "label": f"Bank Loan ({int(amount):,}€)",
            "original": total_owed,
            "remaining": total_owed,
            "last_billed_ts": time.time()
        })
        self._eco.notify(f"BANK LOAN APPROVED: +{amount:,.0f} EUR ({total_owed:,.0f} EUR owed · 25% auto-repay per earning).", "ok", True)
        self._eco.persist(immediate=True)

    def pay_loan(self, loan_id: str, amount: float):
        loans = self._eco.save.get("loans", [])
        ln = next((x for x in loans if x["id"] == loan_id), None)
        if not ln:
            return
        rem = float(ln["remaining"])
        pay = rem if amount <= 0 else min(rem, float(amount))
        if self._eco.save["balance"] < pay:
            self._eco.notify(f"Requires {pay:,.0f} EUR to make this payment.", "error")
            return
        self._eco.save["balance"] = round(self._eco.save["balance"] - pay, 2)
        self._eco.record_tx(-pay, "Loan payment", "other")
        ln["remaining"] = round(rem - pay, 2)
        if ln["remaining"] <= 0.5:
            self._eco.save["loans"] = [x for x in loans if x["id"] != loan_id]
            self._eco.notify(f"LOAN PAID OFF: {ln['label']} settled (-{pay:,.0f} EUR)!", "ok", True)
        else:
            self._eco.notify(f"Paid -{pay:,.0f} EUR toward {ln['label']} ({ln['remaining']:,.0f} EUR left).", "ok", True)
        self._eco.persist(immediate=True)

    def eat(self, cost: float, restore: float, boost: bool):
        if not self._telemetry.state.connected:
            self._eco.notify("Launch AC EVO and park at an Eifel Restaurant or Gas Station first!", "error")
            return
        if self._telemetry.state.speed_kmh > 5.0:
            self._eco.notify("Park (< 5 km/h) first!", "error")
            return
        if not self._eco.current_zone or self._eco.current_zone[0]["type"] not in ("Restaurant", "Gas Station"):
            self._eco.notify("Park at an official Restaurant or Gas Station first!", "error")
            return
        if self._eco.save["balance"] < cost:
            self._eco.notify(f"Requires {cost} EUR.", "error")
            return
        self._eco.save["balance"] -= cost
        lbl = "Hot Meal" if boost else "Road Snacks"
        self._eco.record_tx(-cost, lbl, "other", items=[(f"{lbl} (+{restore:.0f}% Nutrition)", cost)], title="FOOD RECEIPT")
        add_f = min(float(restore), max(1.0, float(self._eco.save["hunger"])))
        self._eco.pending_food_restore = min(100.0, self._eco.pending_food_restore + add_f)
        self._eco._pending_food_total = max(self._eco._pending_food_total, self._eco.pending_food_restore)
        self._eco._pending_zone_id = self._eco.current_zone[0]["id"] if self._eco.current_zone else ""
        self._eco._pending_venue = self._eco.current_zone[0]["name"] if self._eco.current_zone else "Eifel Restaurant"
        self._eco._pending_label = "Hot Meal" if boost else "Road Snacks"
        self._eco.active_recovery = {
            "kind": "meal",
            "title": "DINING",
            "subject": self._eco._pending_label,
            "venue": self._eco._pending_venue,
            "progress_pct": 0.0,
            "rem_sec": max(1, int(math.ceil(self._eco.pending_food_restore / 9.0))),
            "food_pct": round(max(0.0, 100.0 - self._eco.save["hunger"]), 1),
            "energy_pct": round(max(0.0, 100.0 - self._eco.save["fatigue"]), 1),
            "filling_food": True,
            "filling_energy": False,
        }
        if boost:
            self._eco.energy_boost_until = time.time() + 900
        self._eco.persist(immediate=True)

    def sleep_garage(self):
        if not self._telemetry.state.connected:
            self._eco.notify("Launch AC EVO and park inside an owned garage first!", "error")
            return
        if self._telemetry.state.speed_kmh > 5.0 or not self._eco.current_garage or self._eco.current_garage[0]["id"] not in self._eco.save["owned_garages"]:
            self._eco.notify("Park (< 5 km/h) inside an owned garage first!", "error")
            return
        self._eco._home_rest_garage = ""
        self._eco._home_rest_started_g = ""
        self._eco.pending_food_restore = max(self._eco.pending_food_restore, float(self._eco.save["hunger"]))
        self._eco.pending_energy_restore = max(self._eco.pending_energy_restore, float(self._eco.save["fatigue"]))
        self._eco._pending_food_total = max(1.0, self._eco.pending_food_restore)
        self._eco._pending_energy_total = max(1.0, self._eco.pending_energy_restore)
        self._eco._pending_zone_id = ""
        self._eco._pending_venue = self._eco.current_garage[0]["name"] if self._eco.current_garage else "Owned Garage"
        self._eco._pending_label = "Owned Garage Rest"
        self._eco.active_recovery = {
            "kind": "garage",
            "title": "OWNED GARAGE",
            "subject": "Free Meal & Rest",
            "venue": self._eco._pending_venue,
            "progress_pct": 0.0,
            "rem_sec": max(1, int(math.ceil(max(self._eco.pending_food_restore / 9.0, self._eco.pending_energy_restore / 11.0)))),
            "food_pct": round(max(0.0, 100.0 - self._eco.save["hunger"]), 1),
            "energy_pct": round(max(0.0, 100.0 - self._eco.save["fatigue"]), 1),
            "filling_food": self._eco.pending_food_restore > 0.05,
            "filling_energy": self._eco.pending_energy_restore > 0.05,
        }
        self._eco.notify("OWNED GARAGE: Eating & resting for FREE — stay parked while Nutrition & Energy fill...", "info")
        self._eco.persist(immediate=True)

    def buy_drink(self, cost: float, energy_restore: float, label: str = "Espresso"):
        if not self._telemetry.state.connected:
            self._eco.notify("Launch AC EVO and park at a Restaurant or Gas Station first!", "error")
            return
        if self._telemetry.state.speed_kmh > 5.0:
            self._eco.notify("Park (< 5 km/h) first!", "error")
            return
        if not self._eco.current_zone or self._eco.current_zone[0]["type"] not in ("Restaurant", "Gas Station"):
            self._eco.notify("Park at an official Restaurant or Gas Station first!", "error")
            return
        if self._eco.save["balance"] < cost:
            self._eco.notify(f"Requires {cost:.0f} EUR.", "error")
            return
        self._eco.save["balance"] = round(self._eco.save["balance"] - cost, 2)
        self._eco.record_tx(-cost, label, "other", items=[(f"{label} (+{energy_restore:.0f}% Energy)", cost)], title="CAFE RECEIPT")
        self._eco.save["fatigue"] = max(0.0, round(float(self._eco.save.get("fatigue", 0.0)) - float(energy_restore), 1))
        self._eco.persist(immediate=True)

    def sleep_hotel(self, cost: float):
        if not self._telemetry.state.connected:
            self._eco.notify("Launch AC EVO and park at an official Eifel Hotel first!", "error")
            return
        if self._telemetry.state.speed_kmh > 5.0 or not self._eco.current_zone or self._eco.current_zone[0]["type"] != "Hotel":
            self._eco.notify("Park (< 5 km/h) at an official Hotel first!", "error")
            return
        if self._eco.save["balance"] < cost:
            self._eco.notify(f"Requires {cost} EUR.", "error")
            return
        self._eco.save["balance"] -= cost
        is_nap = cost <= 60
        is_suite = cost >= 250
        h_lbl = "Power Nap" if is_nap else ("Hotel Suite" if is_suite else "Hotel Stay")
        self._eco.record_tx(-cost, h_lbl, "other", items=[(h_lbl, cost)], title="HOTEL RECEIPT")
        if is_nap:
            add_e = min(45.0, max(1.0, float(self._eco.save["fatigue"])))
            self._eco.pending_energy_restore = min(100.0, self._eco.pending_energy_restore + add_e)
            add_f = 0.0
        else:
            self._eco.pending_energy_restore = max(self._eco.pending_energy_restore, max(1.0, float(self._eco.save["fatigue"])))
            add_f = min(30.0, float(self._eco.save["hunger"]))
            self._eco.pending_food_restore = min(100.0, self._eco.pending_food_restore + add_f)
        self._eco._pending_food_total = max(self._eco._pending_food_total, self._eco.pending_food_restore)
        self._eco._pending_energy_total = max(self._eco._pending_energy_total, self._eco.pending_energy_restore)
        self._eco._pending_zone_id = self._eco.current_zone[0]["id"] if self._eco.current_zone else ""
        self._eco._pending_venue = self._eco.current_zone[0]["name"] if self._eco.current_zone else "Eifel Hotel"
        self._eco._pending_label = h_lbl
        self._eco.active_recovery = {
            "kind": "sleep",
            "title": "RESTING",
            "subject": self._eco._pending_label,
            "venue": self._eco._pending_venue,
            "progress_pct": 0.0,
            "rem_sec": max(1, int(math.ceil(max(self._eco.pending_food_restore / 9.0, self._eco.pending_energy_restore / 11.0)))),
            "food_pct": round(max(0.0, 100.0 - self._eco.save["hunger"]), 1),
            "energy_pct": round(max(0.0, 100.0 - self._eco.save["fatigue"]), 1),
            "filling_food": self._eco.pending_food_restore > 0.05,
            "filling_energy": True,
        }
        if is_suite:
            self._eco.energy_boost_until = time.time() + 900
        self._eco.persist(immediate=True)

    def dismiss_park_prompt(self, zone_id: str):
        if zone_id == "__job_receipt__":
            self._eco.pending_job_receipt = None
        elif zone_id == "__event_receipt__":
            self._eco.pending_event_receipt = None
        elif zone_id == "__shift_offer__":
            self._disp.decline_shift_offer()
        elif zone_id == "__shift_none__":
            self._disp.retry_shift_search()
        elif zone_id == "__repair_choice__":
            self._eco.resolve_repair_choice("claim")
        elif zone_id == "__payment__":
            self._eco.pending_payment_ack = None
        elif zone_id == "__tutorial__":
            self._eco.dismiss_tutorial()
        elif zone_id == "__crash_dispute__":
            self._eco.last_crash_dispute = None
        elif zone_id == "__race_claim__":
            self._eco.pending_race_claim = None
        else:
            self._eco.dismissed_park_zone = zone_id or ""
        self._hide_popup()
        self._focus_acevo()

    def park_action(self, cmd: str, zone_id: str = ""):
        try:
            if cmd == "ack_job_receipt":
                self._eco.pending_job_receipt = None
                self._hide_popup()
                return
            if cmd == "ack_event_receipt":
                self._eco.pending_event_receipt = None
                self._hide_popup()
                return
            if cmd == "shift_accept":
                self.accept_shift_offer()
                return
            if cmd == "shift_decline":
                self.decline_shift_offer()
                return
            if cmd == "shift_retry":
                self.retry_shift_search()
                return
            if cmd == "shift_stop":
                self.stop_shift()
                return
            if cmd == "repair_claim":
                self.resolve_repair_choice("claim")
                return
            if cmd == "repair_cash":
                self.resolve_repair_choice("cash")
                return
            if cmd == "ack_payment":
                self._eco.pending_payment_ack = None
                self._hide_popup()
                return
            if cmd.startswith("tut_ok:"):
                self._eco.dismiss_tutorial(cmd.split(":", 1)[1], disable_all=False)
                self._hide_popup()
                return
            if cmd.startswith("tut_off:"):
                self._eco.dismiss_tutorial(cmd.split(":", 1)[1], disable_all=True)
                self._hide_popup()
                return
            if cmd == "claim_no_fault":
                self._eco.claim_crash_not_at_fault()
                self._hide_popup()
                return
            if cmd in ("race_top_half", "race_podium", "race_win"):
                tier = cmd.replace("race_", "")
                self._disp.claim_race_result(tier)
                self._hide_popup()
                return
            if cmd in ("showroom_buy_cash", "showroom_buy_fin"):
                parts_sr = (zone_id or "").split("|", 1)
                sr_cid = parts_sr[0].strip()
                sr_opts = int(parts_sr[1]) if len(parts_sr) > 1 and parts_sr[1].isdigit() else 0
                if sr_cid in CAR_BY_ID:
                    self._showroom_confirm = {
                        "mode": "fin" if cmd == "showroom_buy_fin" else "cash",
                        "car_id": sr_cid,
                        "opts": sr_opts,
                    }
                    self._last_popup_sig = ""
                return
            if cmd == "showroom_confirm_cancel":
                self._showroom_confirm = None
                self._last_popup_sig = ""
                return
            if cmd == "showroom_confirm_exec":
                sc = self._showroom_confirm
                self._showroom_confirm = None
                self._last_popup_sig = ""
                if sc and sc.get("car_id") in CAR_BY_ID:
                    self._hide_popup()
                    self.buy_car(sc["car_id"], 0, sc.get("mode") == "fin", 0, extra_options=int(sc.get("opts", 0)))
                return
            if cmd == "show_preview":
                self._preview_hidden = False
                self._last_popup_sig = ""
                return
            if cmd == "ack_preview":
                if zone_id and zone_id.startswith("__dmg_"):
                    self._eco.dismissed_park_zone = zone_id
                else:
                    self._preview_hidden = True
                    self._last_popup_sig = ""
                self._hide_popup()
                return
            if cmd == "sleep_garage":
                self.sleep_garage()
            elif cmd == "sleep_hotel_nap":
                self.sleep_hotel(float(self._eco.bal("price_hotel_nap") or 45))
            elif cmd == "sleep_hotel_std":
                self.sleep_hotel(float(self._eco.bal("price_hotel_room") or 120))
            elif cmd == "sleep_hotel_suite":
                self.sleep_hotel(float(self._eco.bal("price_hotel_suite") or 280))
            elif cmd == "eat_espresso":
                self.buy_drink(float(self._eco.bal("price_espresso") or 6), 18, "Espresso")
            elif cmd == "eat_energy":
                self.buy_drink(float(self._eco.bal("price_energy_drink") or 8), 22, "Energy Drink")
            elif cmd == "eat_snack":
                self.eat(float(self._eco.bal("price_snack") or 12), 25, False)
            elif cmd == "eat_meal":
                self.eat(float(self._eco.bal("price_meal") or 35), 80, True)
            elif cmd == "refuel":
                self.refuel(float(self._eco.bal("fuel_price_per_liter") or 1.85))
            if zone_id:
                self._eco.dismissed_park_zone = zone_id
            self._hide_popup()
        finally:
            self._focus_acevo()

    def scan_offsets(self):
        ok, msg = self._telemetry.auto_scan_offsets()
        if ok:
            save_json(CONFIG_FILE, self._eco.config)
        self._eco.notify(msg, "ok" if ok else "info")

    def reset_career(self):
        self._eco.reset_new_career()
        self._eco.notify("Career reset to 18,000 EUR & Level 1.", "ok")

    def resize_preset(self, w: int, h: int):
        if self._window:
            self._window.resize(w, h)
            self._eco.config["window_w"] = w
            self._eco.config["window_h"] = h
            save_json(CONFIG_FILE, self._eco.config)

    def resize_abs(self, w: int, h: int):
        if self._window:
            self._window.resize(int(w), int(h))

    def set_autoclose(self, val: bool):
        self._eco.config["auto_close_with_game"] = bool(val)
        save_json(CONFIG_FILE, self._eco.config)

    def set_show_tutorials(self, val: bool):
        self._eco.config["show_tutorials"] = bool(val)
        save_json(CONFIG_FILE, self._eco.config)
        self._eco.notify("Tutorial tips " + ("enabled." if val else "disabled."), "info", False)

    def reset_tutorials(self):
        self._eco.save["seen_tutorials"] = []
        self._eco.config["show_tutorials"] = True
        save_json(CONFIG_FILE, self._eco.config)
        self._eco.persist(immediate=True)
        self._eco.notify("Contextual tutorial tips reset — they will appear as you encounter each feature!", "ok", False)

    def save_offsets(self, offs: dict):
        self._eco.config["offsets"].update(offs)
        save_json(CONFIG_FILE, self._eco.config)
        self._eco.notify("Byte offsets saved to config.json.", "ok")

    def bind_input(self, key: str, label: str):
        """Universal binder: captures ANY keyboard key, steering wheel button, or gamepad button within 4.5s (Esc cancels)."""
        self._eco.notify(f"Press ANY keyboard key, wheel or gamepad button for {label} (4.5s · Esc cancels)...", "info", False)
        # Brief settle so mouse click / held keys clear
        time.sleep(0.22)
        base_joy = get_wheel_button_mask()
        start = time.time()
        bound = None
        while time.time() - start < 4.5:
            if user32.GetAsyncKeyState(0x1B) & 0x8000:
                self._eco.notify(f"Cancelled binding for {label}.", "info", False)
                return
            vk = scan_any_pressed_key()
            if vk > 0:
                bound = {"type": "key", "code": vk, "label": vk_to_label(vk)}
                break
            m = get_wheel_button_mask()
            diff = m & ~base_joy
            if diff:
                for b in range(128):
                    if diff & (1 << b):
                        jid, btn = divmod(b, 32)
                        dev_lbl = f"Pad/Wheel #{btn + 1}" if jid == 0 else f"Dev{jid + 1} Btn #{btn + 1}"
                        bound = {"type": "joy", "code": b, "label": dev_lbl}
                        break
                if bound:
                    break
            time.sleep(0.025)
        if bound:
            self._eco.config[key] = bound
            save_json(CONFIG_FILE, self._eco.config)
            self._eco.notify(f"Bound [{bound['label']}] to {label}!", "ok", False)
        else:
            self._eco.notify(f"No key or button detected within 4.5s for {label}.", "error", False)

    def clear_input(self, key: str, label: str):
        default_val = {"type": "key", "code": 9, "label": "TAB"} if key == "input_phone_toggle" else None
        self._eco.config[key] = default_val
        if key == "input_phone_toggle":
            self._eco.config["wheel_mini_btn"] = -1
        elif key == "input_hud_toggle":
            self._eco.config["wheel_toggle_btn"] = -1
        save_json(CONFIG_FILE, self._eco.config)
        rst = "TAB" if default_val else "Shift+TAB (Default)"
        self._eco.notify(f"Reset {label} binding to {rst}.", "info", False)

    def bind_wheel(self, key: str, label: str):
        mapped = "input_phone_toggle" if key == "wheel_mini_btn" else "input_hud_toggle"
        self.bind_input(mapped, label)

    def copy_steam_opt(self):
        # Prefer launch_with_game.vbs right next to EVO-RP.exe (APP_DIR) so Steam launches EVO-RP.exe cleanly!
        # Always use the FULL path to wscript.exe — on Windows Steam, bare 'wscript.exe' fails with 'Missing game executable'!
        vbs = os.path.join(APP_DIR, "launch_with_game.vbs")
        if not os.path.exists(vbs):
            vbs = bundle_path("launch_with_game.vbs")
        wscript_exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "wscript.exe")
        if not os.path.exists(wscript_exe):
            wscript_exe = "wscript.exe"
        if os.path.exists(vbs):
            ws_tok = f'"{wscript_exe}"' if " " in wscript_exe else wscript_exe
            cmd = f'{ws_tok} //nologo "{vbs}" %command%'
        elif getattr(sys, "frozen", False):
            cmd = f'"{sys.executable}" & %command%'
        else:
            cmd = f'pythonw.exe "{os.path.join(APP_DIR, "eifel_career_overlay.pyw")}" & %command%'
        ok = _copy_to_clipboard_win32(cmd)
        if not ok:
            try:
                subprocess.run(["clip"], input=cmd, text=True, creationflags=0x08000000, check=True)
                ok = True
            except Exception:
                ok = False
        if ok:
            self._eco.notify("Silent Steam Launch Option copied!", "ok")
        else:
            self._eco.notify(f"Copy failed — paste manually: {cmd}", "amber")

    def make_shortcut(self):
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        lnk = os.path.join(desktop, "EVO-RP Overlay.lnk")
        target = sys.executable if getattr(sys, "frozen", False) else os.path.join(APP_DIR, "eifel_career_overlay.pyw")
        ps = f"$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('{lnk}'); $s.TargetPath = '{target}'; $s.WorkingDirectory = '{APP_DIR}'; $s.Save()"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
        self._eco.notify("EVO-RP Desktop shortcut created!", "ok")

    def open_data_folder(self):
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            os.startfile(DATA_DIR)
        except Exception as exc:
            self._eco.notify(f"Could not open save folder: {exc}", "error")

    def open_admin_panel(self):
        """Launches the local Admin Control Panel silently (developer source mode only)."""
        if getattr(sys, "frozen", False):
            return
        try:
            import urllib.request, webbrowser
            try:
                with urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=0.4) as r:
                    if r.status == 200:
                        webbrowser.open("http://127.0.0.1:8765")
                        return
            except Exception:
                pass
            pyw_script = os.path.join(APP_DIR, "admin_panel.pyw")
            if os.path.exists(pyw_script) and not getattr(sys, "frozen", False):
                pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                exe = pyw if os.path.exists(pyw) else sys.executable
                subprocess.Popen(
                    [exe, pyw_script],
                    cwd=APP_DIR,
                    creationflags=0x08000000 | 0x00000008,
                    close_fds=True,
                )
            else:
                self._eco.notify("Admin Panel is available in source workspace (admin_panel.pyw).", "info")
        except Exception as exc:
            self._eco.notify(f"Could not open Admin Panel: {exc}", "error")

    def set_ace_logs_dir(self, path_str: str):
        p = (path_str or "").strip().strip('"')
        self._eco.config["ace_logs_dir"] = p
        save_json(CONFIG_FILE, self._eco.config)
        self._eco.paintshop_watcher.set_log_dir(p)
        st = self._eco.paintshop_watcher.get_log_status()
        if not p:
            self._eco.notify(f"AC EVO Logs path reset to auto-detect ({st['dir']}).", "info")
        elif st["found"]:
            self._eco.notify(f"AC EVO Logs folder connected: {st['dir']}", "ok")
        else:
            self._eco.notify(f"Saved custom logs path, but no ACE logs found there yet: {p}", "amber")

    def check_updates(self):
        self._updater.set_repo(self._eco.config.get("update_repo", ""))
        if not self._updater.repo or "/" not in self._updater.repo:
            self._eco.notify("Set 'update_repo' in config.json (e.g. 'owner/EVO-RP') once published on GitHub.", "info")
            return
        def _done(info):
            st = info.get("status")
            if st == "available":
                self._eco.notify(f"EVO-RP v{info['latest_version']} available! Click Install Update in Settings.", "ok", True)
            elif st == "up_to_date":
                self._eco.notify(f"EVO-RP v{APP_VERSION} is up to date!", "ok")
            elif st == "error":
                self._eco.notify(f"Update check failed: {info.get('error_msg', 'offline')}", "error")
        self._updater.check_async(on_done=_done)
        self._eco.notify("Checking GitHub Releases for updates...", "info")

    def install_update(self):
        ok, msg = self._updater.download_and_apply(close_callback=self.close_app)
        self._eco.notify(msg, "ok" if ok else "error", ok)

    def _log_tab_debug(self, msg: str):
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            p = os.path.join(DATA_DIR, "tab_debug.log")
            ts = time.strftime("%H:%M:%S")
            lines = []
            if os.path.exists(p) and os.path.getsize(p) > 32768:
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.read().splitlines()[-120:]
                with open(p, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] {msg}\n")
        except Exception:
            pass

    def toggle_hide(self):
        now = time.time()
        if now - self._last_hide_ts < 0.28:
            return
        self._last_hide_ts = now
        self._cmd_queue.put("toggle_hide")

    def toggle_phone(self):
        if self._phone_animating:
            return
        now = time.time()
        if now - self._last_tab_ts < 0.30:
            return
        self._last_tab_ts = now
        self._cmd_queue.put("toggle_phone")

    def toggle_pills(self):
        self._cmd_queue.put("toggle_pills")

    def _do_toggle_pills(self):
        if not self._pills_win:
            return
        if self._pills_visible:
            if self._pills_hwnd:
                try:
                    user32.ShowWindow(self._pills_hwnd, SW_HIDE)
                except Exception:
                    self._pills_win.hide()
            else:
                self._pills_win.hide()
            if self._sign_hwnd:
                user32.ShowWindow(self._sign_hwnd, SW_HIDE)
            self._sign_shown = False
            if self._alert_hwnd:
                user32.ShowWindow(self._alert_hwnd, SW_HIDE)
            self._alert_shown = False
            if self._circles_hwnd:
                user32.ShowWindow(self._circles_hwnd, SW_HIDE)
            self._circles_shown = False
            self._gforce_overlay.hide()
            self._gforce_shown = False
            self._hide_popup()
            self._pills_visible = False
        else:
            self._pills_visible = True
            if self._visible and getattr(self._eco, "is_awake", False):
                self._dream_hud_hidden = False
                self._pills_hwnd = apply_window_style(self._pills_win, self._pills_hwnd, True, interactive=False, keep_hidden=False, alpha=HUD_ALPHA)
                if self._pills_hwnd:
                    user32.ShowWindow(self._pills_hwnd, SW_SHOWNOACTIVATE)
                self._position_sign_and_alert()
                self._ensure_phone_on_top()
                pw = self._pills_win
                threading.Thread(
                    target=lambda: pw.evaluate_js("if(typeof refreshState==='function')refreshState();"),
                    daemon=True,
                ).start()

    def _do_toggle_hide(self):
        if self._visible:
            if self._window:
                self._window.hide()
            if self._pills_win:
                self._pills_win.hide()
            if self._sign_hwnd:
                user32.ShowWindow(self._sign_hwnd, SW_HIDE)
            self._sign_shown = False
            if self._alert_hwnd:
                user32.ShowWindow(self._alert_hwnd, SW_HIDE)
            self._alert_shown = False
            if self._circles_hwnd:
                user32.ShowWindow(self._circles_hwnd, SW_HIDE)
            self._circles_shown = False
            self._gforce_overlay.hide()
            self._gforce_shown = False
            self._hide_popup()
            self._visible = False
        else:
            self._visible = True
            if self._pills_win and self._pills_visible:
                self._pills_win.show()
                self._pills_hwnd = apply_window_style(self._pills_win, self._pills_hwnd, True, interactive=False, alpha=HUD_ALPHA)
            self._position_sign_and_alert()
            if self._window and self._phone_visible:
                self._window.show()
                self._hwnd = apply_window_style(self._window, self._hwnd, False, alpha=PHONE_ALPHA, show_in_taskbar=bool(self._eco.config.get("show_taskbar_icon", False)), rounded=True, allow_taskbar_toggle=True)

    def _clamp_phone_phys_xy(self, x: int, y: int) -> tuple[int, int]:
        if os.name == "nt":
            vx = int(user32.GetSystemMetrics(76))   # SM_XVIRTUALSCREEN
            vy = int(user32.GetSystemMetrics(77))   # SM_YVIRTUALSCREEN
            vw = int(user32.GetSystemMetrics(78)) or int(user32.GetSystemMetrics(0)) or 1920
            vh = int(user32.GetSystemMetrics(79)) or int(user32.GetSystemMetrics(1)) or 1080
        else:
            vx, vy, vw, vh = 0, 0, 1920, 1080
        cx = max(vx - 80, min(vx + vw - 200, int(x)))
        cy = max(vy, min(vy + vh - 260, int(y)))
        return cx, cy

    def _get_phys_xy(self) -> tuple[int, int]:
        if os.name == "nt" and self._hwnd:
            rc = wintypes.RECT()
            if user32.GetWindowRect(self._hwnd, ctypes.byref(rc)):
                if rc.left > -20000 and rc.top > -20000:
                    return int(rc.left), int(rc.top)
        if self._phone_anchor_xy:
            return self._phone_anchor_xy
        return int(self._window.x), int(self._window.y)

    def _invoke_phone_ui(self, fn):
        """Runs Win32 ShowWindow/SetWindowPos/SetLayeredWindowAttributes synchronously on the WinForms UI thread."""
        try:
            form = getattr(self._window, "native", None) if self._window else None
            if form is not None:
                from System import Action
                if getattr(form, "InvokeRequired", False):
                    form.Invoke(Action(fn))
                    return
        except Exception:
            pass
        fn()

    def _animate_phone_transition(self, show: bool, target_x: int, target_y: int):
        """Smooth slide up/down from bottom + fade on the WinForms UI thread: ease-out on enter, pure ease-in on exit."""
        if os.name != "nt" or not self._hwnd:
            return
        try:
            offset_px = 96
            steps = 10
            dt = 0.013
            hwnd = self._hwnd
            for i in range(1, steps + 1):
                t = i / steps
                # Enter: ease-out (fast start, smooth settle). Exit: ease-in ONLY (smooth start, clean drop off).
                eased = 1.0 - (1.0 - t) ** 3 if show else (t ** 2.4)
                a = max(0, min(255, int(round(PHONE_ALPHA * eased)) if show else int(round(PHONE_ALPHA * (1.0 - eased)))))
                yy = int(round(target_y + offset_px * (1.0 - eased))) if show else int(round(target_y + offset_px * eased))
                def _step(a_v=a, y_v=yy):
                    user32.SetLayeredWindowAttributes(hwnd, 0, a_v, LWA_ALPHA)
                    user32.SetWindowPos(hwnd, HWND_TOPMOST, int(target_x), int(y_v), 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
                self._invoke_phone_ui(_step)
                time.sleep(dt)
        except Exception:
            pass

    def _refresh_phone_hwnd(self):
        if os.name != "nt":
            return
        if self._hwnd and user32.IsWindow(self._hwnd):
            return
        try:
            if self._window and getattr(self._window, "native", None) is not None:
                self._hwnd = int(self._window.native.Handle.ToInt32())
        except Exception:
            pass
        if not self._hwnd or not user32.IsWindow(self._hwnd):
            self._hwnd = user32.FindWindowW(None, APP_TITLE) or self._hwnd

    def _do_toggle_phone(self):
        if not self._window or self._phone_animating:
            return
        if not self._visible:
            self._do_toggle_hide()
            return
        self._phone_animating = True
        try:
            self._refresh_phone_hwnd()
            # Anchor is captured ONCE at startup and updated ONLY when the user drags the phone — NEVER overwritten here!
            if self._phone_anchor_xy is None:
                self._phone_anchor_xy = self._clamp_phone_phys_xy(*self._get_phys_xy())
            px, py = self._phone_anchor_xy

            # Resync logical state with real Win32 visibility so a hidden/minimized phone ALWAYS opens on first TAB!
            os_vis = bool(user32.IsWindowVisible(self._hwnd)) if (os.name == "nt" and self._hwnd) else self._phone_visible
            os_min = bool(user32.IsIconic(self._hwnd)) if (os.name == "nt" and self._hwnd) else False
            if self._phone_visible and (not os_vis or os_min):
                self._phone_visible = False

            if self._phone_visible:
                if os.name == "nt" and self._hwnd:
                    hwnd = self._hwnd
                    def _prep_hide():
                        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                        if not (ex & WS_EX_LAYERED):
                            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED)
                    self._invoke_phone_ui(_prep_hide)
                self._animate_phone_transition(False, px, py)
                if os.name == "nt" and self._hwnd:
                    self._refresh_phone_hwnd()
                    hwnd = self._hwnd
                    def _finish_hide():
                        user32.SetLayeredWindowAttributes(hwnd, 0, 0, LWA_ALPHA)
                        try:
                            form_h = getattr(self._window, "native", None)
                            if form_h is not None:
                                form_h.Hide()
                        except Exception:
                            pass
                        user32.ShowWindow(hwnd, SW_HIDE)
                        user32.SetWindowPos(hwnd, HWND_TOPMOST, px, py, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
                    self._invoke_phone_ui(_finish_hide)
                else:
                    self._window.hide()
                self._phone_visible = False
                self._focus_acevo()
                if self._popup_win and self._visible and self._pills_visible and getattr(self._eco, "is_awake", False):
                    pw_ref = self._popup_win
                    threading.Thread(
                        target=lambda: pw_ref.evaluate_js("if(typeof refreshState==='function')refreshState();"),
                        daemon=True,
                    ).start()
            else:
                self._alt_tabbed_out = False
                if os.name == "nt" and self._hwnd:
                    hwnd = self._hwnd
                    def _prep_show():
                        if user32.IsIconic(hwnd):
                            user32.ShowWindow(hwnd, SW_RESTORE)
                        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                        if not (ex & WS_EX_LAYERED):
                            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED)
                        user32.SetLayeredWindowAttributes(hwnd, 0, 0, LWA_ALPHA)
                        user32.SetWindowPos(hwnd, HWND_TOPMOST, px, py + 96, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
                        user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
                    self._invoke_phone_ui(_prep_show)
                else:
                    self._window.show()
                self._phone_visible = True
                _set_window_app_icon(self._hwnd)
                self._animate_phone_transition(True, px, py)
                if os.name == "nt" and self._hwnd:
                    self._refresh_phone_hwnd()
                    hwnd = self._hwnd
                    def _finish_show():
                        user32.SetWindowPos(hwnd, HWND_TOPMOST, px, py, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
                        user32.SetLayeredWindowAttributes(hwnd, 0, PHONE_ALPHA, LWA_ALPHA)
                        if not user32.IsWindowVisible(hwnd):
                            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
                    self._invoke_phone_ui(_finish_show)
                    if not user32.IsWindowVisible(hwnd):
                        try:
                            self._window.show()
                        except Exception:
                            pass
        except Exception as exc:
            self._log_tab_debug(f"ERROR in _do_toggle_phone: {type(exc).__name__}: {exc}")
        finally:
            now_done = time.time()
            self._last_tab_ts = now_done
            self._phone_toggle_grace_until = now_done + 0.75
            self._phone_animating = False

    def close_app(self):
        try:
            if self._window and self._phone_visible and self._visible:
                self._eco.config["window_x"] = self._window.x
                self._eco.config["window_y"] = self._window.y
                self._eco.config["window_w"] = self._window.width
                self._eco.config["window_h"] = self._window.height
        except Exception:
            pass
        try:
            save_json(CONFIG_FILE, self._eco.config)
        except Exception:
            pass
        try:
            self._eco.persist(immediate=True)
        except Exception:
            pass

        # Arm hard-exit timer BEFORE calling any WebView2 destroy() so a UI-thread deadlock can NEVER leave pythonw alive!
        def _force_exit():
            os._exit(0)

        t_kill = threading.Timer(0.65, _force_exit)
        t_kill.daemon = True
        t_kill.start()

        def _cleanup_and_exit():
            try:
                if self._tray:
                    self._tray.stop()
            except Exception:
                pass
            try:
                self._gforce_overlay.stop()
            except Exception:
                pass
            try:
                self._telemetry.close()
            except Exception:
                pass
            for w in (self._circles_win, self._alert_win, self._sign_win, self._popup_win, self._pills_win, self._window):
                if w:
                    try:
                        w.destroy()
                    except Exception:
                        pass
            os._exit(0)

        threading.Thread(target=_cleanup_and_exit, daemon=True).start()
