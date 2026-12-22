"""EVO-RP Standalone Debug Tool & UI Element Gallery (pywebview, zero console window).

Features:
- Tab 1 (Live Diagnostics): Read-only live AC EVO SHM telemetry, speed/off-road/camera inspector,
  active job pickup/ready/dropoff gate checklist, and live tail of tab_debug.log.
- Tab 2 (UI Element Gallery): Renders EVERY real HUD / popup / notification / alert element using the
  exact styles.css & Rajdhani fonts, with exact DOM ID, variants, Replay Animation, Background & Scale
  switchers, live NativeGForceOverlay preview, and structured Note/Copy export.
"""

import base64
import ctypes
import json
import math
import os
import sys
import time

try:
    import webview
except ImportError:
    ctypes.windll.user32.MessageBoxW(
        0,
        "pywebview is required for the EVO-RP Debug Tool.\n\npip install pywebview",
        "EVO-RP Debug Tool",
        0x10,
    )
    sys.exit(1)

from paths import APP_DIR, APP_VERSION, DATA_DIR, bundle_path
os.chdir(APP_DIR)

# Ensure debug tool NEVER writes to user's save slots or config.json
import economy as _eco_mod
_REAL_SAVE_JSON = _eco_mod.save_json
_eco_mod.save_json = lambda *a, **k: None

from bridge import _copy_to_clipboard_win32, get_logical_screen_size
from dispatch import DispatchManager
from economy import CONFIG_FILE, CareerEconomy, _point_in_polygon
from eifel_world import BTG_GATE_XZ
from gforce_hud import NativeGForceOverlay
from telemetry import ACEvoTelemetryReader

HTML_FILE = bundle_path("debug_tool.html")
CSS_FILE = bundle_path("styles.css")
DEBUG_LOG_FILE = os.path.join(DATA_DIR, "tab_debug.log")


def _read_json_ro(path: str, default):
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def _load_active_save_ro() -> tuple[int, dict]:
    """Reads the most recently modified save_slot_*.json strictly read-only."""
    best_slot = 0
    best_ts = -1.0
    best_data = {}
    for s in (1, 2, 3):
        p = os.path.join(DATA_DIR, f"save_slot_{s}.json")
        try:
            if os.path.exists(p):
                mt = os.path.getmtime(p)
                if mt > best_ts:
                    best_ts = mt
                    best_slot = s
                    with open(p, "r", encoding="utf-8") as f:
                        best_data = json.load(f)
        except Exception:
            pass
    return best_slot, best_data


class DebugToolBridge:
    def __init__(self):
        cfg = _read_json_ro(CONFIG_FILE, {})
        self._eco = CareerEconomy()
        if isinstance(cfg, dict):
            self._eco.config.update(cfg)
        self._eco.persist = lambda *a, **k: None
        self._disp = DispatchManager(self._eco)
        self._tel = ACEvoTelemetryReader(self._eco.config)
        self._gforce = NativeGForceOverlay(logical_size=136)
        self._gforce_started = False
        self._gforce_live_on = False
        self._last_save_poll = 0.0
        self._cached_slot = 0
        self._cached_save = {}

    def _refresh_save_ro(self):
        now = time.time()
        if now - self._last_save_poll >= 1.0:
            self._last_save_poll = now
            self._cached_slot, self._cached_save = _load_active_save_ro()
            if isinstance(self._cached_save, dict) and self._cached_save:
                self._eco.save = self._cached_save

    def get_snapshot(self) -> dict:
        self._refresh_save_ro()
        tel = self._tel.poll()
        cx, cy, cz = (float(tel.coords[0]), float(tel.coords[1]), float(tel.coords[2])) if tel.coords else (0.0, 0.0, 0.0)
        has_pos = math.hypot(cx, cz) > 10.0

        # Active town zone check
        town_name = ""
        town_lim = 0
        if has_pos:
            for t in self._eco.town_zones:
                poly = t.get("polygon")
                hit = (
                    _point_in_polygon(cx, cz, poly)
                    if isinstance(poly, list) and len(poly) >= 3
                    else math.hypot(cx - float(t.get("x", 0.0)), cz - float(t.get("z", 0.0))) <= float(t.get("r", 0.0))
                )
                if hit:
                    town_name = t.get("name", "Zone")
                    town_lim = int(t.get("limit", 50))
                    break

        # Nearest speed sign
        near_sign = None
        if has_pos:
            best_sd = 999999.0
            for sg in self._eco.speed_signs:
                d = math.hypot(cx - float(sg["x"]), cz - float(sg["z"]))
                if d < best_sd:
                    best_sd = d
                    near_sign = {
                        "limit": int(sg.get("limit", 0)),
                        "dist_m": round(d, 1),
                        "yaw": sg.get("yaw"),
                    }

        # Nearest speed camera (and whether blocked by TF gate zone)
        near_cam = None
        if has_pos:
            best_cd = 999999.0
            for cm in self._eco.camera_spots:
                d = math.hypot(cx - float(cm["x"]), cz - float(cm["z"]))
                if d < best_cd:
                    best_cd = d
                    d_tf = math.hypot(float(cm["x"]) - BTG_GATE_XZ[0], float(cm["z"]) - BTG_GATE_XZ[1])
                    near_cam = {
                        "name": cm.get("name", cm.get("id", "cam")),
                        "limit": int(cm.get("limit", 50)),
                        "dist_m": round(d, 1),
                        "tf_blocked": bool(d_tf <= 140.0),
                        "tf_dist_m": round(d_tf, 1),
                    }

        # Off-road check
        dirty_vals = [round(float(d), 3) for d in (tel.tyre_dirty or [0.0, 0.0, 0.0, 0.0])]
        avg_d = sum(dirty_vals) / 4.0
        off_paved = bool(self._eco._is_off_paved_telemetry(tel)) if tel.connected else False

        # Computed limit
        on_eifel = bool(self._eco.is_on_eifel_map(tel)) if tel.connected else False
        est_lim = 0
        if on_eifel and not off_paved:
            est_lim = town_lim if town_name else int(self._eco.default_country_limit)

        # Active job inspection & exact pickup/ready checklist
        job = self._cached_save.get("active_job") if isinstance(self._cached_save, dict) else None
        job_info = None
        if isinstance(job, dict):
            ox, oz = float(job.get("origin_x", 0.0)), float(job.get("origin_z", 0.0))
            dx, dz = float(job.get("dest_x", 0.0)), float(job.get("dest_z", 0.0))
            pick_rad = self._disp._poi_radius(job.get("origin_name", ""), 65.0)
            dest_rad = self._disp._poi_radius(job.get("dest_name", ""), 65.0)
            d_orig = math.hypot(cx - ox, cz - oz) if has_pos else -1.0
            d_dest = math.hypot(cx - dx, cz - dz) if has_pos else -1.0
            stage = job.get("stage", "pickup")
            in_circuit = bool(
                self._cached_save.get("active_daily_race") is not None
                or (tel.connected and (tel.session_type == 2 or not on_eifel))
            )
            job_info = {
                "kind": job.get("kind", ""),
                "urgency": job.get("urgency", ""),
                "stage": stage,
                "origin_name": job.get("origin_name", ""),
                "dest_name": job.get("dest_name", ""),
                "origin_dist_m": round(d_orig, 1),
                "pick_rad_m": round(pick_rad, 1),
                "dest_dist_m": round(d_dest, 1),
                "dest_rad_m": round(dest_rad, 1),
                "hold_kind": job.get("hold_kind", ""),
                "hold_sec": round(float(job.get("hold_sec", 0.0)), 2),
                "comfort": round(float(job.get("comfort", 100.0)), 1),
                "checks": [
                    {"label": "SHM Connected", "ok": bool(tel.connected)},
                    {"label": "Not Paused (gs=2 & fresh pkt)", "ok": bool(tel.connected and not tel.is_paused)},
                    {"label": "On Eifel Map", "ok": bool(on_eifel)},
                    {"label": "Not in Circuit Race", "ok": bool(not in_circuit)},
                    {"label": "Valid Coords (>10m)", "ok": bool(has_pos)},
                    {
                        "label": "Inside Pickup Radius" if stage == "pickup" else ("Speed >= 8 km/h (Start Timer)" if stage == "ready" else "Inside Dropoff Radius"),
                        "ok": bool((d_orig >= 0 and d_orig <= pick_rad) if stage == "pickup" else (tel.speed_kmh >= 8.0 if stage == "ready" else (d_dest >= 0 and d_dest <= dest_rad))),
                    },
                    {
                        "label": "Stopped (< 2 km/h)" if stage in ("pickup", "dropoff") else "Rolling (>= 8 km/h)",
                        "ok": bool(tel.speed_kmh < 2.0 if stage in ("pickup", "dropoff") else tel.speed_kmh >= 8.0),
                    },
                ],
            }

        # Read tail of tab_debug.log
        log_lines = []
        try:
            if os.path.exists(DEBUG_LOG_FILE):
                with open(DEBUG_LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    log_lines = f.read().splitlines()[-60:]
        except Exception as exc:
            log_lines = [f"[Error reading log: {exc}]"]

        return {
            "app_version": APP_VERSION,
            "data_dir": DATA_DIR,
            "save_slot": self._cached_slot,
            "tel": {
                "connected": bool(tel.connected),
                "status_msg": tel.status_msg,
                "is_paused": bool(tel.is_paused),
                "graphics_status": int(tel.graphics_status),
                "session_type": int(tel.session_type),
                "packet_id": int(tel.packet_id),
                "stale_polls": int(getattr(self._tel, "_stale_polls", 0)),
                "speed_kmh": round(float(tel.speed_kmh), 1),
                "gas": round(float(tel.gas), 2),
                "gear": int(tel.gear),
                "car_model": tel.car_model,
                "track": tel.track,
                "coords": [round(cx, 1), round(cy, 1), round(cz, 1)],
                "acc_g": [round(float(x), 3) for x in (tel.acc_g or [0, 0, 0])],
                "tyre_dirty": dirty_vals,
                "tyre_dirty_avg": round(avg_d, 3),
                "tyres_out": int(tel.tyres_out),
                "car_location": int(tel.car_location),
                "damage": [round(float(d), 3) for d in (tel.damage or [0, 0, 0, 0, 0])],
                "clock_sec": round(float(tel.clock_sec), 1),
            },
            "world": {
                "on_eifel": on_eifel,
                "town_name": town_name or "Country Road",
                "town_limit": town_lim,
                "est_limit": est_lim,
                "off_paved": off_paved,
                "near_sign": near_sign,
                "near_cam": near_cam,
            },
            "job": job_info,
            "log_lines": log_lines,
            "gforce_live": self._gforce_live_on,
        }

    def set_native_gforce(self, visible: bool, lat_g: float = 0.0, lon_g: float = 0.0, threshold_g: float = 0.6, mode: str = "limit"):
        if not visible:
            self._gforce_live_on = False
            self._gforce.hide()
            return True
        if not self._gforce_started:
            self._gforce.start()
            self._gforce_started = True
        sw, sh = get_logical_screen_size(0)
        gx = max(0, int((sw - 136) // 2))
        gy = max(0, int(sh * 0.14))
        mag_g = math.hypot(float(lat_g), float(lon_g))
        self._gforce_live_on = True
        self._gforce.update(True, float(lat_g), float(lon_g), mag_g, float(threshold_g), str(mode), gx, gy)
        return True

    def copy_text(self, txt: str) -> bool:
        return _copy_to_clipboard_win32(str(txt or ""))

    def clear_log(self) -> bool:
        try:
            if os.path.exists(DEBUG_LOG_FILE):
                with open(DEBUG_LOG_FILE, "w", encoding="utf-8") as f:
                    f.write("")
            return True
        except Exception:
            return False

    def shutdown(self):
        self._gforce.stop()
        self._tel.close()


def _build_html() -> str:
    with open(HTML_FILE, "r", encoding="utf-8") as f:
        html = f.read()
    with open(CSS_FILE, "r", encoding="utf-8") as f:
        app_css = f.read()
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
        app_css = "\n".join(font_rules) + "\n" + app_css
    return html.replace("/*__APP_CSS__*/", app_css)


if __name__ == "__main__":
    api = DebugToolBridge()
    win = webview.create_window(
        f"EVO-RP Debug Tool v{APP_VERSION}",
        html=_build_html(),
        js_api=api,
        width=1180,
        height=780,
        min_size=(900, 600),
        background_color="#0A0A0E",
    )
    try:
        webview.start()
    finally:
        api.shutdown()
