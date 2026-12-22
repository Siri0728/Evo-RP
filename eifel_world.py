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

# Single source of truth for Nordschleife Touristenfahrten Bridge-to-Gantry (BTG) geometry.
# Aligned to the actual Döttinger Höhe centerline from eifel_speed_limits.json (driving direction: NE -> SW):
#   Galgenkopf (NE):  ~4553, 4543 (130 sign)  |  Audi Gantry (FINISH, NE): 4321.4, 4684.1 (1.0m from line)
#   TF Barrier:        4041.4, 4816.3         |  Bilstein Bridge (START, SW): 3901.4, 4926.3 (20.5m from line)
#   Hatzenbach (SW):  ~3483, 5217 (70 sign)
BTG_GATE_XZ = (4041.4, 4816.3)       # Touristenfahrten entry/exit barrier (z_mp_tf)
BTG_BRIDGE_XZ = (3901.4, 4926.3)     # Bilstein Bridge — START of BTG lap (SW of TF, heading toward Hatzenbach)
BTG_GANTRY_XZ = (4321.4, 4684.1)     # Audi Gantry — END of BTG lap (NE of TF, coming off Döttinger Höhe)


def btg_crossed_bridge(x: float, z: float, speed_kmh: float, radius: float = 32.0, center_xz: tuple | None = None) -> bool:
    """True when crossing the BTG start zone (strict road-width trigger, never reaches parking lot/roundabout)."""
    cx, cz = center_xz if center_xz is not None else BTG_BRIDGE_XZ
    return math.hypot(x - cx, z - cz) <= radius and speed_kmh >= 40.0


def btg_at_gantry(x: float, z: float, radius: float = 35.0, center_xz: tuple | None = None) -> bool:
    """True when crossing the BTG finish zone (strict road-width trigger on Döttinger Höhe)."""
    cx, cz = center_xz if center_xz is not None else BTG_GANTRY_XZ
    return math.hypot(x - cx, z - cz) <= radius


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
        "engine":         ("Engine / Power Upgrade", 2800),
        "mech_trim":      ("Mechanical Trim / Preset", 2500),
        "suspension":     ("Suspension / Chassis", 1600),
        "exhaust":        ("Exhaust System", 1400),
        "brakes":         ("Brakes Upgrade", 1200),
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
        self._paintshop_exit_ts = 0.0
        self.in_garage_ui = False   # True whenever AC EVO is in Garage / Paintshop / Showroom / Setup UI (hides driving overlays!)
        self.pending = {}
        self.pending_part_stack = []   # Ordered [(cat_key, (label, cost))] matching live mesh-backed custom parts count delta
        self.browsed_part_cat = None   # Last clicked customization category (label/cost hint only — never billed by itself!)
        self.removed_custom_count = 0  # How many previously-installed custom parts are currently removed below entry baseline
        self.last_car_seen = ""
        self.last_paint_seen = ""
        self.last_preset_seen = ""
        self.last_custom_parts = 0
        self._entry_paint = None
        self._entry_preset = None
        self._entry_custom_parts = None
        self.last_save_ts = 0.0
        self.nav_target = None
        self.map_open = False
        self.leaderboard_open = False
        self.in_car_select = False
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
                    elif self.active_activity.get("finished"):
                        sx, sz = self.active_activity["start_xz"]
                        if math.hypot(tp_xz[0] - sx, tp_xz[1] - sz) <= 180.0:
                            self.active_activity["lights_out"] = False
                            self.active_activity["start_ts"] = None
                            self.active_activity["finished"] = False
                            self.active_activity["microsectors"] = 0
                            self.activity_events.append(("activity_restart", {**self.active_activity, "explicit_restart": True, "reason": f"tp_after_fin:{line[:120]}"}))
                except Exception:
                    pass

        m_lb = re.search(r"Leaderboards_Report\s+#(\d+)\s+with\s+(\d+)\s+entries", line)
        if m_lb:
            ev_id, cnt = m_lb.group(1), int(m_lb.group(2))
            if ev_id != self._last_lb_event_id:
                same_active = bool(self.active_activity and self.active_activity.get("event_id") == ev_id)
                self._last_lb_event_id = ev_id
                self._last_lb_entries = cnt
                if not same_active and not (self.active_activity and self.active_activity.get("lb_refs")):
                    self._last_lb_refs = {}
            else:
                self._last_lb_entries = max(self._last_lb_entries, cnt)
            if self.active_activity:
                if not self.active_activity.get("event_id") or self.active_activity.get("event_id") == ev_id:
                    self.active_activity["event_id"] = ev_id
                self.active_activity["lb_entries"] = max(self.active_activity.get("lb_entries", 0), self._last_lb_entries)
                if self._last_lb_refs:
                    merged = dict(self._last_lb_refs)
                    merged.update(self.active_activity.get("lb_refs") or {})
                    self.active_activity["lb_refs"] = merged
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
                    # AC EVO logs BOTH transitions for a single launch! Only arm start_ts ONCE per run.
                    if not self.active_activity.get("lights_out") or self.active_activity.get("finished"):
                        self.active_activity["lights_out"] = True
                        self.active_activity["start_ts"] = now
                        self.active_activity["finished"] = False
                        self.activity_events.append(("activity_go", {"ts": now, "restart": False}))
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
                    # Only emit restart when coming back into a real countdown from a finished run or explicit restart;
                    # log the exact phase line so mid-stage spurious transitions are ignored and visible in debug log!
                    if self.active_activity.get("finished"):
                        self.active_activity["lights_out"] = False
                        self.active_activity["start_ts"] = None
                        self.active_activity["finished"] = False
                        self.active_activity["microsectors"] = 0
                        self.activity_events.append(("activity_restart", {**self.active_activity, "explicit_restart": True, "reason": f"phase_after_fin:{line[:120]}"}))
                    elif was_started:
                        self.activity_events.append(("activity_debug", {"reason": f"ignored_phase:{line[:140]}"}))
                else:
                    self.activity_events.append(("session_restart", {"ts": now}))
                return

        if "[onUserActivityCommand]" in line and "FreeRoamActivityCommand_RESTART" in line:
            self.activity_teleport_grace_until = max(self.activity_teleport_grace_until, now + 14.0)
            if self.active_activity:
                self.active_activity["lights_out"] = False
                self.active_activity["start_ts"] = None
                self.active_activity["finished"] = False
                self.active_activity["microsectors"] = 0
                self.activity_events.append(("activity_restart", {**self.active_activity, "explicit_restart": True, "reason": f"cmd_restart:{line[:120]}"}))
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

    def _exit_paintshop(self, mark_cooldown: bool = True):
        self.in_paintshop = False
        if mark_cooldown:
            self._paintshop_exit_ts = time.time()
        self.pending.clear()
        self.pending_part_stack.clear()
        self.browsed_part_cat = None
        self.removed_custom_count = 0
        self._entry_paint = None
        self._entry_preset = None
        self._entry_custom_parts = None

    def _parse_nav_line(self, line: str):
        # Track/map load detection from AC EVO log as secondary signal for Eifel vs Circuit sessions
        m_trk = re.search(r"(?:loading track|track_id|trackname|selected track)[:=\s\"']+([a-z0-9_\-]+)", line.lower())
        if m_trk:
            cand_t = m_trk.group(1).strip()
            if len(cand_t) >= 3 and (any(k in cand_t for k in _CIRCUIT_TRACK_KEYS) or any(k in cand_t for k in _EIFEL_TRACK_KEYS)):
                self.current_log_track = cand_t

        low = line.lower()
        if "[gameface]" not in low:
            return
        # World Map open / close detection (check close FIRST so 'unloading page ... freeroam-map' never matches 'loading page'!)
        if (
            "goto hud.html" in low
            or "menustate updated /hud.html" in low
            or "ingame.html hud" in low
            or "pausemenu show" in low
            or "loading page ingame.html pause" in low
            or "menustate updated /ingame.html pause" in low
            or "unloading page ingame.html freeroam-map" in low
            or "close freeroam-map" in low
            or "hide freeroam-map" in low
            or "leaving freeroam-map" in low
        ):
            self.map_open = False
        elif (
            "loading page ingame.html freeroam-map" in low
            or "menustate updated /ingame.html freeroam-map" in low
        ):
            self.map_open = True

        # Garage / Paintshop / Showroom / Setup / Leaderboard / Car-Selection UI detection
        if (
            "goto hud.html" in low
            or "menustate updated /hud.html" in low
            or "ingame.html hud" in low
        ):
            self.in_garage_ui = False
            self._exit_paintshop(mark_cooldown=False)
            self.leaderboard_open = False
            self.in_car_select = False
        elif any(k in low for k in (
            "unloading page ingame.html leaderboard",
            "close leaderboard",
            "hide leaderboard",
            "leaving leaderboard",
        )):
            self.leaderboard_open = False
        elif any(k in low for k in (
            "ingame.html leaderboard",
            "ks-page-leaderboard",
            "page leaderboard",
            "leaderboards.html",
        )):
            self.leaderboard_open = True
            self._exit_paintshop(mark_cooldown=False)
        elif any(k in low for k in (
            "unloading page ingame.html car-selection",
            "close car-selection",
            "hide car-selection",
            "leaving car-selection",
        )):
            self.in_car_select = False
        elif any(k in low for k in (
            "ingame.html car-selection",
            "ks-page-car-selection",
            "car-selection",
            "carselection",
        )):
            self.in_car_select = True
            self.in_garage_ui = True
            self._exit_paintshop(mark_cooldown=True)
        elif any(k in low for k in (
            "unloading page ingame.html paintshop",
            "close paintshop",
            "hide paintshop",
            "leaving paintshop",
            "exit paintshop",
        )):
            self._exit_paintshop(mark_cooldown=True)
        elif any(k in low for k in (
            "ingame.html paintshop",
            "ks-page-paintshop",
        )):
            self.in_garage_ui = True
            self.in_car_select = False
            self.in_paintshop = True
        elif any(k in low for k in (
            "ingame.html garage",
            "ingame.html showroom",
            "ingame.html setup",
            "ingame.html freeroam-garage",
            "ingame.html options",
            "ingame.html settings",
            "ingame.html replay",
            "ks-page-garage",
            "carcustomizationrequestgotogarage",
        )):
            self.in_garage_ui = True
            if "paintshop" not in low:
                self._exit_paintshop(mark_cooldown=True)
        elif any(k in low for k in (
            "mainmenu", "main-menu", "main_menu", "start-screen",
            "ingame.html main", "goto main", "menu.html", "loading page main",
            "leaving session", "exit session", "session ended",
            "returntomainmenu", "return to main", "back to menu", "exittomenu", "end session",
        )):
            self._exit_paintshop(mark_cooldown=True)
        elif "menustate updated /" in low and "paintshop" not in low:
            self._exit_paintshop(mark_cooldown=True)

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
            self.leaderboard_open = False
            self.in_car_select = False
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

            if any(k in low for k in (
                "paintshop: exit", "exit paintshop", "exiting paintshop",
                "leave paintshop", "leaving paintshop", "close paintshop",
                "unloading page ingame.html paintshop", "carcustomizationrequestgotogarage",
                "loading page ingame.html car-selection", "loading page ingame.html garage",
                "loading page ingame.html showroom", "loading page ingame.html freeroam-garage",
                "goto garage", "back to garage", "return to garage",
                "mainmenu", "main-menu", "main_menu", "returntomainmenu", "return to main",
                "back to menu", "exittomenu", "exit session", "leaving session", "end session",
            )):
                self._exit_paintshop(mark_cooldown=True)
                continue

            # Ignore trailing customization teardown lines for 0.8s after exiting Paintshop
            in_exit_cd = (time.time() - float(getattr(self, "_paintshop_exit_ts", 0.0))) < 0.8

            if not in_exit_cd and ('parameters: "paintshop"' in low or "[paintshopgamemode]" in low):
                self.in_paintshop = True
                self.in_car_select = False
                self.in_garage_ui = True
                self._paintshop_exit_ts = 0.0
                self.pending.clear()
                self.pending_part_stack.clear()
                self.browsed_part_cat = None
                self.removed_custom_count = 0
                self._entry_paint = (active_oc or {}).get("raw_paint_id") or None
                self._entry_preset = (active_oc or {}).get("mech_preset") or None
                self._entry_custom_parts = int(active_oc["custom_parts_count"]) if (active_oc and "custom_parts_count" in active_oc) else None
                continue

            # Explicit revert / undo / cancel inside paintshop clears trial entries
            if self.in_paintshop and any(k in low for k in (
                "customization cancel", "customization revert", "customization reset",
                "paintshop cancel", "revert all", "restore default",
            )):
                self.pending.clear()
                self.pending_part_stack.clear()
                self.browsed_part_cat = None
                continue

            if not in_exit_cd and "selected part carcustomizationcategory_" in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                is_revert = any(k in low for k in ("remove", "unequip", "deselect", "none", "stock", "default", "factory", "original"))
                cat_key = None
                if "carcustomizationcategory_rims" in low:
                    cat_key = "rims"
                elif "carcustomizationcategory_bodywork exterior" in low:
                    cat_key = "exterior_paint"
                elif "carcustomizationcategory_bodywork interior" in low:
                    cat_key = "interior_trim"
                elif "caliper" in low:
                    cat_key = "calipers"
                elif "aero" in low or "spoiler" in low or "wing" in low or "bodykit" in low or "bumper" in low or "skirt" in low or "diffuser" in low or "hood" in low:
                    cat_key = "aero"
                elif "livery" in low or "sticker" in low or "decal" in low:
                    cat_key = "livery"
                elif any(k in low for k in ("engine", "power", "turbo", "ecu", "intake", "supercharg", "drivetrain", "gearbox")):
                    cat_key = "engine"
                elif any(k in low for k in ("exhaust", "muffler", "pipe")):
                    cat_key = "exhaust"
                elif any(k in low for k in ("suspension", "coilover", "spring", "chassis", "rollcage", "cage")):
                    cat_key = "suspension"
                elif "brake" in low:
                    cat_key = "brakes"
                elif "mech" in low or "trim" in low or "preset" in low:
                    cat_key = "mech_trim"
                else:
                    m = re.search(r"CarCustomizationCategory_([A-Za-z0-9_]+)", line)
                    cat_lbl = m.group(1) if m else "Visual Part"
                    cat_key = f"cat_{cat_lbl.lower()}"
                    if cat_key not in self.CATEGORY_COSTS:
                        self.CATEGORY_COSTS[cat_key] = (f"{cat_lbl} Mod", 750)
                if is_revert:
                    self.pending.pop(cat_key, None)
                    self.pending_part_stack = [it for it in self.pending_part_stack if it[0] != cat_key]
                    if self.browsed_part_cat == cat_key:
                        self.browsed_part_cat = None
                elif cat_key in ("interior_trim", "calipers", "livery"):
                    # Non-mesh-count visual categories: record until reverted/removed
                    self.pending[cat_key] = self.CATEGORY_COSTS[cat_key]
                    self.browsed_part_cat = cat_key
                else:
                    # Mesh-count / DebugCar-verified categories (rims, aero, engine, exhaust, suspension, brakes, paint, mech_trim):
                    # Remember as hint only; confirmed & billed ONLY when commitMeshes / DebugCar shows an actual net change!
                    self.browsed_part_cat = cat_key
            elif not in_exit_cd and any(k in low for k in ("selectpaint", "setpaint", "exterior paint", "selected paint")):
                self.in_paintshop = True
                self.in_garage_ui = True
                m_p = re.search(r"(?:paint|color)[:=\s\"']+([A-Za-z0-9_\- ]+)", line, re.IGNORECASE)
                if m_p:
                    new_p = m_p.group(1).strip()
                    self.last_paint_seen = new_p
                    if self._entry_paint is None:
                        self._entry_paint = (active_oc or {}).get("raw_paint_id") or new_p
                    if new_p != self._entry_paint:
                        self.pending["exterior_paint"] = self.CATEGORY_COSTS["exterior_paint"]
                    else:
                        self.pending.pop("exterior_paint", None)

            elif not in_exit_cd and "rim selectchannel" in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                self.browsed_part_cat = "rims"

            elif not in_exit_cd and "setcarnumber " in low:
                self.in_paintshop = True
                self.in_garage_ui = True
                if re.search(r"setcarnumber\s+(0|none|off|\"\")", low):
                    self.pending.pop("race_number", None)
                else:
                    self.pending["race_number"] = self.CATEGORY_COSTS["race_number"]

            m_set = re.search(r"presets[\\/]+([^\\/\s]+)\.mechanicalcarpreset", line, re.IGNORECASE)
            if m_set:
                self.last_preset_seen = m_set.group(1)

            m_dbg = re.search(r"\*\*\*DebugCar:\[([^\]]+)\]\s+[0-9a-f-]+/([^/\s]+)/([^\s(]+)", line)
            if m_dbg:
                dbg_car, preset_id, paint_id = m_dbg.group(1).strip(), m_dbg.group(2), m_dbg.group(3)
                car_changed = bool(dbg_car and self.last_car_seen and dbg_car.lower() != self.last_car_seen.lower())
                if dbg_car:
                    self.last_car_seen = dbg_car
                if car_changed:
                    self.pending.clear()
                    self.pending_part_stack.clear()
                    self.browsed_part_cat = None
                    self.removed_custom_count = 0
                    self.last_custom_parts = 0
                    self._entry_preset = preset_id
                    self._entry_paint = paint_id
                    self._entry_custom_parts = None
                if self._entry_preset is None:
                    self._entry_preset = (active_oc or {}).get("mech_preset") or preset_id
                if self._entry_paint is None:
                    self._entry_paint = (active_oc or {}).get("raw_paint_id") or paint_id
                if self.in_paintshop:
                    if self._entry_preset and preset_id != self._entry_preset:
                        self.pending["mech_trim"] = self.CATEGORY_COSTS["mech_trim"]
                    else:
                        self.pending.pop("mech_trim", None)
                    if self._entry_paint and paint_id != self._entry_paint:
                        self.pending["exterior_paint"] = self.CATEGORY_COSTS["exterior_paint"]
                    else:
                        self.pending.pop("exterior_paint", None)
                self.last_preset_seen = preset_id
                self.last_paint_seen = paint_id

            m_parts = re.search(r"CarRenderer::commitMeshes start - ([^:]+):\s*\d+\s+lods,\s*(\d+)\s+custom parts", line)
            if m_parts:
                mesh_car = m_parts.group(1).strip()
                car_changed = bool(mesh_car and self.last_car_seen and mesh_car.lower() != self.last_car_seen.lower())
                if mesh_car:
                    self.last_car_seen = mesh_car
                n_parts = int(m_parts.group(2))
                if car_changed or self._entry_custom_parts is None:
                    if car_changed:
                        self.pending.clear()
                        self.pending_part_stack.clear()
                        self.browsed_part_cat = None
                        self.removed_custom_count = 0
                        self.last_paint_seen = ""
                        self.last_preset_seen = ""
                    self._entry_custom_parts = n_parts if car_changed else (int(active_oc["custom_parts_count"]) if (active_oc and "custom_parts_count" in active_oc) else n_parts)
                if self.in_paintshop:
                    delta = n_parts - int(self._entry_custom_parts or 0)
                    # Clear old mesh-backed keys from pending before rebuilding exact live active set
                    mesh_keys = {k for k, _ in self.pending_part_stack} | {"custom_part"}
                    for mk in mesh_keys:
                        self.pending.pop(mk, None)
                    if delta <= 0:
                        self.pending_part_stack.clear()
                        self.removed_custom_count = max(0, -delta)
                    else:
                        self.removed_custom_count = 0
                        # Grow or shrink stack to match EXACT number of fitted extra parts!
                        while len(self.pending_part_stack) < delta:
                            ck = self.browsed_part_cat or "custom_part"
                            if ck not in self.CATEGORY_COSTS:
                                ck = "custom_part"
                            # Avoid duplicating key names in dict; keep unique label if multiple of same category
                            self.pending_part_stack.append((ck, self.CATEGORY_COSTS[ck]))
                        if len(self.pending_part_stack) > delta:
                            # Remove last-added/trial part(s) first; if browsed_part_cat is in stack, drop that one!
                            while len(self.pending_part_stack) > delta:
                                drop_idx = len(self.pending_part_stack) - 1
                                if self.browsed_part_cat:
                                    for idx in range(len(self.pending_part_stack) - 1, -1, -1):
                                        if self.pending_part_stack[idx][0] == self.browsed_part_cat:
                                            drop_idx = idx
                                            break
                                self.pending_part_stack.pop(drop_idx)
                        counts = {}
                        for ck, (lbl, cost) in self.pending_part_stack:
                            if ck in counts:
                                prev_lbl, prev_c, prev_n = counts[ck]
                                counts[ck] = (lbl, prev_c + cost, prev_n + 1)
                            else:
                                counts[ck] = (lbl, cost, 1)
                        for ck, (lbl, cost, n_cnt) in counts.items():
                            self.pending[ck] = (f"{lbl} (x{n_cnt})" if n_cnt > 1 else lbl, cost)
                self.last_custom_parts = n_parts

            if "[gameface] [info] customization save" in low:
                now = time.time()
                rem_cnt = int(getattr(self, "removed_custom_count", 0) or 0)
                if now - self.last_save_ts >= 1.5 and (self.pending or rem_cnt > 0):
                    self.last_save_ts = now
                    items_keyed = list(self.pending.items())
                    items = [v for _, v in items_keyed]
                    total = sum(cost for _, cost in items)
                    invoices.append({
                        "items": items,
                        "items_keyed": items_keyed,
                        "removed_custom_count": rem_cnt,
                        "total": total,
                        "car_model": self.last_car_seen,
                        "paint_id": self.last_paint_seen,
                        "preset_id": self.last_preset_seen,
                        "custom_parts": self.last_custom_parts,
                    })
                    self.pending.clear()
                    self.pending_part_stack.clear()
                    self.browsed_part_cat = None
                    self.removed_custom_count = 0
                    self._entry_paint = self.last_paint_seen or self._entry_paint
                    self._entry_preset = self.last_preset_seen or self._entry_preset
                    self._entry_custom_parts = self.last_custom_parts
                elif now - self.last_save_ts >= 1.5:
                    # Saved with zero net changes (all trial parts removed) — refresh baseline & charge nothing!
                    self.last_save_ts = now
                    self.pending_part_stack.clear()
                    self.browsed_part_cat = None
                    self.removed_custom_count = 0
                    self._entry_paint = self.last_paint_seen or self._entry_paint
                    self._entry_preset = self.last_preset_seen or self._entry_preset
                    self._entry_custom_parts = self.last_custom_parts

        if len(self.activity_events) > 64:
            del self.activity_events[:-64]
        return invoices
