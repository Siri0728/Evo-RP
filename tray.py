"""Lightweight Windows System Tray icon for EVO-RP (zero third-party dependencies).

Shows the EVO-RP motorsport emblem next to the Windows clock so you always know
the overlay is running without cluttering Alt+Tab or the taskbar.
Double-click toggles the Phone; right-click opens a quick menu.
"""

import ctypes
from ctypes import wintypes
import os
import threading

from paths import APP_NAME, APP_VERSION, bundle_path

if os.name == "nt":
    user32 = ctypes.windll.user32
    shell32 = ctypes.windll.shell32
    kernel32 = ctypes.windll.kernel32

    WM_USER = 0x0400
    WM_TRAYICON = WM_USER + 20
    WM_COMMAND = 0x0111
    WM_DESTROY = 0x0002
    WM_CLOSE = 0x0010
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205

    NIM_ADD = 0x00000000
    NIM_DELETE = 0x00000002
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004

    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x0010
    LR_DEFAULTSIZE = 0x0040
    IDI_APPLICATION = 32512

    MF_STRING = 0x00000000
    MF_SEPARATOR = 0x00000800
    TPM_RIGHTBUTTON = 0x0002
    TPM_NONOTIFY = 0x0080
    TPM_RETURNCMD = 0x0100

    CMD_PHONE = 1001
    CMD_HUD = 1002
    CMD_DATA = 1003
    CMD_ADMIN = 1005
    CMD_EXIT = 1004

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

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("hWnd", wintypes.HWND),
            ("uID", wintypes.UINT),
            ("uFlags", wintypes.UINT),
            ("uCallbackMessage", wintypes.UINT),
            ("hIcon", wintypes.HICON),
            ("szTip", wintypes.WCHAR * 128),
        ]

    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = ctypes.c_ssize_t


class SystemTrayIcon:
    """Runs a native Win32 notification-area icon on a dedicated daemon thread."""

    def __init__(self, bridge):
        self._bridge = bridge
        self._hwnd = 0
        self._hicon = 0
        self._thread = None
        self._wndproc = None
        self._running = False

    def start(self):
        if os.name != "nt" or self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if os.name == "nt" and self._hwnd:
            try:
                user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass

    def _show_menu(self, hwnd):
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        user32.AppendMenuW(menu, MF_STRING, CMD_PHONE, "Show / Hide Phone (TAB)")
        user32.AppendMenuW(menu, MF_STRING, CMD_HUD, "Show / Hide Driving HUD")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, CMD_DATA, "Open Save Folder")
        user32.AppendMenuW(menu, MF_STRING, CMD_ADMIN, "Open Admin Panel")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, CMD_EXIT, "Exit EVO-RP")

        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(hwnd)
        cmd = user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_NONOTIFY | TPM_RETURNCMD, pt.x, pt.y, 0, hwnd, None)
        user32.DestroyMenu(menu)

        if cmd == CMD_PHONE:
            self._bridge.toggle_phone()
        elif cmd == CMD_HUD:
            self._bridge.toggle_pills()
        elif cmd == CMD_DATA:
            self._bridge.open_data_folder()
        elif cmd == CMD_ADMIN:
            self._bridge.open_admin_panel()
        elif cmd == CMD_EXIT:
            self._bridge.close_app()

    def _run(self):
        try:
            hinst = kernel32.GetModuleHandleW(None)
            cls_name = f"EVORPTrayWindow_{os.getpid()}"

            def _proc(hwnd, msg, wp, lp):
                if msg == WM_TRAYICON:
                    if lp == WM_LBUTTONDBLCLK:
                        self._bridge.toggle_phone()
                        return 0
                    if lp == WM_RBUTTONUP:
                        self._show_menu(hwnd)
                        return 0
                elif msg == WM_CLOSE:
                    user32.DestroyWindow(hwnd)
                    return 0
                elif msg == WM_DESTROY:
                    user32.PostQuitMessage(0)
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wp, lp)

            self._wndproc = WNDPROC(_proc)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._wndproc
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassW(ctypes.byref(wc))

            hwnd = user32.CreateWindowExW(0, cls_name, cls_name, 0, 0, 0, 0, 0, 0, 0, hinst, None)
            if not hwnd:
                return
            self._hwnd = hwnd

            ico_path = bundle_path("evo_rp.ico")
            hicon = 0
            if os.path.exists(ico_path):
                hicon = user32.LoadImageW(0, ico_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            if not hicon:
                hicon = user32.LoadIconW(0, ctypes.cast(IDI_APPLICATION, wintypes.LPCWSTR))
            self._hicon = hicon

            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = hwnd
            nid.uID = 1
            nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAYICON
            nid.hIcon = hicon
            nid.szTip = f"{APP_NAME} v{APP_VERSION} — Running (Double-click: Phone)"[:127]
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

            msg = wintypes.MSG()
            while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            if hicon and os.path.exists(ico_path):
                user32.DestroyIcon(hicon)
        except Exception:
            pass
