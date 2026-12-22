import base64
import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import threading
import time

try:
    import webview
except ImportError:
    ctypes.windll.user32.MessageBoxW(
        0,
        "pywebview is required for the AC EVO Smartphone HUD.\n\nOpen Command Prompt and run:\npip install pywebview",
        "AC EVO Eifel Career HUD",
        0x10
    )
    sys.exit(1)

from paths import APP_DIR, bundle_path
os.chdir(APP_DIR)

from bridge import (
    APP_TITLE, PILLS_TITLE, POPUP_TITLE, SIGN_TITLE, ALERT_TITLE, CIRCLES_TITLE, COMPACT_TOP_Y,
    OverlayBridge, get_logical_screen_size, get_wheel_button_mask, is_binding_pressed,
)
from dispatch import DispatchManager
from economy import CareerEconomy
from telemetry import ACEvoTelemetryReader
from tray import SystemTrayIcon

UI_FILE = bundle_path("ui.html")
CSS_FILE = bundle_path("styles.css")
I18N_FILE = bundle_path("i18n.js")
JS_FILE = bundle_path("app.js")

user32 = ctypes.windll.user32
MOD_ALT = 0x0001
MOD_NOREPEAT = 0x4000
VK_TAB = 0x09
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12


def is_acevo_running() -> bool:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq AssettoCorsaEVO.exe", "/NH"],
            creationflags=0x08000000, text=True
        )
        return "AssettoCorsaEVO.exe" in out
    except Exception:
        return False


def start_background_workers(bridge: OverlayBridge):
    def hotkey_worker():
        """Dedicated 25 Hz hotkey & toggle pump thread — isolated so telemetry/I/O can never block TAB."""
        prev_phone_down = False
        prev_hud_down = False
        prev_tab_down = False
        while True:
            try:
                cfg = bridge._eco.config
                alt_down = bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
                ctrl_down = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
                shift_down = bool(user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)

                phone_bind = cfg.get("input_phone_toggle")
                if not isinstance(phone_bind, dict) and cfg.get("wheel_mini_btn", -1) >= 0:
                    phone_bind = {"type": "joy", "code": int(cfg["wheel_mini_btn"]), "label": f"Wheel #{int(cfg['wheel_mini_btn']) + 1}"}
                hud_bind = cfg.get("input_hud_toggle")
                if not isinstance(hud_bind, dict) and cfg.get("wheel_toggle_btn", -1) >= 0:
                    hud_bind = {"type": "joy", "code": int(cfg["wheel_toggle_btn"]), "label": f"Wheel #{int(cfg['wheel_toggle_btn']) + 1}"}

                need_joy = (
                    (isinstance(phone_bind, dict) and phone_bind.get("type") == "joy")
                    or (isinstance(hud_bind, dict) and hud_bind.get("type") == "joy")
                )
                joy_mask = get_wheel_button_mask() if need_joy else 0

                # Universal Phone Toggle (custom Key / Wheel / Gamepad, default TAB)
                if isinstance(phone_bind, dict):
                    is_tab_key = (phone_bind.get("type") == "key" and int(phone_bind.get("code", -1)) == VK_TAB)
                    p_down = is_binding_pressed(phone_bind, joy_mask) and not (is_tab_key and (alt_down or ctrl_down or (shift_down and not isinstance(hud_bind, dict))))
                    if p_down and not prev_phone_down:
                        bridge.toggle_phone()
                    prev_phone_down = p_down
                else:
                    tab_down = bool(user32.GetAsyncKeyState(VK_TAB) & 0x8000)
                    if tab_down and not prev_tab_down and not alt_down and not ctrl_down and not shift_down:
                        bridge.toggle_phone()
                    prev_tab_down = tab_down

                # Universal HUD Toggle (custom Key / Wheel / Gamepad, default Shift+TAB when unbound)
                if isinstance(hud_bind, dict):
                    is_tab_key = (hud_bind.get("type") == "key" and int(hud_bind.get("code", -1)) == VK_TAB)
                    h_down = is_binding_pressed(hud_bind, joy_mask) and not (is_tab_key and (alt_down or ctrl_down))
                    if h_down and not prev_hud_down:
                        bridge.toggle_pills()
                    prev_hud_down = h_down
                else:
                    sh_tab = bool(user32.GetAsyncKeyState(VK_TAB) & 0x8000) and shift_down and not alt_down and not ctrl_down
                    if sh_tab and not prev_hud_down:
                        bridge.toggle_pills()
                    prev_hud_down = sh_tab

                bridge._process_pending_commands()
                if int(time.time() * 4) != getattr(hotkey_worker, "_last_fg_tick", -1):
                    hotkey_worker._last_fg_tick = int(time.time() * 4)
                    bridge._sync_foreground_visibility()
            except Exception as exc:
                try:
                    bridge._log_tab_debug(f"HOTKEY_WORKER ERR: {type(exc).__name__}: {exc}")
                except Exception:
                    pass
            time.sleep(0.04)

    def telemetry_worker():
        last_tick = time.time()
        last_fast = last_tick
        game_seen = False
        while True:
            try:
                tel = bridge._telemetry.poll()
                now = time.time()
                fast_dt = min(0.25, max(0.01, now - last_fast))
                last_fast = now
                if getattr(bridge._eco, "is_awake", True):
                    bridge._eco.poll_speed_signs_fast(tel)
                    bridge._disp.poll_gforce_fast(tel, fast_dt)
                    bridge.update_gforce_overlay(tel)
                else:
                    bridge._gforce_overlay.hide()

                if now - last_tick >= 1.0:
                    dt = now - last_tick
                    last_tick = now
                    bridge._eco.hot_reload_if_changed()
                    if getattr(bridge._eco, "is_awake", True):
                        prev_j = bridge._eco.save.get("active_job")
                        prev_sig = (
                            (prev_j.get("stage"), prev_j.get("hold_kind"), round(float(prev_j.get("hold_sec", 0.0)), 1))
                            if prev_j else None
                        )
                        bridge._eco.tick_economy_and_survival(tel, dt, bridge._disp)
                        cur_j = bridge._eco.save.get("active_job")
                        if cur_j and cur_j.get("stage") in ("pickup", "ready") and (now - getattr(telemetry_worker, "_last_pk_log", 0.0) >= 2.0):
                            telemetry_worker._last_pk_log = now
                            try:
                                import math as _m
                                _cx, _cz = float(tel.coords[0]), float(tel.coords[2])
                                _ox, _oz = float(cur_j.get("origin_x", 0.0)), float(cur_j.get("origin_z", 0.0))
                                _d = _m.hypot(_cx - _ox, _cz - _oz)
                                _pr = bridge._disp._poi_radius(cur_j.get("origin_name", ""), 65.0)
                                _ig = bridge._eco.is_in_garage_ui(tel)
                                _mo = bridge._eco.is_map_open()
                                _oe = bridge._eco.is_on_eifel_map(tel)
                                _st = getattr(bridge._telemetry, "_stale_polls", -1)
                                bridge._log_tab_debug(
                                    f"JOB[{cur_j.get('stage')}] kind={cur_j.get('kind')} orig='{cur_j.get('origin_name')}' "
                                    f"dist={_d:.1f}m/rad={_pr:.1f}m spd={tel.speed_kmh:.1f} "
                                    f"conn={tel.connected} paused={tel.is_paused} gs={tel.graphics_status} stale={_st} pkt={tel.packet_id} "
                                    f"in_gar={_ig} map={_mo} eifel={_oe} sess={tel.session_type} trk='{tel.track}' "
                                    f"hold='{cur_j.get('hold_kind','')}'/{cur_j.get('hold_sec',0)} car='{tel.car_model}'"
                                )
                            except Exception:
                                pass
                        cur_sig = (
                            (cur_j.get("stage"), cur_j.get("hold_kind"), round(float(cur_j.get("hold_sec", 0.0)), 1))
                            if cur_j else None
                        )
                        if cur_sig != prev_sig:
                            bridge.nudge_pills_refresh()
                    if bridge._eco.config.get("auto_close_with_game"):
                        running = is_acevo_running()
                        if running:
                            game_seen = True
                        elif game_seen and not running:
                            bridge.close_app()
                            break
            except Exception as exc:
                now_e = time.time()
                if now_e - getattr(telemetry_worker, "_last_err_ts", 0.0) >= 5.0:
                    telemetry_worker._last_err_ts = now_e
                    try:
                        bridge._log_tab_debug(f"TELEMETRY_WORKER ERR: {type(exc).__name__}: {exc}")
                    except Exception:
                        pass

            time.sleep(max(0.06, 1.0 / bridge._eco.config.get("poll_hz", 15)))

    threading.Thread(target=hotkey_worker, daemon=True).start()
    threading.Thread(target=telemetry_worker, daemon=True).start()


if __name__ == "__main__":
    # Give EVO-RP its own Windows taskbar AppUserModelID and enforce a single running instance
    # so two copies can never fight over TAB, tray icons, HUD windows, or save files!
    if os.name == "nt":
        try:
            _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            _k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            _k32.CreateMutexW.restype = wintypes.HANDLE
            _SINGLE_INSTANCE_MUTEX = _k32.CreateMutexW(None, False, "Local\\EVO_RP_Overlay_SingleInstance")
            if _SINGLE_INSTANCE_MUTEX and ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
                ctypes.windll.user32.MessageBoxW(
                    0,
                    "EVO-RP is already running in the background.\n\nClose the existing instance from the Windows System Tray (or Task Manager: pythonw.exe) before launching a new one.",
                    "EVO-RP Already Running",
                    0x40,
                )
                sys.exit(0)
        except Exception:
            pass
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Siri0728.EVORP.Overlay")
        except Exception:
            pass
    eco = CareerEconomy()
    disp = DispatchManager(eco)
    telemetry = ACEvoTelemetryReader(eco.config)
    bridge = OverlayBridge(eco, disp, telemetry, start_background_workers)
    tray = SystemTrayIcon(bridge)
    bridge._tray = tray
    tray.start()
    cfg = eco.config

    with open(UI_FILE, "r", encoding="utf-8") as f:
        html_src = f.read()
    with open(CSS_FILE, "r", encoding="utf-8") as f:
        css_src = f.read()
    i18n_src = ""
    if os.path.exists(I18N_FILE):
        with open(I18N_FILE, "r", encoding="utf-8") as f:
            i18n_src = f.read()
    with open(JS_FILE, "r", encoding="utf-8") as f:
        js_src = f.read()

    # Inline locally bundled Rajdhani WOFF2 fonts as data URIs so WebView2 works 100% offline
    font_rules = []
    _unicode_ranges = {
        "latin-ext": "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF",
        "latin": "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
    }
    for _w in (400, 500, 600, 700):
        for _sub in ("latin-ext", "latin"):
            _fp = bundle_path(os.path.join("fonts", f"rajdhani-{_w}-{_sub}.woff2"))
            if os.path.exists(_fp):
                with open(_fp, "rb") as _ff:
                    _b64 = base64.b64encode(_ff.read()).decode("ascii")
                font_rules.append(
                    f"@font-face{{font-family:'Rajdhani';font-style:normal;font-weight:{_w};"
                    f"font-display:swap;src:url(data:font/woff2;base64,{_b64}) format('woff2');"
                    f"unicode-range:{_unicode_ranges[_sub]};}}"
                )
    if font_rules:
        css_src = "\n".join(font_rules) + "\n" + css_src

    html_base = html_src.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css_src}\n</style>").replace('<script src="i18n.js"></script>', f"<script>\n{i18n_src}\n</script>")
    _icon_png = bundle_path("evo-rp icon.png")
    if os.path.exists(_icon_png):
        try:
            with open(_icon_png, "rb") as _icf:
                _ic_b64 = base64.b64encode(_icf.read()).decode("ascii")
            html_base = html_base.replace('src="evo-rp icon.png"', f'src="data:image/png;base64,{_ic_b64}"')
        except Exception:
            pass
    pills_html = html_base.replace('<head>', '<head><script>document.documentElement.classList.add("compact");</script>').replace('<script src="app.js"></script>', f"<script>window.HUD_MODE='pills';</script>\n<script>\n{js_src}\n</script>")
    popup_html = html_base.replace('<head>', '<head><script>document.documentElement.classList.add("popup-mode");</script>').replace('<script src="app.js"></script>', f"<script>window.HUD_MODE='popup';</script>\n<script>\n{js_src}\n</script>")
    sign_html = html_base.replace('<head>', '<head><script>document.documentElement.classList.add("sign-mode");</script>').replace('<script src="app.js"></script>', f"<script>window.HUD_MODE='sign';</script>\n<script>\n{js_src}\n</script>")
    alert_html = html_base.replace('<head>', '<head><script>document.documentElement.classList.add("alert-mode");</script>').replace('<script src="app.js"></script>', f"<script>window.HUD_MODE='alert';</script>\n<script>\n{js_src}\n</script>")
    circles_html = html_base.replace('<head>', '<head><script>document.documentElement.classList.add("circles-mode");</script>').replace('<script src="app.js"></script>', f"<script>window.HUD_MODE='circles';</script>\n<script>\n{js_src}\n</script>")
    phone_html = html_base.replace('<script src="app.js"></script>', f"<script>window.HUD_MODE='phone';</script>\n<script>\n{js_src}\n</script>")

    sw, sh = get_logical_screen_size(0)
    safe_x = max(0, int(cfg.get("hud_safe_x", 0)))
    safe_y = max(0, int(cfg.get("hud_safe_y", 0)))
    init_pill_w = 340
    init_pill_y = int(cfg.get("pills_y", COMPACT_TOP_Y)) + safe_y
    if cfg.get("pills_align") == "left" and cfg.get("pills_x") is not None:
        init_pill_x = max(0, min(sw - init_pill_w, int(cfg["pills_x"]) + safe_x))
    else:
        init_pill_x = max(12, sw - init_pill_w - int(cfg.get("pills_right_gap", 16)) - safe_x)

    # Window 1: Always-visible compact transparent HUD + Mission Card + Under-HUD Notifications (hidden until styled!)
    pills_win = webview.create_window(
        PILLS_TITLE,
        html=pills_html,
        js_api=bridge,
        x=init_pill_x,
        y=init_pill_y,
        width=init_pill_w,
        height=110,
        min_size=(120, 32),
        frameless=True,
        shadow=False,
        transparent=True,
        hidden=True,
        on_top=True,
        easy_drag=False,
        background_color="#010203"
    )

    # Window 2: Dedicated natively clickable under-HUD Service Action Popup (hidden until triggered!)
    popup_win = webview.create_window(
        POPUP_TITLE,
        html=popup_html,
        js_api=bridge,
        x=max(12, sw - 380 - 16),
        y=init_pill_y + 120,
        width=380,
        height=96,
        min_size=(200, 54),
        frameless=True,
        shadow=False,
        transparent=False,
        hidden=True,
        on_top=True,
        easy_drag=False,
        background_color="#17161B"
    )

    # Window 3: German Speed Limit Sign above AC EVO speedometer (hidden until triggered!)
    sign_win = webview.create_window(
        SIGN_TITLE,
        html=sign_html,
        js_api=bridge,
        x=max(0, min(sw - 184, sw - int(cfg.get("sign_right", 190)) - safe_x - 148)),
        y=max(0, min(sh - 184, sh - int(cfg.get("sign_bottom", 175)) - safe_y - 148)),
        width=184,
        height=184,
        min_size=(160, 160),
        frameless=True,
        shadow=False,
        transparent=True,
        hidden=True,
        on_top=True,
        easy_drag=False,
        background_color="#010203"
    )

    # Window 4: Center-Screen Anti-Radar Speed Camera Bar (separate layer, hidden until triggered!)
    alert_win = webview.create_window(
        ALERT_TITLE,
        html=alert_html,
        js_api=bridge,
        x=max(0, int((sw - 280) // 2)),
        y=max(8, int(sh * 0.05) + safe_y // 2),
        width=280,
        height=68,
        min_size=(160, 56),
        frameless=True,
        shadow=False,
        transparent=True,
        hidden=True,
        on_top=True,
        easy_drag=False,
        background_color="#010203"
    )

    # Window 4b: Center-Screen Feedback Circles (separate dedicated layer, own position sliders!)
    circles_win = webview.create_window(
        CIRCLES_TITLE,
        html=circles_html,
        js_api=bridge,
        x=max(0, int((sw - 156) // 2)),
        y=max(8, int(sh * 0.05) + safe_y // 2 + 76),
        width=156,
        height=84,
        min_size=(120, 72),
        frameless=True,
        shadow=False,
        transparent=True,
        hidden=True,
        on_top=True,
        easy_drag=False,
        background_color="#010203"
    )

    # Window 5: Toggleable 9:16 Smartphone HUD (hidden until fully styled & positioned — zero startup flash!)
    init_phone_w = max(450, int(cfg.get("window_w", 450)))
    init_phone_h = max(790, int(cfg.get("window_h", 790)))
    init_phone_x = max(0, min(max(40, sw - 220), int(cfg.get("window_x", 60))))
    init_phone_y = max(0, min(max(40, sh - 240), int(cfg.get("window_y", 60))))
    phone_win = webview.create_window(
        APP_TITLE,
        html=phone_html,
        js_api=bridge,
        x=init_phone_x,
        y=init_phone_y,
        width=init_phone_w,
        height=init_phone_h,
        min_size=(360, 520),
        frameless=True,
        shadow=False,
        transparent=False,
        hidden=True,
        on_top=True,
        easy_drag=False,
        background_color="#080709"
    )
    webview.start(bridge._attach_windows, (phone_win, pills_win, popup_win, sign_win, alert_win, None, circles_win))
