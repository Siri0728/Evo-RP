"""Native Win32 per-pixel alpha (UpdateLayeredWindow + GDI+) 1G G-Force Meter HUD.

Renders a crisp anti-aliased G-force circle with:
- 100% transparent exterior (zero shadows, zero box artifacts)
- 10% opaque black circular backdrop (alpha = 26/255)
- 100% opaque lines, ticks, threshold ring, vector line, and moving dot (alpha = 255/255)
"""

import ctypes
from ctypes import wintypes
import math
import os
import threading
import time

# 32-bit premultiplied ARGB pixel format for GDI+ -> UpdateLayeredWindow (AC_SRC_ALPHA)
PIXEL_FORMAT_32BPP_PARGB = 0x000E200B
SMOOTHING_MODE_ANTIALIAS = 4
UNIT_PIXEL = 2
DASH_STYLE_DASH = 1
LINE_CAP_ROUND = 2

WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
PM_REMOVE = 0x0001
WM_QUIT = 0x0012

# ARGB 32-bit colors (0xAARRGGBB)
COL_BG_10PCT = 0x1A000000       # 10% opaque black (26/255 = 10.2%)
COL_RING_1G = 0x59FFFFFF        # 35% opaque thin white outer 1G reference ring
COL_WHITE = 0xFFFFFFFF          # 100% opaque pure white
COL_YELLOW = 0xFFFFE600         # 100% opaque threshold yellow
COL_WARN_DOT = 0xFFFACC15       # 100% opaque warning amber-yellow
COL_RED = 0xFFFF2438            # 100% opaque over-limit red
COL_RED_DOT = 0xFFFF3B4E        # 100% opaque over-limit dot red
COL_GREEN_HIT = 0xFF4ADE80      # 100% opaque daredevil hit bright green


class _GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ("GdiplusVersion", wintypes.UINT),
        ("DebugEventCallback", ctypes.c_void_p),
        ("SuppressBackgroundThread", wintypes.BOOL),
        ("SuppressExternalCodecs", wintypes.BOOL),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_byte),
        ("BlendFlags", ctypes.c_byte),
        ("SourceConstantAlpha", ctypes.c_byte),
        ("AlphaFormat", ctypes.c_byte),
    ]


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class _WNDCLASSW(ctypes.Structure):
    _WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", _WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


def _setup_gdiplus():
    gdiplus = ctypes.WinDLL("gdiplus")
    gdiplus.GdiplusStartup.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(_GdiplusStartupInput), ctypes.c_void_p]
    gdiplus.GdiplusStartup.restype = ctypes.c_int
    gdiplus.GdiplusShutdown.argtypes = [ctypes.c_void_p]
    gdiplus.GdiplusShutdown.restype = None
    gdiplus.GdipCreateBitmapFromScan0.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    gdiplus.GdipCreateBitmapFromScan0.restype = ctypes.c_int
    gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]
    gdiplus.GdipDisposeImage.restype = ctypes.c_int
    gdiplus.GdipGetImageGraphicsContext.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    gdiplus.GdipGetImageGraphicsContext.restype = ctypes.c_int
    gdiplus.GdipDeleteGraphics.argtypes = [ctypes.c_void_p]
    gdiplus.GdipDeleteGraphics.restype = ctypes.c_int
    gdiplus.GdipSetSmoothingMode.argtypes = [ctypes.c_void_p, ctypes.c_int]
    gdiplus.GdipSetSmoothingMode.restype = ctypes.c_int
    gdiplus.GdipGraphicsClear.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    gdiplus.GdipGraphicsClear.restype = ctypes.c_int
    gdiplus.GdipCreateSolidFill.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    gdiplus.GdipCreateSolidFill.restype = ctypes.c_int
    gdiplus.GdipDeleteBrush.argtypes = [ctypes.c_void_p]
    gdiplus.GdipDeleteBrush.restype = ctypes.c_int
    gdiplus.GdipCreatePen1.argtypes = [ctypes.c_uint32, ctypes.c_float, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
    gdiplus.GdipCreatePen1.restype = ctypes.c_int
    gdiplus.GdipDeletePen.argtypes = [ctypes.c_void_p]
    gdiplus.GdipDeletePen.restype = ctypes.c_int
    gdiplus.GdipSetPenDashStyle.argtypes = [ctypes.c_void_p, ctypes.c_int]
    gdiplus.GdipSetPenDashStyle.restype = ctypes.c_int
    gdiplus.GdipSetPenDashArray.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_int]
    gdiplus.GdipSetPenDashArray.restype = ctypes.c_int
    gdiplus.GdipSetPenLineCap197819.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdiplus.GdipSetPenLineCap197819.restype = ctypes.c_int
    gdiplus.GdipFillEllipse.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
    gdiplus.GdipFillEllipse.restype = ctypes.c_int
    gdiplus.GdipDrawEllipse.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
    gdiplus.GdipDrawEllipse.restype = ctypes.c_int
    gdiplus.GdipDrawLine.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
    gdiplus.GdipDrawLine.restype = ctypes.c_int
    return gdiplus


def draw_gforce_to_graphics(gdiplus, gfx, size_px: int, lat_g: float, lon_g: float, mag_g: float, threshold_g: float, mode: str):
    """Draws the 1G meter onto a premultiplied-alpha GDI+ Graphics surface (10% black bg, 100% opaque lines & dot)."""
    s = float(size_px) / 120.0
    cx = 60.0 * s
    cy = 60.0 * s
    r_1g = 36.0 * s

    gdiplus.GdipGraphicsClear(gfx, 0x00000000)

    # 1. 10% opaque black circular backdrop (inside 1G ring only)
    bg_brush = ctypes.c_void_p()
    gdiplus.GdipCreateSolidFill(COL_BG_10PCT, ctypes.byref(bg_brush))
    gdiplus.GdipFillEllipse(gfx, bg_brush, cx - r_1g, cy - r_1g, r_1g * 2.0, r_1g * 2.0)
    gdiplus.GdipDeleteBrush(bg_brush)

    # 2. Thin semi-transparent 1G outer circle (no axis lines or ticks — ultra clean!)
    ring_pen = ctypes.c_void_p()
    gdiplus.GdipCreatePen1(COL_RING_1G, max(1.0, 1.2 * s), UNIT_PIXEL, ctypes.byref(ring_pen))
    gdiplus.GdipDrawEllipse(gfx, ring_pen, cx - r_1g, cy - r_1g, r_1g * 2.0, r_1g * 2.0)
    gdiplus.GdipDeletePen(ring_pen)

    # 3. 100% opaque color-coded threshold / target ring
    thr = max(0.1, float(threshold_g or 0.6))
    rad_g = float(mag_g if mag_g is not None else math.hypot(lat_g, lon_g))
    thr_r = max(6.0, min(48.0, thr * 36.0)) * s

    is_target = (mode == "target")
    is_hit = is_target and (rad_g >= thr)
    is_over = (not is_target) and (rad_g > thr)
    is_warn = (not is_target) and (not is_over) and (rad_g >= thr - 0.05)

    if is_target:
        # Daredevil target: crisp white when not hit, green when hit, identical width & dash pattern in both states!
        thr_col = COL_GREEN_HIT if is_hit else COL_WHITE
        thr_w = 2.6 * s
    elif is_over:
        thr_col = COL_RED
        thr_w = 3.0 * s
    elif is_warn:
        thr_col = COL_YELLOW
        thr_w = 2.8 * s
    else:
        thr_col = COL_YELLOW
        thr_w = 2.5 * s

    thr_pen = ctypes.c_void_p()
    gdiplus.GdipCreatePen1(thr_col, max(1.6, thr_w), UNIT_PIXEL, ctypes.byref(thr_pen))
    if is_target:
        dash_arr = (ctypes.c_float * 2)(3.2, 2.2)
        gdiplus.GdipSetPenDashArray(thr_pen, dash_arr, 2)
    gdiplus.GdipDrawEllipse(gfx, thr_pen, cx - thr_r, cy - thr_r, thr_r * 2.0, thr_r * 2.0)
    gdiplus.GdipDeletePen(thr_pen)

    # 5. Moving G-vector line + 100% opaque dot (allowed to exceed the 1G ring cleanly!)
    gx = float(lat_g) * 36.0
    gy = float(lon_g) * 36.0
    vec_len = math.hypot(gx, gy)
    if vec_len > 53.0:
        gx = (gx / vec_len) * 53.0
        gy = (gy / vec_len) * 53.0
    dx = cx + gx * s
    dy = cy + gy * s

    if vec_len > 0.4:
        vec_pen = ctypes.c_void_p()
        gdiplus.GdipCreatePen1(COL_WHITE, max(1.4, 2.0 * s), UNIT_PIXEL, ctypes.byref(vec_pen))
        gdiplus.GdipSetPenLineCap197819(vec_pen, LINE_CAP_ROUND, LINE_CAP_ROUND, 0)
        gdiplus.GdipDrawLine(gfx, vec_pen, cx, cy, dx, dy)
        gdiplus.GdipDeletePen(vec_pen)

    if is_hit:
        dot_col = COL_GREEN_HIT
    elif is_over:
        dot_col = COL_RED_DOT
    elif is_warn:
        dot_col = COL_WARN_DOT
    else:
        dot_col = COL_WHITE

    dot_r = 4.8 * s
    dot_brush = ctypes.c_void_p()
    gdiplus.GdipCreateSolidFill(dot_col, ctypes.byref(dot_brush))
    gdiplus.GdipFillEllipse(gfx, dot_brush, dx - dot_r, dy - dot_r, dot_r * 2.0, dot_r * 2.0)
    gdiplus.GdipDeleteBrush(dot_brush)


class NativeGForceOverlay:
    """Dedicated Win32 per-pixel alpha layered window for the 1G G-Force Meter."""

    def __init__(self, logical_size: int = 136):
        self._logical_size = int(logical_size)
        self._lock = threading.Lock()
        self._stop = False
        self._hwnd = 0
        self._state = {
            "visible": False,
            "lat_g": 0.0,
            "lon_g": 0.0,
            "mag_g": 0.0,
            "threshold_g": 0.6,
            "mode": "limit",
            "x": 0,
            "y": 0,
            "phys_xy": False,
        }
        self._dirty = True
        self._thread = None

    @property
    def hwnd(self) -> int:
        return self._hwnd

    def start(self):
        if os.name != "nt" or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="EvoRP-GForceHUD", daemon=True)
        self._thread.start()

    def update(self, visible: bool, lat_g: float = 0.0, lon_g: float = 0.0, mag_g: float = 0.0,
               threshold_g: float = 0.6, mode: str = "limit", x: int | None = None, y: int | None = None,
               phys_xy: bool = False):
        with self._lock:
            st = self._state
            changed = (
                st["visible"] != bool(visible)
                or abs(st["lat_g"] - float(lat_g)) > 0.002
                or abs(st["lon_g"] - float(lon_g)) > 0.002
                or abs(st["mag_g"] - float(mag_g)) > 0.002
                or abs(st["threshold_g"] - float(threshold_g)) > 0.005
                or st["mode"] != str(mode)
                or st["phys_xy"] != bool(phys_xy)
            )
            st["visible"] = bool(visible)
            st["lat_g"] = float(lat_g)
            st["lon_g"] = float(lon_g)
            st["mag_g"] = float(mag_g)
            st["threshold_g"] = float(threshold_g)
            st["mode"] = str(mode)
            st["phys_xy"] = bool(phys_xy)
            if x is not None and int(x) != st["x"]:
                st["x"] = int(x)
                changed = True
            if y is not None and int(y) != st["y"]:
                st["y"] = int(y)
                changed = True
            if changed:
                self._dirty = True

    def set_position(self, x: int, y: int, phys_xy: bool = False):
        with self._lock:
            if int(x) != self._state["x"] or int(y) != self._state["y"] or self._state["phys_xy"] != bool(phys_xy):
                self._state["x"] = int(x)
                self._state["y"] = int(y)
                self._state["phys_xy"] = bool(phys_xy)
                self._dirty = True

    @property
    def pixel_size(self) -> int:
        try:
            dpi = int(ctypes.windll.user32.GetDpiForSystem() or 96)
        except Exception:
            dpi = 96
        return int(round(self._logical_size * max(1.0, dpi / 96.0)))

    def hide(self):
        with self._lock:
            if self._state["visible"]:
                self._state["visible"] = False
                self._dirty = True

    def stop(self):
        self._stop = True
        t = self._thread
        if t is not None and t.is_alive():
            try:
                t.join(timeout=0.5)
            except Exception:
                pass
        self._thread = None

    def _run(self):
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            gdiplus = _setup_gdiplus()

            kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
            kernel32.GetModuleHandleW.restype = wintypes.HMODULE
            user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.DefWindowProcW.restype = ctypes.c_ssize_t
            user32.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASSW)]
            user32.RegisterClassW.restype = wintypes.ATOM
            user32.CreateWindowExW.argtypes = [
                wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
            ]
            user32.CreateWindowExW.restype = wintypes.HWND
            user32.GetDC.argtypes = [wintypes.HWND]
            user32.GetDC.restype = wintypes.HDC
            user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
            user32.ReleaseDC.restype = ctypes.c_int
            user32.UpdateLayeredWindow.argtypes = [
                wintypes.HWND, wintypes.HDC, ctypes.POINTER(_POINT), ctypes.POINTER(_SIZE),
                wintypes.HDC, ctypes.POINTER(_POINT), wintypes.COLORREF,
                ctypes.POINTER(_BLENDFUNCTION), wintypes.DWORD,
            ]
            user32.UpdateLayeredWindow.restype = wintypes.BOOL
            user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.ShowWindow.restype = wintypes.BOOL
            user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
            user32.SetWindowPos.restype = wintypes.BOOL
            user32.DestroyWindow.argtypes = [wintypes.HWND]
            user32.DestroyWindow.restype = wintypes.BOOL
            user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
            user32.PeekMessageW.restype = wintypes.BOOL
            user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
            user32.TranslateMessage.restype = wintypes.BOOL
            user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
            user32.DispatchMessageW.restype = ctypes.c_ssize_t
            gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
            gdi32.CreateCompatibleDC.restype = wintypes.HDC
            gdi32.DeleteDC.argtypes = [wintypes.HDC]
            gdi32.DeleteDC.restype = wintypes.BOOL
            gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
            gdi32.SelectObject.restype = wintypes.HGDIOBJ
            gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
            gdi32.DeleteObject.restype = wintypes.BOOL
            gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
            gdi32.CreateDIBSection.restype = wintypes.HBITMAP

            token = ctypes.c_void_p()
            si = _GdiplusStartupInput(1, None, False, False)
            if gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(si), None) != 0:
                return

            def _wndproc(hwnd, msg, wp, lp):
                return user32.DefWindowProcW(hwnd, msg, wp, lp)

            wndproc_cb = _WNDCLASSW._WNDPROC(_wndproc)
            hinst = kernel32.GetModuleHandleW(None)
            cls_name = f"EvoRPGForceOverlay_{os.getpid()}"
            wc = _WNDCLASSW()
            wc.lpfnWndProc = wndproc_cb
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassW(ctypes.byref(wc))

            dpi = 96
            try:
                dpi = int(user32.GetDpiForSystem() or 96)
            except Exception:
                dpi = 96
            scale = max(1.0, dpi / 96.0)
            size_px = int(round(self._logical_size * scale))

            ex_style = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
            hwnd = user32.CreateWindowExW(
                ex_style, cls_name, "ASSETTO CORSA EVO 0.10 // EIFEL GFORCE METER",
                WS_POPUP, 0, 0, size_px, size_px, None, None, hinst, None
            )
            if not hwnd:
                gdiplus.GdiplusShutdown(token)
                return
            self._hwnd = int(hwnd)

            bmi = _BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
            bmi.biWidth = size_px
            bmi.biHeight = -size_px
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            bmi.biCompression = 0

            hdc_scr = user32.GetDC(0)
            hdc_mem = gdi32.CreateCompatibleDC(hdc_scr)
            bits = ctypes.c_void_p()
            hbmp = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
            old_bmp = gdi32.SelectObject(hdc_mem, hbmp)

            gdip_bmp = ctypes.c_void_p()
            gdiplus.GdipCreateBitmapFromScan0(size_px, size_px, size_px * 4, PIXEL_FORMAT_32BPP_PARGB, bits, ctypes.byref(gdip_bmp))
            gfx = ctypes.c_void_p()
            gdiplus.GdipGetImageGraphicsContext(gdip_bmp, ctypes.byref(gfx))
            gdiplus.GdipSetSmoothingMode(gfx, SMOOTHING_MODE_ANTIALIAS)

            blend = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
            pt_src = _POINT(0, 0)
            sz = _SIZE(size_px, size_px)
            msg = wintypes.MSG()
            is_shown = False

            try:
                while not self._stop:
                    while user32.PeekMessageW(ctypes.byref(msg), hwnd, 0, 0, PM_REMOVE):
                        if msg.message == WM_QUIT:
                            self._stop = True
                            break
                        user32.TranslateMessage(ctypes.byref(msg))
                        user32.DispatchMessageW(ctypes.byref(msg))

                    with self._lock:
                        dirty = self._dirty
                        self._dirty = False
                        st = dict(self._state)

                    if dirty:
                        if st["visible"]:
                            draw_gforce_to_graphics(
                                gdiplus, gfx, size_px,
                                st["lat_g"], st["lon_g"], st["mag_g"],
                                st["threshold_g"], st["mode"],
                            )
                            if st.get("phys_xy"):
                                pt_dst = _POINT(int(st["x"]), int(st["y"]))
                            else:
                                pt_dst = _POINT(int(round(st["x"] * scale)), int(round(st["y"] * scale)))
                            user32.UpdateLayeredWindow(
                                hwnd, hdc_scr, ctypes.byref(pt_dst), ctypes.byref(sz),
                                hdc_mem, ctypes.byref(pt_src), 0, ctypes.byref(blend), ULW_ALPHA
                            )
                            if not is_shown:
                                user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
                                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
                                is_shown = True
                        else:
                            if is_shown:
                                user32.ShowWindow(hwnd, SW_HIDE)
                                is_shown = False

                    time.sleep(0.035 if is_shown else 0.12)
            finally:
                gdiplus.GdipDeleteGraphics(gfx)
                gdiplus.GdipDisposeImage(gdip_bmp)
                gdi32.SelectObject(hdc_mem, old_bmp)
                gdi32.DeleteObject(hbmp)
                gdi32.DeleteDC(hdc_mem)
                user32.ReleaseDC(0, hdc_scr)
                user32.DestroyWindow(hwnd)
                user32.UnregisterClassW(cls_name, hinst)
                self._hwnd = 0
                gdiplus.GdiplusShutdown(token)
        except Exception:
            self._hwnd = 0
