import glob
import heapq
import json
import math
import os
import re
import time

from paths import bundle_path, get_saved_games_dir

ROAD_GRAPH_FILE = "eifel_road_graph.json"

# Calibrated affine transform (AC EVO world x, z meters) <-> (WGS84 lat, lon),
# fitted against OpenStreetMap Eifel road network (median ICP residual: 1.18 m).
EIFEL_TRANSFORM = {
    "lat": [-3.886324475126999e-09, -8.987975110958203e-06, 50.38998784567019],
    "lon": [1.4053826197393443e-05, -5.725233027151689e-09, 6.910023744020863],
}


def xz_to_latlon(x: float, z: float, transform: dict | None = None) -> tuple[float, float]:
    """Converts AC EVO Eifel world coordinates (x, z) to WGS84 (lat, lon)."""
    tf = transform or EIFEL_TRANSFORM
    a, b, c = tf["lat"]
    d, e, f = tf["lon"]
    return (a * x + b * z + c, d * x + e * z + f)


def latlon_to_xz(lat: float, lon: float, transform: dict | None = None) -> tuple[float, float]:
    """Converts WGS84 (lat, lon) back to AC EVO Eifel world coordinates (x, z)."""
    tf = transform or EIFEL_TRANSFORM
    a, b, c = tf["lat"]
    d, e, f = tf["lon"]
    det = a * e - b * d
    if abs(det) < 1e-24:
        return (0.0, 0.0)
    u = lat - c
    v = lon - f
    x = (e * u - b * v) / det
    z = (a * v - d * u) / det
    return (x, z)

# Single source of truth for Nordschleife Touristenfahrten Bridge-to-Gantry (BTG) geometry
BTG_GATE_XZ = (4041.4, 4816.3)       # Touristenfahrten entry/exit barrier
BTG_GANTRY_XZ = (4291.5, 4571.4)     # Audi Gantry (~350 m NE of TF exit on Döttinger Höhe)


def btg_crossed_bridge(x: float, z: float, speed_kmh: float, gate_xz: tuple = BTG_GATE_XZ) -> bool:
    """True once the car crosses Bilstein Bridge (~200 m SW past the TF barrier) heading onto the Nordschleife."""
    dx = x - gate_xz[0]
    dz = z - gate_xz[1]
    return dx < -140.0 and dz > 110.0 and math.hypot(dx, dz) >= 190.0 and speed_kmh >= 40.0


def btg_at_gantry(x: float, z: float, radius: float = 85.0) -> bool:
    """True when crossing the Audi Gantry (~350 m NE of TF exit on Döttinger Höhe) to freeze official BTG time."""
    return math.hypot(x - BTG_GANTRY_XZ[0], z - BTG_GANTRY_XZ[1]) <= radius


_CIRCUIT_TRACK_KEYS = (
    "mount_panorama", "bathurst", "suzuka", "brands_hatch", "road_atlanta",
    "imola", "monza", "laguna", "spa", "red_bull", "fuji", "cota",
    "donington", "watkins", "oulton", "silverstone", "barcelona",
    "zandvoort", "kyalami", "misano", "paul_ricard", "hungaroring",
    "gp_strecke", "nurburgring_gp", "24h", "nordschleife_gp",
)
_EIFEL_TRACK_KEYS = ("eifel", "freeroam", "free_roam", "open_world", "openworld", "touristen")


def is_eifel_freeroam_track(track: str) -> bool:
    """True ONLY when the active AC EVO track is the Eifel Free Roam map (never on Mount Panorama, Monza, GP circuits, etc.)."""
    t = (track or "").strip().lower()
    if not t:
        return True
    if any(k in t for k in _CIRCUIT_TRACK_KEYS):
        return False
    if any(k in t for k in _EIFEL_TRACK_KEYS):
        return True
    return False


class EifelRoadRouter:
    """Fast Dijkstra shortest-path router on AC EVO's real 600 km Eifel road network with exact edge-projection snapping."""

    def __init__(self, path: str):
        self.path = path
        self.meta = {}
        self.transform = dict(EIFEL_TRANSFORM)
        self.nodes = []
        self.edges = []
        self.limits = []
        self.surfaces = []
        self.locked = set()
        self.adj = []
        self.edge_adj = []
        self.grid = {}
        self.edge_grid = {}
        self.cell = 150.0
        self._cache = {}
        self.reload()

    def reload(self, path: str | None = None):
        """Loads (or reloads) the road graph JSON and rebuilds spatial lookup indices."""
        if path is not None:
            self.path = path
        self.meta = {}
        self.transform = dict(EIFEL_TRANSFORM)
        self.nodes = []
        self.edges = []
        self.limits = []
        self.surfaces = []
        self.locked = set()
        self.adj = []
        self.edge_adj = []
        self.grid = {}
        self.edge_grid = {}
        self._cache = {}
        try:
            src = self.path if os.path.isabs(self.path) else bundle_path(self.path)
            if os.path.exists(src):
                with open(src, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
                tf = self.meta.get("transform")
                if isinstance(tf, dict) and "lat" in tf and "lon" in tf:
                    self.transform = tf
                self.nodes = data.get("nodes", [])
                self.adj = [[] for _ in range(len(self.nodes))]
                self.edge_adj = [[] for _ in range(len(self.nodes))]
                raw_edges = data.get("edges", [])
                self.edges = [(int(e[0]), int(e[1]), float(e[2])) for e in raw_edges]
                raw_limits = data.get("limits")
                raw_surfaces = data.get("surfaces")
                if isinstance(raw_limits, list) and len(raw_limits) == len(self.edges):
                    self.limits = [int(v) for v in raw_limits]
                else:
                    self.limits = [100] * len(self.edges)
                if isinstance(raw_surfaces, list) and len(raw_surfaces) == len(self.edges):
                    self.surfaces = [str(s) if s in ("paved", "unpaved", "track") else "paved" for s in raw_surfaces]
                else:
                    self.surfaces = ["paved"] * len(self.edges)
                raw_locked = data.get("locked")
                if isinstance(raw_locked, list):
                    self.locked = {int(i) for i in raw_locked if 0 <= int(i) < len(self.edges)}
                for ei, (a, b, d) in enumerate(self.edges):
                    self.adj[a].append((b, d))
                    self.adj[b].append((a, d))
                    self.edge_adj[a].append((b, d, ei))
                    self.edge_adj[b].append((a, d, ei))
                    ax, az = self.nodes[a]
                    bx, bz = self.nodes[b]
                    gx0, gx1 = int(min(ax, bx) // self.cell), int(max(ax, bx) // self.cell)
                    gz0, gz1 = int(min(az, bz) // self.cell), int(max(az, bz) // self.cell)
                    if (gx1 - gx0 + 1) * (gz1 - gz0 + 1) <= 64:
                        for gx in range(gx0, gx1 + 1):
                            for gz in range(gz0, gz1 + 1):
                                self.edge_grid.setdefault((gx, gz), []).append(ei)
                    else:
                        steps = max(4, int(math.hypot(bx - ax, bz - az) / self.cell) + 1)
                        seen_c = set()
                        for k in range(steps + 1):
                            f = k / steps
                            ck = (int((ax + (bx - ax) * f) // self.cell), int((az + (bz - az) * f) // self.cell))
                            if ck not in seen_c:
                                seen_c.add(ck)
                                self.edge_grid.setdefault(ck, []).append(ei)
                for i, (x, z) in enumerate(self.nodes):
                    key = (int(x // self.cell), int(z // self.cell))
                    self.grid.setdefault(key, []).append(i)
        except Exception:
            self.nodes = []
            self.edges = []
            self.limits = []
            self.surfaces = []
            self.locked = set()
            self.adj = []
            self.edge_adj = []

    def has_segment_limits(self) -> bool:
        """True when the loaded road graph contains v2 per-edge speed limits and surface tags."""
        return bool(
            self.edges
            and int(self.meta.get("version", 1)) >= 2
            and len(self.limits) == len(self.edges)
            and len(self.surfaces) == len(self.edges)
        )

    def get_edge_speed(self, ei: int) -> tuple[int, str]:
        """Returns (limit_kmh, surface) for edge index ei (limit 0 = unlimited/hidden)."""
        if 0 <= ei < len(self.edges):
            return (self.limits[ei], self.surfaces[ei])
        return (100, "paved")

    def shortest_edge_path(self, s: int, t: int) -> list[int] | None:
        """Returns the list of edge indices along the shortest path between node indices s and t."""
        if s == t:
            return []
        if not (0 <= s < len(self.nodes) and 0 <= t < len(self.nodes)):
            return None
        dist = {s: 0.0}
        prev = {}
        pq = [(0.0, s)]
        eadj = self.edge_adj
        while pq:
            d, u = heapq.heappop(pq)
            if u == t:
                path = []
                cur = t
                while cur != s:
                    pnode, ei = prev[cur]
                    path.append(ei)
                    cur = pnode
                path.reverse()
                return path
            if d > dist.get(u, 1e18):
                continue
            for v, w, ei in eadj[u]:
                nd = d + w
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = (u, ei)
                    heapq.heappush(pq, (nd, v))
        return None

    def snap_to_edge(self, x: float, z: float):
        """Projects (x, z) onto the closest road edge (ei, a, b, w, t, perp_m) so long curved edges never jump or double-count."""
        if not self.edges:
            return None
        gx, gz = int(x // self.cell), int(z // self.cell)
        nodes = self.nodes
        edges = self.edges
        best = None
        best_d2 = 1e18
        checked = set()
        for ring in (1, 3, 7):
            for dx in range(-ring, ring + 1):
                for dz in range(-ring, ring + 1):
                    for ei in self.edge_grid.get((gx + dx, gz + dz), ()):
                        if ei in checked:
                            continue
                        checked.add(ei)
                        a, b, w = edges[ei]
                        ax, az = nodes[a]
                        bx, bz = nodes[b]
                        vx, vz = bx - ax, bz - az
                        l2 = vx * vx + vz * vz
                        if l2 < 1e-6:
                            t = 0.0
                            px, pz = ax, az
                        else:
                            t = max(0.0, min(1.0, ((x - ax) * vx + (z - az) * vz) / l2))
                            px, pz = ax + t * vx, az + t * vz
                        d2 = (x - px) * (x - px) + (z - pz) * (z - pz)
                        if d2 < best_d2:
                            best_d2 = d2
                            best = (ei, a, b, w, t)
            if best is not None and best_d2 <= (ring * self.cell) ** 2:
                return (*best, math.sqrt(best_d2))
        if best is not None:
            return (*best, math.sqrt(best_d2))
        return None

    def _dijkstra_pair(self, s: int, t: int) -> float | None:
        if s == t:
            return 0.0
        ck = (s, t) if s < t else (t, s)
        cached = self._cache.get(ck)
        if cached is not None:
            return cached
        dist = {s: 0.0}
        pq = [(0.0, s)]
        adj = self.adj
        while pq:
            d, u = heapq.heappop(pq)
            if u == t:
                if len(self._cache) > 6000:
                    self._cache.clear()
                self._cache[ck] = d
                return d
            if d > dist.get(u, 1e18):
                continue
            for v, w in adj[u]:
                nd = d + w
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        return None

    def route_km(self, x1: float, z1: float, x2: float, z2: float, fallback_mult: float = 1.25) -> float:
        straight_m = math.hypot(x2 - x1, z2 - z1)
        if straight_m < 80.0 or not self.nodes:
            return round(straight_m / 1000.0, 2)
        s_snap = self.snap_to_edge(x1, z1)
        t_snap = self.snap_to_edge(x2, z2)
        if s_snap is None or t_snap is None:
            return round((straight_m * fallback_mult) / 1000.0, 2)
        sei, sa, sb, sw, st, s_perp = s_snap
        tei, ta, tb, tw, tt, t_perp = t_snap
        if s_perp > 1200.0 or t_perp > 1200.0:
            return round((straight_m * fallback_mult) / 1000.0, 2)
        if sei == tei:
            same_m = abs(tt - st) * sw + s_perp + t_perp
            return round(min(same_m, max(straight_m, abs(tt - st) * sw + s_perp + t_perp)) / 1000.0, 2)

        s_opts = [(sa, s_perp + st * sw), (sb, s_perp + (1.0 - st) * sw)]
        t_opts = [(ta, t_perp + tt * tw), (tb, t_perp + (1.0 - tt) * tw)]
        best_m = None
        for su, sc in s_opts:
            for tu, tc in t_opts:
                dm = self._dijkstra_pair(su, tu)
                if dm is not None:
                    tot = sc + dm + tc
                    if best_m is None or tot < best_m:
                        best_m = tot
        if best_m is not None:
            return round(best_m / 1000.0, 2)
        return round((straight_m * fallback_mult) / 1000.0, 2)


ROAD_ROUTER = EifelRoadRouter(ROAD_GRAPH_FILE)


class ACEvoPaintshopWatcher:
    """Tails AC EVO's plain-text log file for Paintshop invoices, World Map & Garage UI state, GPS targets, and TA/Sprint/BTG events."""

    CATEGORY_COSTS = {
        "rims":           ("Rims / Wheels", 1800),
        "exterior_paint": ("Exterior Paint", 650),
        "interior_trim":  ("Interior Trim", 900),
        "calipers":       ("Brake Calipers", 450),
        "aero":           ("Bodykit / Aero", 1500),
        "livery":         ("Custom Livery", 1200),
        "mech_trim":      ("Mechanical Trim / Preset", 2500),
        "race_number":    ("Race Number Decal", 150),
        "custom_part":    ("Custom Aero / Part", 1200),
        "visual_part":    ("Visual Upgrade", 750),
    }

    def __init__(self, custom_log_dir: str = ""):
        self.default_log_dir = os.path.join(get_saved_games_dir(), "ACE", "Logs")
        self.custom_log_dir = (custom_log_dir or "").strip()
        self.log_dir = self.custom_log_dir if self.custom_log_dir else self.default_log_dir
        self.active_path = None
        self.file_pos = 0
        self.in_paintshop = False
        self.in_garage_ui = False   # True whenever AC EVO is in Garage / Paintshop / Showroom / Setup UI (hides driving overlays!)
        self.pending = {}
        self.last_car_seen = ""
        self.last_paint_seen = ""
        self.last_preset_seen = ""
        self.last_custom_parts = 0
        self.last_save_ts = 0.0
        self.nav_target = None
        self.map_open = False
        self._last_lb_event_id = ""
        self._last_lb_entries = 0
        self._last_lb_refs = {}
        self._last_ta_finish_ts = 0.0
        self.active_activity = None
        self.activity_events = []
        self.activity_teleport_grace_until = 0.0
        self.current_log_track = ""
        self._seek_latest(start_at_end=True)

    def set_log_dir(self, custom_log_dir: str):
        self.custom_log_dir = (custom_log_dir or "").strip()
        self.log_dir = self.custom_log_dir if self.custom_log_dir else self.default_log_dir
        self.active_path = None
        self.file_pos = 0
        self._seek_latest(start_at_end=True)

    def get_log_status(self) -> dict:
        latest = self._find_latest_log()
        return {
            "dir": self.log_dir,
            "default_dir": self.default_log_dir,
            "custom_dir": self.custom_log_dir,
            "found": bool(latest or os.path.isdir(self.log_dir)),
            "has_logs": bool(latest),
            "active_file": os.path.basename(latest) if latest else "",
        }

    def _find_latest_log(self):
        try:
            files = glob.glob(os.path.join(self.log_dir, "log-*.txt"))
            if not files:
                return None
            return max(files, key=os.path.getmtime)
        except Exception:
            return None

    @staticmethod
    def _parse_lap_sec(mmss: str) -> float:
        try:
            parts = mmss.strip().split(":")
            if len(parts) == 2:
                return int(parts[0]) * 60.0 + float(parts[1])
            return float(mmss)
        except Exception:
            return 0.0

    def _parse_activity_line(self, line: str):
        now = time.time()
        if "TeleportCarCommand:" in line and (self.active_activity is not None or now < self.activity_teleport_grace_until):
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 12.0)
            m_tp = re.search(r"Pos:\s*x:\s*([-\d.]+)\s+y:\s*([-\d.]+)\s+z:\s*([-\d.]+)", line)
            if m_tp and self.active_activity is not None:
                try:
                    tp_xz = (float(m_tp.group(1)), float(m_tp.group(3)))
                    if not self.active_activity.get("start_xz"):
                        self.active_activity["start_xz"] = tp_xz
                    elif self.active_activity.get("lights_out") or self.active_activity.get("finished"):
                        sx, sz = self.active_activity["start_xz"]
                        if math.hypot(tp_xz[0] - sx, tp_xz[1] - sz) <= 180.0:
                            self.active_activity["lights_out"] = False
                            self.active_activity["start_ts"] = None
                            self.active_activity["finished"] = False
                            self.active_activity["microsectors"] = 0
                            self.activity_events.append(("activity_restart", dict(self.active_activity)))
                except Exception:
                    pass

        m_lb = re.search(r"Leaderboards_Report\s+#(\d+)\s+with\s+(\d+)\s+entries", line)
        if m_lb:
            ev_id, cnt = m_lb.group(1), int(m_lb.group(2))
            if ev_id != self._last_lb_event_id:
                self._last_lb_event_id = ev_id
                self._last_lb_entries = cnt
                self._last_lb_refs = {}
            else:
                self._last_lb_entries = max(self._last_lb_entries, cnt)
            if self.active_activity:
                self.active_activity["event_id"] = ev_id
                self.active_activity["lb_entries"] = max(self.active_activity.get("lb_entries", 0), self._last_lb_entries)
            return

        m_ref1 = re.search(r"Requesting hotlap microsectors for player ([^,]+),\s*laptime\s+(\d+:\d+\.\d+),\s*ref\s+(\d+)", line)
        if m_ref1:
            pname, lstr, rnum = m_ref1.group(1).strip(), m_ref1.group(2), int(m_ref1.group(3))
            sec = self._parse_lap_sec(lstr)
            if sec > 5.0 and rnum <= 6:
                self._last_lb_refs[rnum] = {"player": pname, "sec": round(sec, 3)}
                if self.active_activity:
                    self.active_activity.setdefault("lb_refs", {})[rnum] = {"player": pname, "sec": round(sec, 3)}
            return

        m_ref2 = re.search(r"Integrated microsector data for player ([^,]+),\s*ref\s+(\d+),\s*laptime\s+(\d+:\d+\.\d+)(?:,\s*(\d+)\s+microsectors)?", line)
        if m_ref2:
            pname, rnum, lstr = m_ref2.group(1).strip(), int(m_ref2.group(2)), m_ref2.group(3)
            sec = self._parse_lap_sec(lstr)
            ms_cnt = int(m_ref2.group(4)) if m_ref2.group(4) else 0
            if sec > 5.0 and rnum <= 6:
                self._last_lb_refs[rnum] = {"player": pname, "sec": round(sec, 3)}
                if self.active_activity:
                    self.active_activity.setdefault("lb_refs", {})[rnum] = {"player": pname, "sec": round(sec, 3)}
            if ms_cnt > 0 and self.active_activity:
                self.active_activity["microsectors"] = max(int(self.active_activity.get("microsectors", 0)), ms_cnt)
            return

        if "Session Phase Changed:" in line:
            if (
                "Start_Countdown_Lights_On -> Start_Countdown_Lights_Off" in line
                or "Start_Countdown_Lights_Off -> Session" in line
            ):
                if self.active_activity:
                    was_running = bool(self.active_activity.get("lights_out") or self.active_activity.get("finished"))
                    self.active_activity["lights_out"] = True
                    self.active_activity["start_ts"] = now
                    self.active_activity["finished"] = False
                    self.activity_events.append(("activity_go", {"ts": now, "restart": was_running}))
                else:
                    self.activity_events.append(("session_go", {"ts": now}))
                return
            if any(
                ph in line for ph in (
                    "-> Start_Countdown_Lights_On",
                    "-> Start_Countdown",
                    "-> PreSession",
                    "-> WaitForStart",
                    "-> StartingGrid",
                )
            ):
                self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
                if self.active_activity:
                    was_started = bool(self.active_activity.get("lights_out") or self.active_activity.get("finished") or self.active_activity.get("microsectors", 0) > 0)
                    self.active_activity["lights_out"] = False
                    self.active_activity["start_ts"] = None
                    self.active_activity["finished"] = False
                    self.active_activity["microsectors"] = 0
                    if was_started:
                        self.activity_events.append(("activity_restart", dict(self.active_activity)))
                else:
                    self.activity_events.append(("session_restart", {"ts": now}))
                return

        if any(k in line for k in ("FreeRoamActivityCommand_RESTART", "RestartSession", "RestartTimeAttack")):
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
            if self.active_activity:
                self.active_activity["lights_out"] = False
                self.active_activity["start_ts"] = None
                self.active_activity["finished"] = False
                self.active_activity["microsectors"] = 0
                self.activity_events.append(("activity_restart", dict(self.active_activity)))
            else:
                self.activity_events.append(("session_restart", {"ts": now}))
            return

        m_cmd = re.search(r"\[onUserActivityCommand\]\[\s*(\d+)\]\[FreeRoamActivityCommand_(START|EXIT)\]\[FreeRoamActivity_([A-Z0-9_]+)\]", line)
        if m_cmd:
            act_id, cmd, atype = m_cmd.group(1), m_cmd.group(2), m_cmd.group(3).upper()
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
            if cmd == "START":
                kind = "time_attack" if "TIMEATTACK" in atype else ("sprint" if ("SPRINT" in atype or "RACE" in atype) else "time_attack")
                self.active_activity = {
                    "kind": kind,
                    "act_id": act_id,
                    "event_id": self._last_lb_event_id or act_id[-5:],
                    "lb_entries": self._last_lb_entries,
                    "lb_refs": dict(self._last_lb_refs),
                    "microsectors": 0,
                    "lights_out": False,
                    "entered_ts": now,
                    "start_ts": None,
                    "finished": False,
                }
                self.activity_events.append(("activity_start", dict(self.active_activity)))
            else:
                if self.active_activity:
                    self.activity_events.append(("activity_exit", dict(self.active_activity)))
                self.active_activity = None
            return

        m_join = re.search(r"Join Time Attack:\s*(\d+)", line)
        if m_join and not self.active_activity:
            act_id = m_join.group(1)
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
            self.active_activity = {
                "kind": "time_attack",
                "act_id": act_id,
                "event_id": self._last_lb_event_id or act_id[-5:],
                "lb_entries": self._last_lb_entries,
                "lb_refs": dict(self._last_lb_refs),
                "microsectors": 0,
                "lights_out": False,
                "entered_ts": now,
                "start_ts": None,
                "finished": False,
            }
            self.activity_events.append(("activity_start", dict(self.active_activity)))
            return

        if "Exit Time Attack:" in line:
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 12.0)
            if self.active_activity:
                self.activity_events.append(("activity_exit", dict(self.active_activity)))
            self.active_activity = None
            return

        # Official Time Attack OR Nordschleife BTG Finish
        m_fin = re.search(r"createBackendLapCompletedMessage:\s*(\d+:\d+\.\d+)\s*\((\d+)\)\s*-\s*was_best_lap:\s*(true|false)", line)
        if not m_fin:
            m_fin = re.search(r"onSplitMessageFromRemote\s*-\s*laptime:\s*(\d+:\d+\.\d+)\s*\((\d+)\),\s*is_new_best_lap:\s*(true|false)", line)
        if m_fin and (now - self._last_ta_finish_ts >= 3.0):
            self._last_ta_finish_ts = now
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
            fin_ms = int(m_fin.group(2))
            fin_sec = round(fin_ms / 1000.0, 3) if fin_ms > 5000 else self._parse_lap_sec(m_fin.group(1))
            was_pb = (m_fin.group(3).lower() == "true")
            if not self.active_activity and fin_sec >= 280.0:
                self.activity_events.append(("btg_lap_complete", {"lap_sec": fin_sec, "was_pb": was_pb, "ts": now}))
                return
            act = dict(self.active_activity) if self.active_activity else {
                "kind": "time_attack",
                "act_id": "",
                "event_id": self._last_lb_event_id or "ta",
                "lb_entries": self._last_lb_entries,
                "lb_refs": dict(self._last_lb_refs),
            }
            act["lb_entries"] = max(act.get("lb_entries", 0), self._last_lb_entries)
            if self._last_lb_refs and not act.get("lb_refs"):
                act["lb_refs"] = dict(self._last_lb_refs)
            act["finish_sec"] = fin_sec
            act["was_pb"] = was_pb
            if self.active_activity:
                self.active_activity["finished"] = True
            self.activity_events.append(("time_attack_finish", act))
            return

        if "ParticipantStage_ACTIVE -> ParticipantStage_RESULTS" in line:
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
            if self.active_activity and self.active_activity.get("kind") == "sprint" and not self.active_activity.get("finished"):
                self.active_activity["finished"] = True
                self.activity_events.append(("sprint_finish", dict(self.active_activity)))

    def _parse_nav_line(self, line: str):
        # Track/map load detection from AC EVO log as secondary signal for Eifel vs Circuit sessions
        m_trk = re.search(r"(?:loading track|track_id|trackname|selected track)[:=\s\"']+([a-z0-9_\-]+)", line.lower())
        if m_trk:
            cand_t = m_trk.group(1).strip()
            if len(cand_t) >= 3 and (any(k in cand_t for k in _CIRCUIT_TRACK_KEYS) or any(k in cand_t for k in _EIFEL_TRACK_KEYS)):
                self.current_log_track = cand_t

        if "[gameface]" not in line:
            return
        low = line.lower()
        # World Map open / close detection
        if (
            "loading page ingame.html freeroam-map" in low
            or "menustate updated /ingame.html freeroam-map" in low
            or "remove opaque ks-page-freeroam-map" in low
        ):
            self.map_open = True
        elif (
            "goto hud.html" in low
            or "menustate updated /hud.html" in low
            or "pausemenu show" in low
            or "loading page ingame.html pause" in low
            or "menustate updated /ingame.html pause" in low
        ):
            self.map_open = False

        # Garage / Paintshop / Showroom / Setup UI detection (hides Speed Limit Sign & Blitzer Radar while in Garage!)
        if (
            "goto hud.html" in low
            or "menustate updated /hud.html" in low
        ):
            self.in_garage_ui = False
        elif any(k in low for k in (
            "ingame.html garage",
            "ingame.html car-selection",
            "ingame.html showroom",
            "ingame.html setup",
            "ingame.html paintshop",
            "ingame.html freeroam-garage",
            "ks-page-garage",
            "ks-page-paintshop",
            "carcustomizationrequestgotogarage",
        )):
            self.in_garage_ui = True

        idx = line.find("Navigate to poi ")
        if idx >= 0:
            rest = line[idx + len("Navigate to poi "):].strip()
            if rest:
                parts = rest.split(" ", 1)
                pid = parts[0].strip()
                pname = parts[1].strip() if len(parts) > 1 else pid
                self.nav_target = {"poi_id": pid, "name": pname}
        elif "Navigation cleared" in line:
            self.nav_target = None

    def _seek_latest(self, start_at_end: bool = True):
        latest = self._find_latest_log()
        if not latest:
            return
        if latest != self.active_path:
            self.active_path = latest
            self.nav_target = None
            self.map_open = False
            self.in_garage_ui = False
            self.current_log_track = ""
            try:
                size = os.path.getsize(latest)
                if start_at_end:
                    with open(latest, "r", encoding="utf-8", errors="ignore") as f:
                        f.seek(max(0, size - 262144))
                        for ln in f.read().splitlines():
                            self._parse_nav_line(ln)
                    self.file_pos = size
                else:
                    self.file_pos = 0
            except Exception:
                self.file_pos = 0

    def poll_events(self, active_oc: dict | None) -> list[dict]:
        """Returns a list of finalized Paintshop invoice dicts when 'Customization save' occurs."""
        self._seek_latest(start_at_end=False)
        if not self.active_path:
            return []
        try:
            size = os.path.getsize(self.active_path)
            if size < self.file_pos:
                self.file_pos = 0
            if size == self.file_pos:
                return []
            with open(self.active_path, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(self.file_pos)
                chunk = f.read()
                self.file_pos = f.tell()
        except Exception:
            return []

        invoices = []
        for line in chunk.splitlines():
            self._parse_nav_line(line)
            self._parse_activity_line(line)
            low = line.lower()

            if 'parameters: "paintshop"' in low or "[paintshopgamemode]" in low or "carcustomizationrequestgotogarage" in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                self.pending.clear()
                continue

            if "paintshop: exit" in low:
                self.in_paintshop = False
                self.pending.clear()
                continue

            if "selected part carcustomizationcategory_" in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                if "carcustomizationcategory_rims" in low:
                    self.pending["rims"] = self.CATEGORY_COSTS["rims"]
                elif "carcustomizationcategory_bodywork exterior" in low:
                    self.pending["exterior_paint"] = self.CATEGORY_COSTS["exterior_paint"]
                elif "carcustomizationcategory_bodywork interior" in low:
                    self.pending["interior_trim"] = self.CATEGORY_COSTS["interior_trim"]
                elif "caliper" in low:
                    self.pending["calipers"] = self.CATEGORY_COSTS["calipers"]
                elif "aero" in low or "spoiler" in low or "wing" in low or "bodykit" in low:
                    self.pending["aero"] = self.CATEGORY_COSTS["aero"]
                elif "livery" in low or "sticker" in low:
                    self.pending["livery"] = self.CATEGORY_COSTS["livery"]
                elif "mech" in low or "trim" in low or "engine" in low or "exhaust" in low:
                    self.pending["mech_trim"] = self.CATEGORY_COSTS["mech_trim"]
                else:
                    m = re.search(r"CarCustomizationCategory_([A-Za-z0-9_]+)", line)
                    cat_lbl = m.group(1) if m else "Visual Part"
                    self.pending[f"cat_{cat_lbl.lower()}"] = (f"{cat_lbl} Mod", 750)

            elif "rim selectchannel" in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                self.pending["rims"] = self.CATEGORY_COSTS["rims"]

            elif "setcarnumber " in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                self.pending["race_number"] = self.CATEGORY_COSTS["race_number"]

            m_set = re.search(r"presets[\\/]+([^\\/\s]+)\.mechanicalcarpreset", line, re.IGNORECASE)
            if m_set:
                self.last_preset_seen = m_set.group(1)

            m_dbg = re.search(r"\*\*\*DebugCar:\[([^\]]+)\]\s+[0-9a-f-]+/([^/\s]+)/([^\s(]+)", line)
            if m_dbg:
                dbg_car, preset_id, paint_id = m_dbg.group(1).strip(), m_dbg.group(2), m_dbg.group(3)
                if dbg_car:
                    self.last_car_seen = dbg_car
                prev_preset = (active_oc or {}).get("mech_preset") or self.last_preset_seen
                prev_paint = (active_oc or {}).get("raw_paint_id") or self.last_paint_seen
                if prev_preset and preset_id != prev_preset and self.in_paintshop:
                    self.pending["mech_trim"] = self.CATEGORY_COSTS["mech_trim"]
                if prev_paint and paint_id != prev_paint and self.in_paintshop:
                    self.pending["exterior_paint"] = self.CATEGORY_COSTS["exterior_paint"]
                self.last_preset_seen = preset_id
                self.last_paint_seen = paint_id

            m_parts = re.search(r"CarRenderer::commitMeshes start - ([^:]+):\s*\d+\s+lods,\s*(\d+)\s+custom parts", line)
            if m_parts:
                mesh_car = m_parts.group(1).strip()
                if mesh_car:
                    self.last_car_seen = mesh_car
                n_parts = int(m_parts.group(2))
                prev_parts = (active_oc or {}).get("custom_parts_count", self.last_custom_parts)
                if self.in_paintshop and n_parts > prev_parts:
                    added = n_parts - prev_parts
                    self.pending["custom_part"] = (f"Custom Parts (x{added})", added * 1200)
                self.last_custom_parts = n_parts

            if "[gameface] [info] customization save" in low:
                now = time.time()
                if now - self.last_save_ts >= 1.5 and self.pending:
                    self.last_save_ts = now
                    items = list(self.pending.values())
                    total = sum(cost for _, cost in items)
                    invoices.append({
                        "items": items,
                        "total": total,
                        "car_model": self.last_car_seen,
                        "paint_id": self.last_paint_seen,
                        "preset_id": self.last_preset_seen,
                        "custom_parts": self.last_custom_parts,
                    })
                    self.pending.clear()

        return invoices
