"""EVO-RP Local Admin Control Panel server (zero third-party dependencies).

Launch with:
    python admin.py
    python admin.py --port 8765 --no-browser

Serves an interactive Leaflet + OpenStreetMap / Satellite map editor for:
  - Per-road-segment speed limits & surfaces (eifel_road_graph.json)
  - Speed Paint Brush & 2-click Dijkstra Stretch Paint
  - Garages, Meeting Points, Restaurants, Hotels, Gas Stations, POIs (eifel_locations.json)
  - Speed Signs & Speed Cameras (eifel_speed_limits.json)
  - Economy & gameplay tuning constants (balance.json)

All saves are written atomically directly to EVO-RP's JSON files on disk.
"""

import argparse
import json
import os
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from catalog_data import (
    CAR_CATALOG, DEFAULT_ACHIEVEMENTS_CATALOG, DEFAULT_JOB_RATES,
    DEFAULT_LICENSE_CATALOG, DEFAULT_SPONSOR_CATALOG, SPEED_CAMERA_SPOTS,
)
from economy import DEFAULT_BALANCE as ECO_DEFAULT_BALANCE
from eifel_world import EIFEL_TRANSFORM
from paths import APP_VERSION

HTML_PATH = os.path.join(ROOT, "admin_panel.html")
FONTS_DIR = os.path.join(ROOT, "fonts")
GRAPH_PATH = os.path.join(ROOT, "eifel_road_graph.json")
LOC_PATH = os.path.join(ROOT, "eifel_locations.json")
SPEEDS_PATH = os.path.join(ROOT, "eifel_speed_limits.json")
BALANCE_PATH = os.path.join(ROOT, "balance.json")
CARS_OVR_PATH = os.path.join(ROOT, "eifel_cars_override.json")
CAR_VAR_PATH = os.path.join(ROOT, "eifel_car_variants.json")
RP_DATA_PATH = os.path.join(ROOT, "eifel_rp_data.json")
SPONSORS_PATH = os.path.join(ROOT, "eifel_sponsors.json")
PROGRESSION_PATH = os.path.join(ROOT, "eifel_progression.json")

DEFAULT_BALANCE = dict(ECO_DEFAULT_BALANCE)
_SERVER_REF = {"server": None}

_WRITE_LOCK = threading.Lock()


def _read_json(path: str, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def _write_json_atomic(path: str, data, compact: bool = False):
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        if compact:
            json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
        else:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
    os.replace(tmp, path)


def _load_bundle() -> dict:
    graph = _read_json(GRAPH_PATH, {"nodes": [], "edges": []})
    meta = graph.get("meta") if isinstance(graph.get("meta"), dict) else {}
    if "transform" not in meta:
        meta["transform"] = dict(EIFEL_TRANSFORM)
    meta.setdefault("version", 2)
    graph["meta"] = meta
    n_edges = len(graph.get("edges", []))
    if not isinstance(graph.get("limits"), list) or len(graph["limits"]) != n_edges:
        graph["limits"] = [100] * n_edges
    if not isinstance(graph.get("surfaces"), list) or len(graph["surfaces"]) != n_edges:
        graph["surfaces"] = ["paved"] * n_edges
    if not isinstance(graph.get("locked"), list):
        graph["locked"] = []

    locations = _read_json(LOC_PATH, {"garages": [], "zones": []})
    locations.setdefault("garages", [])
    locations.setdefault("zones", [])

    speeds = _read_json(SPEEDS_PATH, {
        "default_country_limit": 100,
        "town_zones": [],
        "town_gates": [],
        "signs": [],
    })
    speeds.setdefault("default_country_limit", 100)
    speeds.setdefault("town_zones", [])
    speeds.setdefault("town_gates", [])
    speeds.setdefault("signs", [])
    if not isinstance(speeds.get("cameras"), list):
        speeds["cameras"] = [dict(c) for c in SPEED_CAMERA_SPOTS]

    bal_raw = _read_json(BALANCE_PATH, {})
    balance = dict(DEFAULT_BALANCE)
    if isinstance(bal_raw, dict):
        for k, v in bal_raw.items():
            if k in balance and isinstance(v, (int, float)):
                balance[k] = v

    cars_ovr = _read_json(CARS_OVR_PATH, {})
    cars_out = []
    for c in CAR_CATALOG:
        item = dict(c)
        if isinstance(cars_ovr, dict) and c["id"] in cars_ovr and isinstance(cars_ovr[c["id"]], dict):
            item.update(cars_ovr[c["id"]])
        cars_out.append(item)

    car_variants = _read_json(CAR_VAR_PATH, {})
    rp_data = _read_json(RP_DATA_PATH, {"people_names": [], "cargo_items": []})
    rp_data.setdefault("people_names", [])
    rp_data.setdefault("cargo_items", [])

    sponsors_raw = _read_json(SPONSORS_PATH, None)
    sponsors = sponsors_raw if isinstance(sponsors_raw, list) and sponsors_raw else [dict(s) for s in DEFAULT_SPONSOR_CATALOG]

    default_progression = {
        "licenses": [dict(x) for x in DEFAULT_LICENSE_CATALOG],
        "job_rates": {k: list(v) for k, v in DEFAULT_JOB_RATES.items()},
        "achievements": [dict(x) for x in DEFAULT_ACHIEVEMENTS_CATALOG],
    }
    prog_raw = _read_json(PROGRESSION_PATH, None)
    progression = {
        "licenses": (prog_raw.get("licenses") if isinstance(prog_raw, dict) and isinstance(prog_raw.get("licenses"), list) and prog_raw["licenses"] else default_progression["licenses"]),
        "job_rates": {**default_progression["job_rates"], **(prog_raw.get("job_rates") if isinstance(prog_raw, dict) and isinstance(prog_raw.get("job_rates"), dict) else {})},
        "achievements": (prog_raw.get("achievements") if isinstance(prog_raw, dict) and isinstance(prog_raw.get("achievements"), list) and prog_raw["achievements"] else default_progression["achievements"]),
    }

    return {
        "version": APP_VERSION,
        "root": ROOT,
        "graph": graph,
        "locations": locations,
        "speeds": speeds,
        "balance": balance,
        "default_balance": DEFAULT_BALANCE,
        "cars": cars_out,
        "car_variants": car_variants,
        "rp_data": rp_data,
        "sponsors": sponsors,
        "default_sponsors": DEFAULT_SPONSOR_CATALOG,
        "progression": progression,
        "default_progression": default_progression,
    }


class AdminHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Quiet request logging; errors still print via log_error
        pass

    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, text: str, content_type: str = "text/plain; charset=utf-8", status: int = 200):
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            if not os.path.exists(HTML_PATH):
                self._send_text("admin_panel.html not found", status=HTTPStatus.NOT_FOUND)
                return
            with open(HTML_PATH, "r", encoding="utf-8") as f:
                self._send_text(f.read(), "text/html; charset=utf-8")
            return
        if path.startswith("/fonts/"):
            fname = os.path.basename(path)
            if fname.endswith(".woff2"):
                fp = os.path.join(FONTS_DIR, fname)
                if os.path.isfile(fp):
                    with open(fp, "rb") as ff:
                        body = ff.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "font/woff2")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "public, max-age=86400")
                    self.end_headers()
                    self.wfile.write(body)
                    return
            self._send_text("Not found", status=HTTPStatus.NOT_FOUND)
            return
        if path == "/api/health":
            self._send_json({"ok": True, "version": APP_VERSION, "root": ROOT})
            return
        if path == "/api/data":
            try:
                self._send_json(_load_bundle())
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return
        self._send_text("Not found", status=HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/shutdown":
            self._send_json({"ok": True})
            srv = _SERVER_REF.get("server")
            if srv is not None:
                threading.Thread(target=srv.shutdown, daemon=True).start()
            return
        if path != "/api/save":
            self._send_json({"ok": False, "error": "Unknown endpoint"}, status=404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 50 * 1024 * 1024:
                self._send_json({"ok": False, "error": "Invalid payload size"}, status=400)
                return
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            self._send_json({"ok": False, "error": f"Invalid JSON: {exc}"}, status=400)
            return

        saved = []
        sizes = {}
        try:
            with _WRITE_LOCK:
                if "graph_patch" in payload:
                    patch = payload["graph_patch"]
                    graph = _read_json(GRAPH_PATH, {"nodes": [], "edges": []})
                    n_edges = len(graph.get("edges", []))
                    new_limits = patch.get("limits")
                    new_surfaces = patch.get("surfaces")
                    if not isinstance(new_limits, list) or len(new_limits) != n_edges:
                        raise ValueError(f"limits length mismatch ({len(new_limits) if isinstance(new_limits, list) else 'bad'} != {n_edges})")
                    if not isinstance(new_surfaces, list) or len(new_surfaces) != n_edges:
                        raise ValueError(f"surfaces length mismatch ({len(new_surfaces) if isinstance(new_surfaces, list) else 'bad'} != {n_edges})")
                    graph["limits"] = [max(0, int(v)) for v in new_limits]
                    graph["surfaces"] = [
                        s if s in ("paved", "unpaved", "track") else "paved"
                        for s in new_surfaces
                    ]
                    if isinstance(patch.get("locked"), list):
                        graph["locked"] = sorted({int(i) for i in patch["locked"] if 0 <= int(i) < n_edges})
                    meta = graph.get("meta") if isinstance(graph.get("meta"), dict) else {}
                    meta["version"] = 2
                    meta.setdefault("transform", dict(EIFEL_TRANSFORM))
                    meta["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    graph["meta"] = meta
                    _write_json_atomic(GRAPH_PATH, graph, compact=True)
                    saved.append("eifel_road_graph.json")
                    sizes["eifel_road_graph.json"] = os.path.getsize(GRAPH_PATH)

                if "locations" in payload:
                    locs = payload["locations"]
                    if not isinstance(locs, dict) or not isinstance(locs.get("garages"), list) or not isinstance(locs.get("zones"), list):
                        raise ValueError("locations must contain garages[] and zones[]")
                    _write_json_atomic(LOC_PATH, locs, compact=False)
                    saved.append("eifel_locations.json")
                    sizes["eifel_locations.json"] = os.path.getsize(LOC_PATH)

                if "speeds" in payload:
                    spd = payload["speeds"]
                    if not isinstance(spd, dict):
                        raise ValueError("speeds must be an object")
                    _write_json_atomic(SPEEDS_PATH, spd, compact=False)
                    saved.append("eifel_speed_limits.json")
                    sizes["eifel_speed_limits.json"] = os.path.getsize(SPEEDS_PATH)

                if "balance" in payload:
                    bal_in = payload["balance"]
                    if not isinstance(bal_in, dict):
                        raise ValueError("balance must be an object")
                    clean_bal = {}
                    for k, default_v in DEFAULT_BALANCE.items():
                        val = bal_in.get(k, default_v)
                        if isinstance(default_v, int):
                            clean_bal[k] = int(round(float(val)))
                        else:
                            clean_bal[k] = round(float(val), 4)
                    _write_json_atomic(BALANCE_PATH, clean_bal, compact=False)
                    saved.append("balance.json")
                    sizes["balance.json"] = os.path.getsize(BALANCE_PATH)
                    # Keep default_country_limit in sync with eifel_speed_limits.json if not explicitly overwritten
                    if "speeds" not in payload and os.path.exists(SPEEDS_PATH):
                        spd_cur = _read_json(SPEEDS_PATH, {})
                        if spd_cur.get("default_country_limit") != clean_bal["default_country_limit"]:
                            spd_cur["default_country_limit"] = clean_bal["default_country_limit"]
                            _write_json_atomic(SPEEDS_PATH, spd_cur, compact=False)
                            saved.append("eifel_speed_limits.json")

                if "cars_override" in payload:
                    co = payload["cars_override"]
                    if not isinstance(co, dict):
                        raise ValueError("cars_override must be an object")
                    _write_json_atomic(CARS_OVR_PATH, co, compact=False)
                    saved.append("eifel_cars_override.json")
                    sizes["eifel_cars_override.json"] = os.path.getsize(CARS_OVR_PATH)

                if "car_variants" in payload:
                    cv = payload["car_variants"]
                    if not isinstance(cv, dict):
                        raise ValueError("car_variants must be an object")
                    _write_json_atomic(CAR_VAR_PATH, cv, compact=False)
                    saved.append("eifel_car_variants.json")
                    sizes["eifel_car_variants.json"] = os.path.getsize(CAR_VAR_PATH)

                if "rp_data" in payload:
                    rpd = payload["rp_data"]
                    if not isinstance(rpd, dict):
                        raise ValueError("rp_data must be an object")
                    _write_json_atomic(RP_DATA_PATH, rpd, compact=False)
                    saved.append("eifel_rp_data.json")
                    sizes["eifel_rp_data.json"] = os.path.getsize(RP_DATA_PATH)

                if "sponsors" in payload:
                    sp_in = payload["sponsors"]
                    if not isinstance(sp_in, list):
                        raise ValueError("sponsors must be a list")
                    _write_json_atomic(SPONSORS_PATH, sp_in, compact=False)
                    saved.append("eifel_sponsors.json")
                    sizes["eifel_sponsors.json"] = os.path.getsize(SPONSORS_PATH)

                if "progression" in payload:
                    pr_in = payload["progression"]
                    if not isinstance(pr_in, dict):
                        raise ValueError("progression must be an object")
                    _write_json_atomic(PROGRESSION_PATH, pr_in, compact=False)
                    saved.append("eifel_progression.json")
                    sizes["eifel_progression.json"] = os.path.getsize(PROGRESSION_PATH)

            self._send_json({"ok": True, "saved": saved, "sizes": sizes})
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)


def main():
    parser = argparse.ArgumentParser(description="EVO-RP Local Admin Control Panel")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser")
    parser.add_argument("--foreground", action="store_true", help="Keep attached to console window")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"

    # On Windows, when launched interactively (e.g. double-clicking admin.py) without --foreground/--no-browser,
    # hand off to pythonw.exe + admin_panel.pyw so the CMD window closes immediately!
    if os.name == "nt" and not args.foreground and not args.no_browser and args.host == "127.0.0.1" and args.port == 8765:
        import subprocess
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        pyw_script = os.path.join(ROOT, "admin_panel.pyw")
        if os.path.exists(pyw) and os.path.exists(pyw_script):
            subprocess.Popen(
                [pyw, pyw_script],
                cwd=ROOT,
                creationflags=0x08000000 | 0x00000008,  # CREATE_NO_WINDOW | DETACHED_PROCESS
                close_fds=True,
            )
            return

    server = ThreadingHTTPServer((args.host, args.port), AdminHandler)
    _SERVER_REF["server"] = server
    print(f"EVO-RP Admin Control Panel v{APP_VERSION} running at {url}")
    print(f"Workspace: {ROOT}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Admin Control Panel...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
