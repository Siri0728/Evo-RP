import concurrent.futures
import html as html_lib
import json
import math
import os
import random
import re
import threading
import time
import urllib.request

from catalog_data import CAR_BY_ID, CAR_CATALOG, CARGO_RANK, EIFEL_SPRINT_ROUTES, JOB_RATES_LIVE, LICENSE_ORDER, TIME_TRIAL_ROUTES
from economy import CareerEconomy, ROAD_ROUTER, btg_at_gantry, btg_crossed_bridge, compute_level_from_xp, format_mmss, format_variant_trim, pick_random_variant_trim
from paths import bundle_path, data_path
from telemetry import TelemetryState

ACEVO_RACES_CACHE_FILE = data_path("acevo_races_cache.json")
RP_DATA_FILE = bundle_path("eifel_rp_data.json")
_RP_DATA_CACHE = {"mtime": 0.0, "data": None}
_DEFAULT_NAMES = [
    "Lukas M.", "Jonas K.", "Leon W.", "Felix S.", "Hannah M.", "Emma K.",
    "Mia S.", "Sofia B.", "Marco R.", "Claire D.", "Oliver T.", "Kenji T.",
]
_DEFAULT_CARGO = [
    {"name": "Fresh Espresso Beans", "size": "small", "fragile": False, "venues": ["Restaurant", "Hotel"]},
    {"name": "Hot Tomato Soup Crates", "size": "small", "fragile": True, "venues": ["Restaurant", "Hotel"]},
    {"name": "Signed Race Documents", "size": "small", "fragile": False, "venues": ["Meeting Point", "POI"]},
    {"name": "Glass Trophy Cases", "size": "small", "fragile": True, "venues": ["POI", "Hotel"]},
    {"name": "Ceramic Brake Rotors", "size": "medium", "fragile": True, "venues": ["Garage", "POI"]},
    {"name": "Semi-Slick Tyre Set", "size": "large", "fragile": False, "venues": ["Garage"]},
]


def _load_rp_data() -> dict:
    try:
        mt = os.path.getmtime(RP_DATA_FILE) if os.path.exists(RP_DATA_FILE) else 0.0
        if _RP_DATA_CACHE["data"] is not None and mt == _RP_DATA_CACHE["mtime"]:
            return _RP_DATA_CACHE["data"]
        if os.path.exists(RP_DATA_FILE):
            with open(RP_DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                _RP_DATA_CACHE["mtime"] = mt
                _RP_DATA_CACHE["data"] = d
                return d
    except Exception:
        pass
    return {"people_names": _DEFAULT_NAMES, "cargo_items": _DEFAULT_CARGO}


_RECENT_PEOPLE = []
_RECENT_CARGO = []


def _pick_person_name() -> str:
    names = _load_rp_data().get("people_names") or _DEFAULT_NAMES
    valid = [str(n).strip() for n in names if str(n).strip()]
    pool = valid or _DEFAULT_NAMES
    fresh = [n for n in pool if n not in _RECENT_PEOPLE]
    chosen = random.choice(fresh or pool)
    _RECENT_PEOPLE.append(chosen)
    max_hist = max(1, min(60, len(pool) - 10))
    if len(_RECENT_PEOPLE) > max_hist:
        del _RECENT_PEOPLE[:-max_hist]
    return chosen


def _pick_cargo_item(fragile: bool, origin_type: str, dest_type: str, eff_rank: int) -> str:
    items = _load_rp_data().get("cargo_items") or _DEFAULT_CARGO
    valid = [it for it in items if isinstance(it, dict) and it.get("name")]
    if not valid:
        return "Fragile Glassware" if fragile else "Express Parcel"
    by_frag = [it for it in valid if bool(it.get("fragile")) == bool(fragile)] or valid
    v_types = {origin_type, dest_type}
    by_venue = [it for it in by_frag if any(v in v_types for v in (it.get("venues") or []))]
    # Use 80% venue-matched & 20% cross-venue pool so every single cargo item in eifel_rp_data.json rotates naturally
    pool = by_venue if (by_venue and random.random() < 0.80) else by_frag
    size_pref = "large" if eff_rank >= 3 else ("medium" if eff_rank == 2 else "small")
    by_size = [it for it in pool if str(it.get("size", "")).lower() == size_pref]
    cand = by_size or pool
    fresh = [it for it in cand if str(it["name"]) not in _RECENT_CARGO]
    chosen = random.choice(fresh or cand)
    nm = str(chosen["name"])
    _RECENT_CARGO.append(nm)
    max_hist = max(1, min(50, len(valid) - 10))
    if len(_RECENT_CARGO) > max_hist:
        del _RECENT_CARGO[:-max_hist]
    return nm


def _norm_car_tokens(text: str) -> tuple[set[str], str]:
    base = re.split(r"\s+-\s+", (text or "").strip())[0].lower()
    base = re.sub(r"[^a-z0-9\s]+", " ", base)
    toks = {t for t in base.split() if t and t not in ("the", "standard", "pack", "aero", "edition")}
    glued = re.sub(r"\s+", "", base)
    return toks, glued


def match_acevo_car_to_catalog(raw_car_name: str) -> dict | None:
    """Matches an acevo.gg car label (e.g. 'Porsche 911 GT3 R Rennsport (992) - GT3') to our CAR_CATALOG."""
    q_toks, q_glued = _norm_car_tokens(raw_car_name)
    if not q_toks:
        return None
    best = None
    best_score = 0.0
    for car in CAR_CATALOG:
        c_toks, c_glued = _norm_car_tokens(car["name"])
        if q_glued == c_glued:
            return car
        inter = len(q_toks & c_toks)
        union = len(q_toks | c_toks)
        score = inter / max(1, union)
        if q_glued in c_glued or c_glued in q_glued:
            score += 0.35
        q_brand = next((b for b in ("ferrari", "porsche", "bmw", "audi", "mercedes", "ford", "mazda", "lamborghini", "lotus", "toyota", "honda", "alfa", "alpine", "hyundai", "caterham", "ktm", "maserati", "dallara", "lancia", "peugeot", "renault", "volkswagen", "vw", "mini", "abarth", "chevrolet", "datsun", "morgan") if b in q_glued), None)
        if q_brand and q_brand not in c_glued and not (q_brand == "vw" and "volkswagen" in c_glued):
            score -= 0.6
        if score > best_score:
            best_score = score
            best = car
    return best if best_score >= 0.42 else None


def _infer_acevo_license(car_class: str, title: str, sr_req: str, matched_cars: list[dict], track: str = "") -> str:
    cl = f"{car_class} {title} {track}".lower()
    if "f1" in cl or "formula" in cl or any(c.get("race_class") == "f1" for c in matched_cars):
        return "FIA Super"
    if "gt3" in cl or "enduro" in cl or "endurance" in cl or "gt2" in cl or ("cup" in cl and "mx-5" not in cl and "roadster" not in cl):
        if any(c.get("race_class") in ("gt3", "cup_gt2") for c in matched_cars) or "gt3" in cl or "enduro" in cl or "sr " in sr_req.lower():
            return "International A"
    if "24h" in cl or "nordschleife" in cl or "the ring" in cl:
        return "Nordschleife DPN"
    if "gt4" in cl or "tcr" in cl or "ferrari" in cl or "supercar" in cl or any(float(c.get("price", 0)) >= 110000 for c in matched_cars):
        return "National B"
    return "National C"


class AcevoGGScheduleFetcher:
    """Non-blocking background scraper for official acevo.gg Daily Races (15-min TTL + disk cache)."""

    def __init__(self):
        self.races = []
        self.last_fetch_ts = 0.0
        self.last_error = ""
        self.fetching = False
        self._lock = threading.Lock()
        self._load_cache()

    def _load_cache(self):
        try:
            if os.path.exists(ACEVO_RACES_CACHE_FILE):
                with open(ACEVO_RACES_CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("races"), list):
                    self.races = data["races"]
                    self.last_fetch_ts = float(data.get("ts", 0.0))
        except Exception:
            pass

    def _save_cache(self):
        try:
            with open(ACEVO_RACES_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump({"ts": self.last_fetch_ts, "races": self.races}, f, indent=2)
        except Exception:
            pass

    @staticmethod
    def _http_get(url: str, timeout: float = 8.0) -> str:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ACEVO-Career-Overlay/2.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "ignore")

    @staticmethod
    def _strip_tags(s: str) -> str:
        s = re.sub(r"<[^>]+>", " ", s or "")
        return re.sub(r"\s+", " ", html_lib.unescape(s)).strip()

    def _parse_event_detail(self, eid: str) -> tuple[list[str], str]:
        try:
            eh = self._http_get(f"https://acevo.gg/events/{eid}", timeout=7.0)
        except Exception:
            return [], ""
        cars = []
        cc_idx = eh.find("Classes &amp; Cars")
        if cc_idx != -1:
            sub = eh[cc_idx:cc_idx + 4500]
            for stop in ("Coach Dave", "Upcoming Schedule", "Practice Servers"):
                si = sub.find(stop)
                if si != -1:
                    sub = sub[:si]
            txt = re.sub(r"<[^>]+>", "\n", sub)
            for raw_ln in html_lib.unescape(txt).splitlines():
                ln = re.sub(r"\s+", " ", raw_ln).strip()
                if " - " in ln and 6 <= len(ln) <= 90 and not ln.lower().startswith(("more ", "http")):
                    if ln not in cars:
                        cars.append(ln)
        sr_req = ""
        sr_idx = eh.find("Safety Rating Requirements")
        if sr_idx != -1:
            sr_sub = eh[sr_idx:sr_idx + 700]
            sd = sr_sub.find("Session Details")
            if sd != -1:
                sr_sub = sr_sub[:sd]
            clean_sr = self._strip_tags(sr_sub).replace("Safety Rating Requirements", "").strip()
            if clean_sr:
                sr_req = clean_sr[:42]
        return cars, sr_req

    def fetch_now(self) -> list[dict]:
        try:
            main_html = self._http_get("https://acevo.gg/daily-races", timeout=9.0)
        except Exception as exc:
            with self._lock:
                self.last_error = f"Offline ({exc.__class__.__name__})"
                self.fetching = False
            return self.races

        parsed = []
        title_matches = list(re.finditer(r'<h3[^>]*class="[^"]*display-200[^"]*"[^>]*>\s*<a[^>]+href="/events/(\d+)"[^>]*>(.*?)</a>\s*</h3>', main_html, re.S))
        for i, m in enumerate(title_matches):
            eid = m.group(1)
            title = self._strip_tags(m.group(2))
            pre = main_html[max(0, m.start() - 1200):m.start()]
            end_pos = title_matches[i + 1].start() - 1200 if (i + 1 < len(title_matches)) else len(main_html)
            body = main_html[m.end():max(m.end(), end_pos)]

            cat = "Quick Race" if "Quick Race" in pre else "Daily Race"
            sr_m = re.search(r'class="sr_requirement[^"]*"[^>]*>(.*?)</span>', body, re.S)
            sr_req = self._strip_tags(sr_m.group(1)) if sr_m else "Open to all"

            sess_parts = []
            for sm in re.finditer(r'class="title-400[^"]*"[^>]*>\s*(\d+)\s*<span[^>]*>(.*?)</span>.*?class="label[^"]*"[^>]*>(.*?)</span>', body, re.S):
                num, unit, lbl = sm.group(1), self._strip_tags(sm.group(2)), self._strip_tags(sm.group(3))
                short_l = lbl[0].upper() if lbl else ""
                if lbl.lower() == "race":
                    sess_parts.append(f"{num}{unit[0] if unit else ''} Race" if unit.lower().startswith("m") else f"{num} {unit} Race")
                else:
                    sess_parts.append(f"{num}{unit[0] if unit else ''} {short_l}")
            fmt_txt = " · ".join(sess_parts) if sess_parts else "Daily Race"

            pitstops = "Pitstops" if ("No Pitstops" not in body and "Pitstops" in body) else "No Pitstops"

            trk_m = re.search(r"Track\s*</dt>\s*<dd[^>]*>(.*?)</dd>", body, re.S)
            track = self._strip_tags(trk_m.group(1)) if trk_m else "TBA"

            cls_m = re.search(r"Class\s*</dt>\s*<dd[^>]*>(.*?)</dd>", body, re.S)
            car_class = self._strip_tags(cls_m.group(1)) if cls_m else "Open"

            times = []
            for tm in re.finditer(r"\b(\d{1,2}:\d{2}\s*(?:AM|PM))\b", body):
                tv = tm.group(1).strip()
                if tv not in times:
                    times.append(tv)
                if len(times) >= 2:
                    break

            parsed.append({
                "event_id": eid,
                "title": title,
                "category": cat,
                "track": track,
                "car_class": car_class,
                "format_txt": fmt_txt,
                "pitstops": pitstops,
                "sr_req": sr_req,
                "next_times": times,
                "cars": [],
                "url": f"https://acevo.gg/events/{eid}",
            })

        if parsed:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(parsed))) as ex:
                futs = {ex.submit(self._parse_event_detail, r["event_id"]): r for r in parsed}
                for fut, rec in futs.items():
                    try:
                        cars, sr_det = fut.result(timeout=8.0)
                        rec["cars"] = cars
                        if sr_det and ("sr" in sr_det.lower() or "open" in sr_det.lower()):
                            rec["sr_req"] = sr_det
                    except Exception:
                        pass

        with self._lock:
            if parsed:
                self.races = parsed
                self.last_fetch_ts = time.time()
                self.last_error = ""
                self._save_cache()
            else:
                self.last_error = "No races parsed from acevo.gg"
            self.fetching = False
        return self.races

    def ensure_fresh(self, force: bool = False):
        now = time.time()
        with self._lock:
            if self.fetching:
                return
            if not force and self.races and (now - self.last_fetch_ts < 900.0):
                return
            self.fetching = True
        threading.Thread(target=self.fetch_now, daemon=True).start()


# Mode-specific randomly assigned contract tiers
# Tuned for real Eifel road loops around the Nordschleife, villages, and traffic
# Clean 3-step Pay Multipliers: 1.00x (Regular/Sightseeing) | 1.25x (Urgent) | 1.50x (Strict/Fragile/Daredevil/Hot Lap)
TAXI_TIERS = {
    "regular":   {"label": "REGULAR",   "weight": 32, "pay_mult": 1.00, "sec_per_km": 105, "buffer_sec": 110, "integrity": True,  "strict_speed": False},
    "chauffeur": {"label": "STRICT",    "weight": 34, "pay_mult": 1.50, "sec_per_km": 122, "buffer_sec": 135, "integrity": True,  "strict_speed": True},
    "daredevil": {"label": "DAREDEVIL", "weight": 20, "pay_mult": 1.50, "sec_per_km": 105, "buffer_sec": 110, "integrity": False, "strict_speed": False},
    "hurry":     {"label": "URGENT",    "weight": 14, "pay_mult": 1.25, "sec_per_km": 60,  "buffer_sec": 50,  "integrity": False, "strict_speed": False},
}

FREIGHT_TIERS = {
    "regular": {"label": "REGULAR", "weight": 60, "pay_mult": 1.00, "sec_per_km": 105, "buffer_sec": 110, "integrity": False},
    "fragile": {"label": "FRAGILE", "weight": 20, "pay_mult": 1.50, "sec_per_km": 120, "buffer_sec": 130, "integrity": True},
    "express": {"label": "URGENT",  "weight": 20, "pay_mult": 1.25, "sec_per_km": 60,  "buffer_sec": 50,  "integrity": False},
}

DELIVERY_TIERS = {
    "regular": {"label": "REGULAR", "weight": 75, "pay_mult": 1.00, "sec_per_km": 110, "buffer_sec": 140, "integrity": False},
    "hurry":   {"label": "URGENT",  "weight": 25, "pay_mult": 1.25, "sec_per_km": 66,  "buffer_sec": 72,  "integrity": False},
}

URGENT_MIN_LEVEL = 3
URGENT_MIN_RATING = 4.0
TAXI_MIN_LEVEL = 2
TAXI_MIN_CARGO = 10

TF_TAXI_TIERS = {
    "sightseeing": {"label": "SIGHTSEEING", "weight": 50, "pay_mult": 1.00, "integrity": False},
    "hotlap":      {"label": "HOT LAP",     "weight": 25, "pay_mult": 1.50, "integrity": False},
    "daredevil":   {"label": "DAREDEVIL",   "weight": 25, "pay_mult": 1.50, "integrity": False},
}

VIP_MIN_PRICE = 65000.0  # VIP Shuttle / VIP Strict requires an expensive car (>= 65,000 €)
PREMIUM_MIN_RATING = 4.5  # Ring Taxi/Coach & expensive VIP Taxi / Heavy Freight require > 4.5★ rating
STOP_HOLD_SECONDS = 5.0  # Required stationary seconds to board/load at pickup or unload/handover at drop-off

# Unified Job Pricing Table: live-bound to catalog_data.JOB_RATES_LIVE so Admin Panel edits apply in real-time!
JOB_RATES = JOB_RATES_LIVE

# Unified Smoothness G-Force Limits (Warn at limit - 0.05 G | Drain = excess * 5.0/s, max 2.0/s)
SMOOTHNESS_G_LIMIT = {
    "chauffeur": 0.50,  # Strict Taxi
    "fragile":   0.60,  # Fragile Cargo
    "regular":   0.70,  # Regular Taxi
}


def _car_required_license(car: dict) -> str:
    """Returns the DMSB/FIA racing license required to coach/race a given car class."""
    rc = (car.get("race_class") or "none").lower()
    price = float(car.get("price", 20000))
    if rc == "f1" or price > 250000:
        return "FIA Super"
    if rc in ("gt3", "cup_gt2") or not car.get("legal", True) or price > 90000:
        return "International A"
    if rc == "gt4_tcr" or price > 40000:
        return "National B"
    return "National C"


def _calc_job_pay(base_fee: float, rate_km: float, dist_km: float, tier_mult: float, rarity_mult: float) -> int:
    return round((base_fee + float(dist_km) * rate_km) * tier_mult * rarity_mult)

# Strictly forward (clockwise) Nürburgring pit-to-pit track delivery routes for non-street-legal race cars
# Format: (origin_garage_id, dest_garage_id, forward_lap_km, route_label, min_lap_sec)
TRACK_PIT_ROUTES = (
    ("g_gp_fahrerlager",   "g_tf_garage",        23.5, "24h GP + Nordschleife Forward Lap", 360),
    ("g_hist_fahrerlager", "g_tf_garage",        19.5, "Nordschleife Forward Lap",          300),
    ("g_hist_fahrerlager", "g_gp_fahrerlager",   20.8, "Full Nordschleife Forward Lap",     300),
    ("g_gp_fahrerlager",   "g_hist_fahrerlager",  5.1, "GP Circuit Forward Lap",             95),
)

# Brand-exclusive garages & motorsport centers (pickup AND drop-off must match brand prefixes)
BRAND_LOCATION_RULES = {
    "g_bmw_m_testcenter": ("bmw_",),
    "z_poi_hyundain":     ("hyundai_",),
    "z_poi_blackfalcon":  ("mercedes_", "porsche_"),
    "z_poi_jlr":          ("jaguar_", "landrover_"),
}

BRAND_NAME_KEYWORDS = (
    ("bmw", ("bmw_",)),
    ("hyundai", ("hyundai_",)),
    ("porsche", ("porsche_",)),
    ("mercedes", ("mercedes_",)),
    ("amg", ("mercedes_",)),
    ("audi", ("audi_",)),
    ("ferrari", ("ferrari_",)),
    ("lamborghini", ("lamborghini_", "lambo_")),
    ("jaguar", ("jaguar_",)),
    ("land rover", ("landrover_",)),
    ("toyota", ("toyota_",)),
    ("honda", ("honda_",)),
    ("mazda", ("mazda_",)),
    ("alfa romeo", ("alfa_",)),
    ("alpine", ("alpine_",)),
    ("lotus", ("lotus_",)),
)


def _location_brand_prefixes(loc: dict) -> tuple:
    lid = loc.get("id", "")
    if lid in BRAND_LOCATION_RULES:
        return BRAND_LOCATION_RULES[lid]
    nm = (loc.get("name") or "").lower()
    for kw, pfxs in BRAND_NAME_KEYWORDS:
        if kw in nm:
            return pfxs
    return ()


def _car_matches_brand_location(car: dict, loc: dict) -> bool:
    pfxs = _location_brand_prefixes(loc)
    if not pfxs:
        return True
    cid = (car.get("id") or "").lower()
    return any(cid.startswith(p) for p in pfxs)


def _weighted_sample_no_replace(items: list, weights: list, k: int) -> list:
    pool_i = list(items)
    pool_w = list(weights)
    picked = []
    while pool_i and len(picked) < k:
        total = sum(pool_w)
        if total <= 0:
            idx = random.randrange(len(pool_i))
        else:
            r = random.uniform(0.0, total)
            acc = 0.0
            idx = len(pool_i) - 1
            for j, w in enumerate(pool_w):
                acc += w
                if r <= acc:
                    idx = j
                    break
        picked.append(pool_i.pop(idx))
        pool_w.pop(idx)
    return picked


def _hold_action_text(job: dict, phase: str) -> str:
    k = job.get("kind", "taxi")
    if phase == "pickup":
        if k == "freight":
            return "LOADING CARGO"
        if k in ("car_delivery", "tf_client_car"):
            return "INSPECTING CAR"
        return "BOARDING PASSENGER"
    if k == "freight":
        return "UNLOADING CARGO"
    if k in ("car_delivery", "tf_client_car"):
        return "HANDOVER CHECK"
    return "PASSENGER EXITING"


class DispatchManager:
    def __init__(self, eco: CareerEconomy):
        self.eco = eco
        self._smooth_lat_g = 0.0
        self._smooth_lon_g = 0.0
        self.job_board = []
        self._board_ts = 0.0
        self._board_car_sig = ""
        self._board_origin = None
        self.acevo_fetcher = AcevoGGScheduleFetcher()
        self.acevo_fetcher.ensure_fresh()

    def _car_spec_ctx(self):
        veh = self.eco.get_active_vehicle_info()
        lvl, _, _ = compute_level_from_xp(self.eco.save.get("xp", 0))
        if not veh:
            return None, lvl, 0, 0, 0.0, False
        cat = CAR_BY_ID.get(veh["car_id"], {"price": 20000, "legal": True, "race_class": "none"})
        c_rank = CARGO_RANK.get(veh.get("cargo", "none"), 0)
        seats = int(veh.get("seats", 0))
        price = float(cat.get("price", 20000))
        is_f1 = cat.get("race_class", "").lower() == "f1"
        return veh, lvl, c_rank, seats, price, is_f1

    def get_smoothness_g_limit(self, prof_key: str) -> float:
        key_map = {
            "chauffeur": "g_limit_strict_taxi",
            "fragile": "g_limit_fragile_cargo",
            "regular": "g_limit_regular_taxi",
        }
        bk = key_map.get(prof_key)
        if bk:
            v = self.eco.bal(bk)
            if v is not None and float(v) > 0.05:
                return float(v)
        return float(SMOOTHNESS_G_LIMIT.get(prof_key, 0.70))

    def get_daredevil_g_target(self, is_ring: bool) -> float:
        bk = "g_target_daredevil_ring" if is_ring else "g_target_daredevil_street"
        v = self.eco.bal(bk)
        if v is not None and float(v) > 0.1:
            return float(v)
        return 0.72 if is_ring else 0.55

    def _is_urgent_unlocked(self) -> bool:
        _, lvl, _, _, _, _ = self._car_spec_ctx()
        u_lvl = int(self.eco.bal("urgent_min_level") or URGENT_MIN_LEVEL)
        u_rat = float(self.eco.bal("urgent_min_rating") or URGENT_MIN_RATING)
        return lvl >= u_lvl and self.eco.get_driver_rating() >= u_rat

    def _evaluate_offer(self, offer: dict) -> tuple[bool, str]:
        veh, lvl, c_rank, seats, price, is_f1 = self._car_spec_ctx()
        reqs = dict(offer.get("reqs") or {})
        if offer.get("urgency") in ("hurry", "express"):
            reqs["min_level"] = max(int(reqs.get("min_level", 1)), URGENT_MIN_LEVEL)
            reqs["min_rating_gte"] = max(float(reqs.get("min_rating_gte", 0.0)), URGENT_MIN_RATING)
        missing = []
        req_lvl = int(reqs.get("min_level", 1))
        if lvl < req_lvl:
            missing.append(f"LVL {req_lvl}+")
        req_lic = reqs.get("min_license")
        if req_lic and req_lic in LICENSE_ORDER:
            cur_lic = self.eco.get_current_license()
            if LICENSE_ORDER.index(cur_lic) < LICENSE_ORDER.index(req_lic):
                missing.append(f"LIC: {req_lic.upper()}")
        if reqs.get("needs_car", False) and not veh:
            missing.append("OWNED/RENTED CAR")
        req_cargo = reqs.get("min_cargo")
        if req_cargo and c_rank < CARGO_RANK.get(req_cargo, 0):
            missing.append(f"{req_cargo.upper()} CARGO")
        req_seats = int(reqs.get("min_seats", 0))
        if req_seats > 0:
            if offer.get("kind") == "tf_taxi":
                if not veh or (seats < 2 and is_f1):
                    missing.append("2+ SEAT / NON-F1")
            elif seats < req_seats:
                missing.append(f"{req_seats}+ SEATS")
        req_price = float(reqs.get("min_car_price", 0))
        if req_price > 0 and (not veh or price < req_price):
            missing.append(f"≥ {int(req_price // 1000)}k€ CAR")
        req_rating = float(reqs.get("min_rating", 0.0))
        if req_rating > 0.0 and self.eco.get_driver_rating() <= req_rating:
            missing.append(f"★ > {req_rating:.1f}")
        req_rating_gte = float(reqs.get("min_rating_gte", 0.0))
        if req_rating_gte > 0.0 and self.eco.get_driver_rating() < req_rating_gte:
            missing.append(f"★ ≥ {req_rating_gte:.1f}")
        if reqs.get("require_undamaged", False) and veh and float(veh.get("damage_pct", 0.0)) >= 1.0:
            missing.append("REPAIR CAR (0% DMG)")
        # Road insurance check for own-car road contracts (Liability/Full Cover required; track-only cars exempt)
        if offer.get("kind") in ("taxi", "freight", "tf_taxi"):
            ins_ok, ins_reason = self.eco.is_active_car_road_insured()
            if not ins_ok:
                missing.append("RENEW INSURANCE")
        # Nutrition 0% blocks taking ANY new job until the driver eats
        if float(self.eco.save.get("hunger", 0.0)) >= 100.0:
            missing.append("NUTRITION 0% (EAT FIRST)")
        # Oil & Brakes 0% blocks taking ANY own-car job until serviced
        if veh and offer.get("kind") in ("taxi", "freight", "tf_taxi"):
            if float(veh.get("wear_pct", 0.0)) >= 100.0:
                missing.append("OIL SERVICE DUE (0%)")
        if missing:
            return False, "NEEDS: " + " · ".join(missing)
        return True, ""

    def _pick_track_pit_route(self, px: float, pz: float):
        """Selects a strictly forward (non-reverse) Nürburgring pit-to-pit route with its true lap distance."""
        g_by_id = {g["id"]: g for g in self.eco.garages}
        candidates = []
        for oid, did, lap_km, r_lbl, min_s in TRACK_PIT_ROUTES:
            og = g_by_id.get(oid)
            dg = g_by_id.get(did)
            if og and dg:
                candidates.append((og, dg, lap_km, r_lbl, min_s))
        if not candidates:
            og = g_by_id.get("g_gp_fahrerlager") or self.eco.garages[0]
            dg = g_by_id.get("g_tf_garage") or self.eco.garages[-1]
            return og, dg, 23.5, "24h GP + Nordschleife Forward Lap", 360
        if math.hypot(px, pz) > 10.0:
            near_pit = [c for c in candidates if math.hypot(c[0]["x"] - px, c[0]["z"] - pz) <= 1500.0]
            if near_pit:
                return random.choice(near_pit)
        return random.choice(candidates)

    def _pick_delivery_car_and_route(self, pool: list, px: float, pz: float):
        """Selects (car, req_lvl, origin, dest, track_info). Non-street-legal track cars ONLY get forward pit-to-pit lap routes."""
        road_pool = [(c, r) for c, r in pool if c.get("legal", True)]
        track_pool = [(c, r) for c, r in pool if not c.get("legal", True)]
        pit_ids = {"g_gp_fahrerlager", "g_hist_fahrerlager", "g_tf_garage"}

        sorted_garages = sorted(self.eco.garages, key=lambda g: math.hypot(g["x"] - px, g["z"] - pz))
        nearest_g = sorted_garages[0]

        # Decide whether to dispatch a track pit-to-pit delivery or a road delivery
        use_track = False
        if track_pool and not road_pool:
            use_track = True
        elif track_pool and road_pool:
            # Prefer pit-to-pit track car deliveries when near a circuit paddock, otherwise small chance
            p_track = 0.45 if nearest_g["id"] in pit_ids else 0.18
            use_track = (random.random() < p_track)

        if use_track and track_pool:
            car, c_req = random.choice(track_pool)
            origin, dest, lap_km, r_lbl, min_s = self._pick_track_pit_route(px, pz)
            return car, c_req, origin, dest, {"is_track": True, "lap_km": lap_km, "route_label": r_lbl, "min_lap_sec": min_s}

        # Street-legal road car delivery (NEVER assigns non-street-legal track cars on public roads!)
        active_road = road_pool or [(c, 1) for c in CAR_CATALOG if c.get("legal", True)]
        origin = nearest_g
        matching_origin = [(c, r) for c, r in active_road if _car_matches_brand_location(c, origin)]
        if not matching_origin:
            for g in sorted_garages[1:]:
                cand = [(c, r) for c, r in active_road if _car_matches_brand_location(c, g)]
                if cand:
                    origin = g
                    matching_origin = cand
                    break
        car, c_req = random.choice(matching_origin or active_road)

        # Drop-off: all other garages compatible with this car's brand + any brand-matching motorsport center POIs
        valid_garages = [g for g in self.eco.garages if g["id"] != origin["id"] and _car_matches_brand_location(car, g)]
        brand_pois = [
            z for z in self.eco.zones
            if _location_brand_prefixes(z) and _car_matches_brand_location(car, z) and z["id"] != origin["id"]
        ]
        dest_pool = list(valid_garages) + brand_pois * 3
        if not dest_pool:
            dest_pool = [g for g in self.eco.garages if g["id"] != origin["id"] and not _location_brand_prefixes(g)]
        dest = random.choice(dest_pool or [g for g in self.eco.garages if g["id"] != origin["id"]])
        return car, c_req, origin, dest, {"is_track": False}

    def _build_offer(self, mode: str, player_coords: list, urgency: str = None, high_pay: bool = False, is_rare: bool = False, forced_reqs: dict = None):
        veh, lvl, c_rank, seats, car_price, is_f1 = self._car_spec_ctx()
        px, _, pz = player_coords
        dist_mult = self.eco.config.get("world_distance_mult", 1.15)
        tier_table = (
            TAXI_TIERS if mode == "taxi"
            else (DELIVERY_TIERS if mode == "car_delivery"
                  else (TF_TAXI_TIERS if mode in ("tf_taxi", "tf_client_car") else FREIGHT_TIERS))
        )
        if urgency not in tier_table:
            keys = list(tier_table.keys())
            if not self._is_urgent_unlocked():
                filtered = [k for k in keys if k not in ("hurry", "express")]
                if filtered:
                    keys = filtered
            weights = [tier_table[k]["weight"] for k in keys]
            urgency = random.choices(keys, weights=weights, k=1)[0]
        urg = tier_table[urgency]
        rare_mult = 1.75 if is_rare else (1.30 if high_pay else 1.0)
        oid = f"off_{mode}_{int(time.time() * 1000)}_{random.randint(100, 999)}"
        reqs = dict(forced_reqs or {})

        if mode == "car_delivery":
            min_p = float(reqs.get("car_min_price", 0))
            max_p = float(reqs.get("car_max_price", 9999999))
            req_lvl_floor = int(reqs.get("min_level", 1))
            pool = []
            for c in CAR_CATALOG:
                p = c["price"]
                if p < min_p or p > max_p:
                    continue
                if not high_pay:
                    if not c["legal"] and lvl < 14:
                        continue
                    c_req = 1 if p <= 40000 else (4 if p <= 90000 else (10 if p <= 250000 else 14))
                    if lvl < c_req:
                        continue
                    pool.append((c, c_req))
                else:
                    c_req = max(req_lvl_floor, 1 if p <= 40000 else (4 if p <= 90000 else (10 if p <= 250000 else 14)))
                    pool.append((c, c_req))
            if not pool:
                pool = [(CAR_CATALOG[0], 1)]
            car, c_req, origin, dest, trk_info = self._pick_delivery_car_and_route(pool, px, pz)
            if high_pay:
                reqs["min_level"] = max(req_lvl_floor, c_req)
            is_track_del = bool(trk_info.get("is_track"))
            if is_track_del:
                dist_km = round(float(trk_info["lap_km"]), 1)
                t_limit = int(dist_km * (24 if urgency == "hurry" else 34) + (50 if urgency == "hurry" else 90))
            else:
                dist_km = max(1.2, round(ROAD_ROUTER.route_km(origin["x"], origin["z"], dest["x"], dest["z"], dist_mult), 1))
                t_limit = int(urg["buffer_sec"] + dist_km * urg["sec_per_km"])
            b_fee, b_rate = JOB_RATES["car_delivery"]
            del_rate_km = b_rate + min(36.0, (float(car["price"]) / 100000.0) * 14.0)
            gross = _calc_job_pay(b_fee, del_rate_km, dist_km, urg["pay_mult"], rare_mult)
            xp_gain = round((48 + c_req * 6 + dist_km * 4) * urg["pay_mult"] * (1.4 if is_rare else 1.0))
            title_pfx = "Pit-to-Pit" if is_track_del else ("Exotic Delivery" if (high_pay or is_rare) else "Deliver")
            c_var, c_trim = pick_random_variant_trim(car["id"])
            vt_lbl = format_variant_trim(c_var, c_trim)
            job = {
                "id": f"cdel_{int(time.time())}", "kind": "car_delivery",
                "urgency": urgency, "urgency_label": urg["label"],
                "type": f"[{urg['label']}] {title_pfx}: {car['name']} ({vt_lbl})",
                "item_name": car["name"],
                "item_sub": vt_lbl,
                "delivery_car_id": car["id"], "delivery_car_name": car["name"],
                "delivery_variant": c_var, "delivery_trim": c_trim,
                "is_track_delivery": is_track_del,
                "track_route_label": trk_info.get("route_label", ""),
                "min_lap_sec": int(trk_info.get("min_lap_sec", 0)),
                "origin_name": origin["name"], "origin_x": origin["x"], "origin_z": origin["z"],
                "dest_name": dest["name"], "dest_x": dest["x"], "dest_z": dest["z"],
                "dist_km": dist_km, "base_payout": gross, "xp_reward": xp_gain,
                "time_limit": t_limit, "stage": "pickup", "pickup_ts": None,
                "comfort": 100.0, "car_condition": 100.0, "clean_drive_sec": 0.0, "damage_penalty": 0.0
            }
            if is_track_del:
                desc = f"{trk_info['route_label']} forward transfer ({dist_km} km) · Zero damage for full payout."
                cat_lbl = "PIT DELIVERY"
            else:
                desc = "Deliver client vehicle intact before deadline · Zero damage for full payout."
                cat_lbl = "CAR DELIVERY"

        elif mode == "tf_client_car":
            # Ring Coach requires Nordschleife DPN (or higher car-class Racing License)!
            reqs["min_rating"] = PREMIUM_MIN_RATING
            cur_lic_idx = LICENSE_ORDER.index(self.eco.get_current_license())
            dpn_idx = LICENSE_ORDER.index("Nordschleife DPN")
            min_p = float(reqs.get("car_min_price", 0))
            pool = []
            for c in CAR_CATALOG:
                if c["seats"] < 2 and c.get("race_class", "").lower() == "f1":
                    continue
                if c["price"] < min_p:
                    continue
                car_lic = _car_required_license(c)
                lic_idx = max(dpn_idx, LICENSE_ORDER.index(car_lic))
                eff_lic = LICENSE_ORDER[lic_idx]
                if not high_pay and lic_idx > cur_lic_idx:
                    continue
                pool.append((c, eff_lic, lic_idx))
            if not pool:
                pool = [(CAR_CATALOG[0], "Nordschleife DPN", dpn_idx)]
            weights_c = [1 + idx * 2 for _, _, idx in pool]
            car, car_lic, lic_idx = random.choices(pool, weights=weights_c, k=1)[0]
            reqs["min_license"] = car_lic
            reqs.pop("min_level", None)
            tf_garage = next((g for g in self.eco.garages if g["id"] == "g_tf_garage"), {"name": "Touristenfahrten Garage", "x": 3963.4, "z": 4856.0})
            tf_zone = next((z for z in self.eco.zones if z["id"] == "z_mp_tf"), {"name": "Touristenfahrten", "x": 4041.4, "z": 4816.3})
            is_rc = not car.get("legal", True)
            cp = float(car["price"])
            t_limit = (470 if (is_rc or cp >= 220000) else (510 if cp >= 90000 else (555 if cp >= 40000 else 615))) if urgency == "hotlap" else 840
            b_fee, b_rate = JOB_RATES["tf_client_car"]
            coach_rate_km = b_rate * (1.20 if (is_rc or cp >= 100000.0) else 1.0)
            gross = _calc_job_pay(b_fee, coach_rate_km, 20.8, urg["pay_mult"], rare_mult)
            xp_gain = round((100 + lic_idx * 25) * urg["pay_mult"] * (1.4 if is_rare else 1.0))
            c_var, c_trim = pick_random_variant_trim(car["id"])
            vt_lbl = format_variant_trim(c_var, c_trim)
            job = {
                "id": f"tfclient_{int(time.time())}", "kind": "tf_client_car",
                "urgency": urgency, "urgency_label": urg["label"],
                "type": f"[CLIENT {urg['label']}] {car['name']} ({vt_lbl})",
                "item_name": car["name"], "item_sub": vt_lbl, "pax": 1, "car_id": car["id"],
                "delivery_car_id": car["id"], "delivery_car_name": car["name"],
                "delivery_variant": c_var, "delivery_trim": c_trim,
                "origin_name": tf_garage["name"], "origin_x": tf_garage["x"], "origin_z": tf_garage["z"],
                "dest_name": tf_garage["name"], "dest_x": tf_garage["x"], "dest_z": tf_garage["z"],
                "tf_gate_x": tf_zone["x"], "tf_gate_z": tf_zone["z"],
                "dist_km": 20.8, "base_payout": gross, "xp_reward": xp_gain,
                "time_limit": t_limit, "min_lap_sec": 300, "tf_billed": False,
                "stage": "pickup", "pickup_ts": None, "comfort": 100.0, "adrenaline": 25.0, "adrenaline_surging": False, "car_condition": 100.0,
                "clean_drive_sec": 0.0, "damage_penalty": 0.0
            }
            if urgency == "hotlap":
                vibe_txt = f"Beat {format_mmss(t_limit)} BTG pace"
            elif urgency == "daredevil":
                vibe_txt = "Fill Adrenaline with speed, drifts & G-forces (14:00 limit)"
            else:
                vibe_txt = "Clean 20.8 km Nordschleife tour lap"
            desc = f"Coach client's car on Nordschleife · {vibe_txt}."
            cat_lbl = "RING COACH"

        elif mode == "tf_taxi":
            reqs.setdefault("needs_car", True)
            reqs.setdefault("min_seats", 2)
            reqs["min_rating"] = PREMIUM_MIN_RATING
            reqs["require_undamaged"] = True
            eff_price = max(car_price, float(reqs.get("min_car_price", 0)))
            eff_seats = max(seats, int(reqs.get("min_seats", 2)))
            is_rc = bool(veh and not veh.get("legal", True))
            max_pax = max(1, min(3, eff_seats - 1)) if eff_seats >= 2 else 1
            pax = random.randint(1, max_pax)
            tf_zone = next((z for z in self.eco.zones if z["id"] == "z_mp_tf"), {"name": "Touristenfahrten", "x": 4041.4, "z": 4816.3})
            t_limit = (470 if (is_rc or eff_price >= 220000) else (510 if eff_price >= 90000 else (555 if eff_price >= 40000 else 615))) if urgency == "hotlap" else 840
            b_fee, b_rate = JOB_RATES["tf_taxi"]
            ring_rate_km = (b_rate + (pax - 1) * 10.0) * (1.20 if (is_rc or eff_price >= 100000.0) else 1.0)
            gross = _calc_job_pay(b_fee, ring_rate_km, 20.8, urg["pay_mult"], rare_mult)
            xp_gain = round((105 + pax * 15) * urg["pay_mult"] * (1.4 if is_rare else 1.0))
            pax_lbl = "1 Pax" if pax == 1 else f"{pax} Pax"
            pax_name = _pick_person_name()
            job = {
                "id": f"tftaxi_{int(time.time())}", "kind": "tf_taxi",
                "urgency": urgency, "urgency_label": urg["label"],
                "tags": ["Ring Taxi", urg["label"]],
                "type": f"[TF {urg['label']}] {pax_name} ({pax_lbl})",
                "item_name": f"{pax_name} ({pax_lbl})", "passenger_name": pax_name, "pax": pax,
                "car_id": veh["car_id"] if veh else "unknown",
                "origin_name": tf_zone["name"], "origin_x": tf_zone["x"], "origin_z": tf_zone["z"],
                "dest_name": "Touristenfahrten Exit", "dest_x": tf_zone["x"], "dest_z": tf_zone["z"],
                "dist_km": 20.8, "base_payout": gross, "xp_reward": xp_gain,
                "time_limit": t_limit, "min_lap_sec": 300, "tf_billed": False,
                "stage": "pickup", "pickup_ts": None, "comfort": 100.0, "adrenaline": 25.0, "adrenaline_surging": False,
                "clean_drive_sec": 0.0, "damage_penalty": 0.0
            }
            if urgency == "hotlap":
                vibe_txt = f"Hot Lap target {format_mmss(t_limit)}"
            elif urgency == "daredevil":
                vibe_txt = "Fill Adrenaline with speed, slides & high G-forces (14:00 limit)"
            else:
                vibe_txt = "Clean 20.8 km tour lap"
            desc = f"Board {pax_lbl} at Touristenfahrten in your car → Nordschleife BTG. {vibe_txt}."
            cat_lbl = "RING TAXI"

        else:
            # Taxi or Freight (Eifel POIs — strictly nearby <= 1.5 km road-routed pickups!)
            stops = [z for z in self.eco.zones if z["type"] in ("Meeting Point", "Restaurant", "Hotel", "POI")]
            # If telemetry hasn't reported live coords yet, anchor to first owned garage instead of (0,0)
            ax, az = px, pz
            if math.hypot(ax, az) <= 10.0:
                og_ids = self.eco.save.get("owned_garages") or []
                g0 = next((g for g in self.eco.garages if g["id"] in og_ids), self.eco.garages[0] if self.eco.garages else None)
                if g0:
                    ax, az = float(g0["x"]), float(g0["z"])
            stops_sorted = sorted(stops, key=lambda z: math.hypot(z["x"] - ax, z["z"] - az))
            nearby = [z for z in stops_sorted[:10] if ROAD_ROUTER.route_km(ax, az, z["x"], z["z"], dist_mult) <= 1.5]
            origin = random.choice(nearby if nearby else stops_sorted[:3])
            dest_candidates = [z for z in stops if z["id"] != origin["id"] and math.hypot(z["x"] - origin["x"], z["z"] - origin["z"]) >= (2600.0 if high_pay else 450.0)]
            dest = random.choice(dest_candidates or [z for z in stops if z["id"] != origin["id"]])
            dist_km = max(1.0, round(ROAD_ROUTER.route_km(origin["x"], origin["z"], dest["x"], dest["z"], dist_mult), 1))
            reqs.setdefault("needs_car", True)

            if mode == "taxi":
                reqs.setdefault("min_seats", 2)
                eff_seats = max(seats, int(reqs.get("min_seats", 2)))
                eff_price = max(car_price, float(reqs.get("min_car_price", 0)))
                # VIP Shuttle / VIP Strict / VIP Daredevil ONLY for expensive 4+ seat cars (>= 65,000 €) and >4.5★ rating (always VIP on high-pay/rare)
                rating_ok = self.eco.get_driver_rating() > PREMIUM_MIN_RATING
                is_vip = (eff_seats >= 4 and eff_price >= VIP_MIN_PRICE) and (rating_ok or high_pay or is_rare)
                if is_vip or high_pay or is_rare:
                    reqs["require_undamaged"] = True
                    reqs["min_rating"] = PREMIUM_MIN_RATING
                pax_name = _pick_person_name()
                item_name = pax_name
                b_fee, b_rate = JOB_RATES["vip_taxi" if is_vip else "taxi"]
                gross = _calc_job_pay(b_fee, b_rate, dist_km, urg["pay_mult"], rare_mult)
                xp_gain = round(((55 if is_vip else 36) + dist_km * 3) * urg["pay_mult"] * (1.4 if is_rare else 1.0))
                t_limit = int(urg["buffer_sec"] + dist_km * urg["sec_per_km"])
                if urgency == "chauffeur":
                    rule_txt = "Ultra-smooth driving & obey speed limits (+10% max) · Higher pay"
                elif urgency == "daredevil":
                    rule_txt = "Drive fast & drift to fill Adrenaline gauge! (Regular time limit)"
                elif urgency == "hurry":
                    rule_txt = "Fast timed sprint — no comfort meter"
                else:
                    rule_txt = "Smooth driving — comfort monitored (relaxed speed limit)"
                desc = f"{origin['name']} → {dest['name']} ({dist_km} km). {rule_txt}."
                cat_lbl = "VIP TAXI" if is_vip else "TAXI"
                cargo_size_lbl = ""
                job_tags = (["VIP"] if is_vip else []) + [urg["label"]]
            else:
                req_c_str = reqs.get("min_cargo")
                rating_ok = self.eco.get_driver_rating() > PREMIUM_MIN_RATING
                eff_rank = max(c_rank, CARGO_RANK.get(req_c_str, 1) if req_c_str else max(1, c_rank))
                if not rating_ok and not high_pay and not is_rare and eff_rank >= 3:
                    eff_rank = 2
                reqs.setdefault("min_cargo", "small")
                if urgency in ("fragile", "express") or eff_rank >= 3 or high_pay or is_rare:
                    reqs["require_undamaged"] = True
                if eff_rank >= 3 or high_pay or is_rare:
                    reqs["min_rating"] = PREMIUM_MIN_RATING
                cargo_label = _pick_cargo_item(urgency == "fragile", origin.get("type", ""), dest.get("type", ""), eff_rank)
                if eff_rank >= 3:
                    item_name, xp_b = (f"VIP {cargo_label}" if is_rare else cargo_label), 125
                    base_p, per_k = JOB_RATES["freight_3"]
                elif eff_rank == 2:
                    item_name, xp_b = (f"Express {cargo_label}" if is_rare else cargo_label), 90
                    base_p, per_k = JOB_RATES["freight_2"]
                else:
                    item_name, xp_b = cargo_label, 65
                    base_p, per_k = JOB_RATES["freight_1"]
                gross = _calc_job_pay(base_p, per_k, dist_km, urg["pay_mult"], rare_mult)
                xp_gain = round((xp_b * 0.5 + dist_km * 3) * urg["pay_mult"] * (1.4 if is_rare else 1.0))
                t_limit = int(urg["buffer_sec"] + dist_km * urg["sec_per_km"])
                if urgency == "fragile":
                    rule_txt = "Fragile load — smooth driving & zero crashes"
                elif urgency == "express":
                    rule_txt = "Tight deadline — crash damage penalizes cargo"
                else:
                    rule_txt = "Standard haul — keep cargo undamaged"
                desc = f"{origin['name']} → {dest['name']} ({dist_km} km). {rule_txt}."
                cat_lbl = "CARGO"
                cargo_size_lbl = "Large Cargo" if eff_rank >= 3 else ("Medium Cargo" if eff_rank == 2 else "Small Cargo")
                job_tags = [cargo_size_lbl, urg["label"]]

            job = {
                "id": f"{mode}_{int(time.time())}", "kind": mode,
                "urgency": urgency, "urgency_label": urg["label"],
                "cargo_size": cargo_size_lbl,
                "tags": job_tags,
                "type": f"[{urg['label']}] {item_name}", "item_name": item_name,
                "origin_name": origin["name"], "origin_x": origin["x"], "origin_z": origin["z"],
                "dest_name": dest["name"], "dest_x": dest["x"], "dest_z": dest["z"],
                "dist_km": dist_km, "base_payout": gross, "xp_reward": xp_gain,
                "time_limit": t_limit, "stage": "pickup", "pickup_ts": None,
                "comfort": 100.0, "adrenaline": 25.0, "adrenaline_surging": False, "clean_drive_sec": 0.0, "damage_penalty": 0.0
            }

        pickup_km = round(ROAD_ROUTER.route_km(px, pz, float(job["origin_x"]), float(job["origin_z"]), dist_mult), 1) if math.hypot(px, pz) > 10.0 else 0.0
        offer = {
            "offer_id": oid,
            "kind": mode,
            "cat_label": cat_lbl,
            "tier": urg["label"],
            "urgency": urgency,
            "cargo_size": job.get("cargo_size", ""),
            "tags": list(job.get("tags") or ([urg["label"]] if urg.get("label") else [])),
            "title": job["item_name"],
            "sub_title": job.get("item_sub", ""),
            "car_name": job.get("delivery_car_name") or job["item_name"],
            "variant_trim": job.get("item_sub", ""),
            "pickup_name": job["origin_name"],
            "dest_name": "Nordschleife BTG → TF Garage" if mode == "tf_client_car" else job["dest_name"],
            "route": f"{job['origin_name']} → {job['dest_name']}",
            "desc": desc,
            "pickup_km": pickup_km,
            "dist_km": job["dist_km"],
            "eur_per_km": round(job["base_payout"] / max(0.5, float(job["dist_km"]))),
            "payout": job["base_payout"],
            "xp": job["xp_reward"],
            "limit_mmss": format_mmss(job["time_limit"]),
            "high_pay": bool(high_pay),
            "is_rare": bool(is_rare),
            "reqs": reqs,
            "job_payload": job,
        }
        elig, lock_reason = self._evaluate_offer(offer)
        offer["eligible"] = elig
        offer["lock_reason"] = lock_reason
        return offer

    def get_shift_options(self) -> list[dict]:
        """Returns the 3 'Start your shift' buttons (Taxi, Delivery, Ring Taxi) with live car/rating tier & gold max-tier flag."""
        veh, lvl, c_rank, seats, car_price, is_f1 = self._car_spec_ctx()
        car_damaged = bool(veh and float(veh.get("damage_pct", 0.0)) >= 1.0)
        oil_overdue = bool(veh and float(veh.get("wear_pct", 0.0)) >= 100.0)
        starving = bool(float(self.eco.save.get("hunger", 0.0)) >= 100.0)
        rating = self.eco.get_driver_rating()
        rating_ok = rating > PREMIUM_MIN_RATING
        ins_ok, ins_reason = self.eco.is_active_car_road_insured()

        # 1. TAXI SHIFT (Basic Taxi / Comfort Taxi / VIP Shuttle [GOLD]) — requires Level 2 + 10 Cargo Deliveries
        cargo_done = int(self.eco.save.get("stats", {}).get("cargo_deliveries", 0))
        taxi_locks = []
        if lvl < TAXI_MIN_LEVEL:
            taxi_locks.append(f"Need Lvl {TAXI_MIN_LEVEL}")
        if cargo_done < TAXI_MIN_CARGO:
            taxi_locks.append(f"Need {cargo_done}/{TAXI_MIN_CARGO} Cargo")
        if not veh:
            taxi_locks.append("Need Car")
        elif seats < 2:
            taxi_locks.append("Need 2+ Seats")
        if oil_overdue:
            taxi_locks.append("Oil Service Due")
        if starving:
            taxi_locks.append("Eat First (0%)")
        if not ins_ok:
            taxi_locks.append("Insurance Expired")
        taxi_elig = len(taxi_locks) == 0
        if not taxi_elig:
            taxi_tier, taxi_max = taxi_locks[0], False
            taxi_stats = f"Lvl {TAXI_MIN_LEVEL}+ · {TAXI_MIN_CARGO} Cargo · 2+ Seats"
        elif car_price >= VIP_MIN_PRICE and seats >= 4 and rating_ok and not car_damaged and not oil_overdue:
            taxi_tier, taxi_max = "VIP Shuttle", True
            taxi_stats = "~90 €/km · +25% Max Streak · VIP Rates"
        elif car_price >= 35000.0 and seats >= 4:
            taxi_tier, taxi_max = "Comfort Taxi", False
            taxi_stats = "~62 €/km · +25% Max Streak · 4+ Seats"
        else:
            taxi_tier, taxi_max = "Basic Taxi", False
            taxi_stats = "~55 €/km · +25% Max Streak · Street Fare"

        # 2. DELIVERY SHIFT (Small Cargo / Medium Cargo / Large Cargo [GOLD])
        del_locks = []
        if not veh:
            del_locks.append("Need Car")
        elif c_rank < 1:
            del_locks.append("No Cargo Space")
        if oil_overdue:
            del_locks.append("Oil Service Due")
        if starving:
            del_locks.append("Eat First (0%)")
        if not ins_ok:
            del_locks.append("Insurance Expired")
        del_elig = len(del_locks) == 0
        if not del_elig:
            del_tier, del_max = del_locks[0], False
            del_stats = "Cargo Trunk · Valid Road Insurance"
        elif c_rank >= 3:
            del_tier, del_max = "Large Cargo", True
            del_stats = "~92 €/km · +25% Max Streak · Heavy Paddock"
        elif c_rank == 2:
            del_tier, del_max = "Medium Cargo", False
            del_stats = "~70 €/km · +25% Max Streak · Parts Express"
        else:
            del_tier, del_max = "Small Cargo", False
            del_stats = "~54 €/km · +25% Max Streak · Light Haul"

        # 3. RING TAXI SHIFT (Requires Nordschleife DPN! Ring Taxi / Pro Ring Taxi [GOLD])
        cur_lic_idx = LICENSE_ORDER.index(self.eco.get_current_license())
        dpn_idx = LICENSE_ORDER.index("Nordschleife DPN")
        ring_locks = []
        if cur_lic_idx < dpn_idx:
            ring_locks.append("Need Nordschleife DPN")
        if not veh:
            ring_locks.append("Need Car")
        elif seats < 2 and is_f1:
            ring_locks.append("Need 2+ Seats")
        if not rating_ok:
            ring_locks.append(f"★ > {PREMIUM_MIN_RATING:.1f}")
        if car_damaged:
            ring_locks.append("Repair Car (0%)")
        if oil_overdue:
            ring_locks.append("Oil Service Due")
        if starving:
            ring_locks.append("Eat First (0%)")
        if not ins_ok:
            ring_locks.append("Insurance Expired")
        ring_elig = len(ring_locks) == 0
        if not ring_elig:
            ring_tier, ring_max = ring_locks[0], False
            ring_stats = "20.8 km BTG · DPN License · ★ > 4.5"
        elif car_price >= 110000.0:
            ring_tier, ring_max = "Pro Ring Taxi", True
            ring_stats = "~130 €/km · 20.8 km BTG · +25% Streak"
        else:
            ring_tier, ring_max = "Ring Taxi", False
            ring_stats = "~105 €/km · 20.8 km BTG · +25% Streak"

        return [
            {
                "kind": "freight", "name": "Cargo Delivery", "tier": del_tier, "is_max": del_max,
                "eligible": del_elig, "lock_reason": " · ".join(del_locks),
                "desc": "Haul paddock parts & supplies between Eifel venues · Fragile & Urgent loads.",
                "stats": del_stats,
            },
            {
                "kind": "taxi", "name": "Taxi Shift", "tier": taxi_tier, "is_max": taxi_max,
                "eligible": taxi_elig, "lock_reason": " · ".join(taxi_locks),
                "desc": "Drive Eifel passengers back-to-back · Smooth, Urgent, Strict & Daredevil fares.",
                "stats": taxi_stats,
            },
            {
                "kind": "tf_taxi", "name": "Ring Taxi", "tier": ring_tier, "is_max": ring_max,
                "eligible": ring_elig, "lock_reason": " · ".join(ring_locks),
                "desc": "Take paying passengers around Nordschleife Touristenfahrten from TF Gate.",
                "stats": ring_stats,
            },
        ]

    def get_shift_state(self) -> dict:
        sh = self.eco.save.get("active_shift")
        if not isinstance(sh, dict):
            return {"active": False, "options": self.get_shift_options()}
        now = time.time()
        wait_rem = max(0, int(math.ceil(float(sh.get("wait_until", 0.0)) - now))) if sh.get("wait_until") else 0
        streak = int(sh.get("streak", 0))
        return {
            "active": True,
            "kind": sh.get("kind", "taxi"),
            "name": sh.get("name", "Taxi"),
            "tier": sh.get("tier", "Basic Taxi"),
            "is_max": bool(sh.get("is_max", False)),
            "streak": streak,
            "streak_pct": min(25, streak * 5),
            "jobs_done": int(sh.get("jobs_done", 0)),
            "pending_offer": sh.get("pending_offer"),
            "waiting_sec": wait_rem,
            "no_jobs_msg": bool(sh.get("no_jobs_msg", False)),
            "options": self.get_shift_options(),
        }

    def _build_shift_offer(self, kind: str, player_coords: list) -> dict:
        veh, _, _, _, _, _ = self._car_spec_ctx()
        car_damaged = bool(veh and float(veh.get("damage_pct", 0.0)) >= 1.0)
        forced_u = None
        if car_damaged:
            if kind == "taxi":
                forced_u = random.choice(["regular", "hurry"] if self._is_urgent_unlocked() else ["regular"])
            elif kind == "freight":
                forced_u = "regular"
        offer = self._build_offer(kind, player_coords, urgency=forced_u, high_pay=False, is_rare=False)
        sh = self.eco.save.get("active_shift") or {}
        streak_pct = min(25, int(sh.get("streak", 0)) * 5)
        if streak_pct > 0:
            bonus_pay = round(offer["payout"] * (1.0 + streak_pct / 100.0))
            offer["payout"] = bonus_pay
            offer["job_payload"]["base_payout"] = bonus_pay
            offer["job_payload"]["shift_streak_pct"] = streak_pct
            offer["eur_per_km"] = round(bonus_pay / max(0.5, float(offer["dist_km"])))
        offer["job_payload"]["from_shift"] = kind
        return offer

    def start_shift(self, kind: str, player_coords: list) -> tuple[bool, str]:
        if self.eco.save.get("active_job"):
            return False, "Finish or cancel your active job first."
        if self.eco.unpaid_rental_lock:
            return False, "Insufficient funds for active rental — switch back to an owned car first!"
        opts = self.get_shift_options()
        opt = next((o for o in opts if o["kind"] == kind), None)
        if not opt:
            return False, "Unknown shift type."
        if not opt["eligible"]:
            return False, f"Cannot start {opt['name']} shift ({opt['lock_reason']})."
        self.eco.save["active_shift"] = {
            "kind": kind,
            "name": opt["name"],
            "tier": opt["tier"],
            "is_max": opt["is_max"],
            "streak": 0,
            "jobs_done": 0,
            "pending_offer": None,
            "wait_until": 0.0,
            "no_jobs_msg": False,
        }
        offer = self._build_shift_offer(kind, player_coords)
        self.eco.save["active_shift"]["pending_offer"] = offer
        self.eco.maybe_show_tutorial("dispatch_first")
        self.eco.persist(immediate=True)
        return True, ""

    def accept_shift_offer(self, player_coords: list) -> tuple[bool, str]:
        sh = self.eco.save.get("active_shift")
        if not isinstance(sh, dict):
            return False, "No active shift."
        if self.eco.save.get("active_job"):
            return False, "Already on a job."
        offer = sh.get("pending_offer")
        if not offer:
            return False, "No pending shift dispatch."
        if float(self.eco.save.get("hunger", 0.0)) >= 100.0:
            return False, "Nutrition is 0% — eat at a Restaurant, Gas Station, or Owned Garage first!"
        veh_chk = self.eco.get_active_vehicle_info()
        if veh_chk and float(veh_chk.get("wear_pct", 0.0)) >= 100.0:
            return False, "Oil health is 0% — service your vehicle in Garage first!"
        ins_ok, ins_reason = self.eco.is_active_car_road_insured()
        if not ins_ok:
            sh["pending_offer"] = None
            return False, f"Cannot accept ({ins_reason})!"
        job = dict(offer["job_payload"])
        if job.get("kind") == "tf_taxi":
            veh = self.eco.get_active_vehicle_info()
            if veh:
                job["car_id"] = veh["car_id"]
        sh["pending_offer"] = None
        sh["wait_until"] = 0.0
        sh["no_jobs_msg"] = False
        self.eco.save["active_job"] = job
        self.eco.persist(immediate=True)
        return True, f"DISPATCH ACCEPTED: {job['origin_name']} -> {job['dest_name']} ({job['dist_km']} km)"

    def decline_shift_offer(self) -> tuple[bool, str]:
        sh = self.eco.save.get("active_shift")
        if not isinstance(sh, dict):
            return False, "No active shift."
        wait_s = random.uniform(5.0, 30.0)
        sh["pending_offer"] = None
        sh["no_jobs_msg"] = False
        sh["wait_until"] = time.time() + wait_s
        self.eco.persist()
        return True, f"Job declined — searching for next {sh.get('name', 'shift')} dispatch..."

    def retry_shift_search(self) -> tuple[bool, str]:
        sh = self.eco.save.get("active_shift")
        if not isinstance(sh, dict):
            return False, "No active shift."
        sh["no_jobs_msg"] = False
        sh["pending_offer"] = None
        sh["wait_until"] = time.time() + random.uniform(5.0, 18.0)
        self.eco.persist()
        return True, "Staying on duty — waiting for next dispatch..."

    def stop_shift(self) -> tuple[bool, str]:
        sh = self.eco.save.get("active_shift")
        if not isinstance(sh, dict):
            return False, "No active shift."
        done = int(sh.get("jobs_done", 0))
        nm = sh.get("name", "Shift")
        self.eco.save["active_shift"] = None
        self.eco.persist(immediate=True)
        return True, f"{nm.upper()} SHIFT ENDED ({done} {'job' if done == 1 else 'jobs'} completed)."

    def refresh_job_board(self, player_coords: list):
        """Generates 0 to 3 random high-pay Special Contracts (Car Deliveries & Ring Coach) — may be all unlocked, mixed, all locked, or none."""
        veh, lvl, c_rank, seats, car_price, _ = self._car_spec_ctx()
        car_damaged = bool(veh and float(veh.get("damage_pct", 0.0)) >= 1.0)
        rating_ok = self.eco.get_driver_rating() > PREMIUM_MIN_RATING

        # 0 to 3 Special Contracts (~12% chance none available right now)
        roll_n = random.random()
        count = 0 if roll_n < 0.12 else (1 if roll_n < 0.34 else (2 if roll_n < 0.70 else 3))
        if count == 0:
            self.job_board = []
            self._board_ts = time.time()
            self._board_car_sig = f"{veh['car_id'] if veh else 'none'}|{c_rank}|{seats}|{int(car_price)}|{lvl}|{1 if car_damaged else 0}|{1 if rating_ok else 0}"
            self._board_origin = (float(player_coords[0]), float(player_coords[2]))
            return self.job_board

        special_templates = [
            (32, ("car_delivery", "regular", {"min_level": max(1, lvl - 1)})),
            (26, ("car_delivery", "hurry",   {"min_level": max(2, lvl)})),
            (22, ("car_delivery", "regular", {"min_level": min(16, max(lvl + 2, 5)), "car_min_price": 90000})),
            (18, ("tf_client_car", "sightseeing", {"min_rating": PREMIUM_MIN_RATING})),
            (16, ("tf_client_car", "hotlap", {"car_min_price": 95000, "min_rating": PREMIUM_MIN_RATING})),
            (14, ("tf_client_car", "daredevil", {"car_min_price": 75000, "min_rating": PREMIUM_MIN_RATING})),
        ]
        picked = _weighted_sample_no_replace(
            [t for _, t in special_templates],
            [w for w, _ in special_templates],
            count,
        )
        rare_idx = random.randrange(count) if random.random() < 0.30 else -1
        offers = []
        for idx, (m, urg_k, req_d) in enumerate(picked):
            offers.append(self._build_offer(m, player_coords, urgency=urg_k, high_pay=True, is_rare=(idx == rare_idx), forced_reqs=req_d))

        offers.sort(key=lambda x: (0 if x["eligible"] else 1, float(x.get("pickup_km", 999.0)), -float(x.get("payout", 0.0))))
        self.job_board = offers
        self._board_ts = time.time()
        self._board_car_sig = f"{veh['car_id'] if veh else 'none'}|{c_rank}|{seats}|{int(car_price)}|{lvl}|{1 if car_damaged else 0}|{1 if rating_ok else 0}"
        self._board_origin = (float(player_coords[0]), float(player_coords[2]))
        return self.job_board

    def get_job_board(self, player_coords: list) -> list:
        """Returns 0-3 Special Contracts, auto-refreshing if stale (>6m) or relocated >1.5 km."""
        veh, lvl, c_rank, seats, car_price, _ = self._car_spec_ctx()
        car_damaged = bool(veh and float(veh.get("damage_pct", 0.0)) >= 1.0)
        rating_ok = self.eco.get_driver_rating() > PREMIUM_MIN_RATING
        sig = f"{veh['car_id'] if veh else 'none'}|{c_rank}|{seats}|{int(car_price)}|{lvl}|{1 if car_damaged else 0}|{1 if rating_ok else 0}"
        px_l, _, pz_l = player_coords
        has_live_pos = math.hypot(px_l, pz_l) > 10.0
        relocated = False
        if has_live_pos:
            if self._board_origin is None or math.hypot(self._board_origin[0], self._board_origin[1]) <= 10.0:
                relocated = True
            elif math.hypot(px_l - self._board_origin[0], pz_l - self._board_origin[1]) > 1500.0:
                relocated = True
        if self._board_ts == 0.0 or relocated or (time.time() - self._board_ts > 360.0):
            return self.refresh_job_board(player_coords)
        if sig != self._board_car_sig:
            self._board_car_sig = sig
            for o in self.job_board:
                elig, lock_reason = self._evaluate_offer(o)
                o["eligible"] = elig
                o["lock_reason"] = lock_reason
        if math.hypot(px_l, pz_l) > 10.0:
            dm_l = self.eco.config.get("world_distance_mult", 1.15)
            for o in self.job_board:
                jp = o.get("job_payload") or {}
                if "origin_x" in jp and "origin_z" in jp:
                    o["pickup_km"] = round(ROAD_ROUTER.route_km(px_l, pz_l, float(jp["origin_x"]), float(jp["origin_z"]), dm_l), 1)
        self.job_board.sort(key=lambda x: (0 if x["eligible"] else 1, float(x.get("pickup_km", 999.0)), -float(x.get("payout", 0.0))))
        return self.job_board

    def accept_board_offer(self, offer_id: str, player_coords: list) -> tuple[bool, str]:
        if self.eco.save.get("active_job"):
            return False, "Finish or cancel your active contract first."
        if self.eco.unpaid_rental_lock:
            return False, "Insufficient funds for active rental — switch back to an owned car first!"
        board = self.get_job_board(player_coords)
        offer = next((o for o in board if o["offer_id"] == offer_id), None)
        if not offer:
            return False, "Contract expired — board refreshed."
        elig, lock_reason = self._evaluate_offer(offer)
        offer["eligible"] = elig
        offer["lock_reason"] = lock_reason
        if not elig:
            return False, f"Contract locked ({lock_reason})!"
        job = dict(offer["job_payload"])
        # Sync active car_id if Ring Taxi was accepted after a car swap
        if job.get("kind") == "tf_taxi":
            veh = self.eco.get_active_vehicle_info()
            if veh:
                job["car_id"] = veh["car_id"]
        self.eco.save["active_job"] = job
        self.eco.maybe_show_tutorial("dispatch_first")
        self.eco.persist(immediate=True)
        return True, f"{job['type']}: {job['origin_name']} -> {job['dest_name']} ({job['dist_km']} km | {format_mmss(job['time_limit'])})"

    def confirm_pickup_stage(self):
        """Marks cargo/passenger/car loaded and arms the timer — countdown waits until the car starts moving!"""
        job = self.eco.save.get("active_job")
        if not job or job.get("stage") != "pickup":
            return
        job["stage"] = "ready"
        job["pickup_ts"] = None
        job["hold_sec"] = 0.0
        job["hold_start_ts"] = None
        job["hold_kind"] = ""
        job["frozen_elapsed"] = None
        if job.get("kind") in ("car_delivery", "tf_client_car", "tf_taxi"):
            job["car_condition"] = 100.0
            job["ring_dmg_pct"] = 0.0
            if job.get("kind") in ("car_delivery", "tf_client_car"):
                self.eco.last_damage = None
        lim_str = format_mmss(job["time_limit"])
        if job.get("kind") == "car_delivery":
            if job.get("is_track_delivery"):
                self.eco.notify(
                    f"TRACK CAR READY! Drive forward ({job.get('track_route_label', 'Forward Lap')} · {job['dist_km']} km) -> {job['dest_name']}. Timer ({lim_str}) starts on exit!",
                    "ok", True
                )
            else:
                self.eco.notify(f"CAR READY! Set GPS -> {job['dest_name']}. Timer ({lim_str}) starts when you drive!", "ok", True)
        elif job.get("kind") == "tf_client_car":
            self.eco.notify(
                f"CLIENT CAR READY ({job.get('delivery_car_name', 'Client Car')})! Drive through the TF Gate onto the Nordschleife (Target {lim_str}).",
                "ok", True
            )
        elif job.get("kind") == "tf_taxi":
            pax = job.get("pax", 1)
            self.eco.notify(
                f"RING TAXI BOARDED ({pax} pax)! Drive through the TF Gate onto the Nordschleife to start the lap (Target {lim_str}).",
                "ok", True
            )
        elif job.get("kind") == "freight":
            self.eco.notify(f"CARGO LOADED! Set GPS -> {job['dest_name']}. Timer ({lim_str}) starts when you drive!", "ok", True)
        else:
            self.eco.notify(f"PASSENGER BOARDED! Set GPS -> {job['dest_name']}. Timer ({lim_str}) starts when you drive!", "ok", True)
        self.eco.persist(immediate=True)

    def start_dropoff_timer(self, player_coords: list = None):
        """Starts the actual drop-off countdown once the player begins driving from the pickup."""
        job = self.eco.save.get("active_job")
        if not job or job.get("stage") != "ready":
            return
        job["stage"] = "dropoff"
        job["pickup_ts"] = time.time()
        job["hold_sec"] = 0.0
        job["hold_start_ts"] = None
        job["hold_kind"] = ""
        job["frozen_elapsed"] = None
        job["dropoff_driven_km"] = 0.0
        if player_coords and math.hypot(player_coords[0], player_coords[2]) > 10.0 and job.get("kind") not in ("tf_taxi", "tf_client_car") and not job.get("is_track_delivery"):
            dm = self.eco.config.get("world_distance_mult", 1.15)
            sd = ROAD_ROUTER.route_km(player_coords[0], player_coords[2], float(job["dest_x"]), float(job["dest_z"]), dm)
            job["start_dist_km"] = max(0.2, round(sd, 2))
        else:
            job["start_dist_km"] = max(0.2, float(job.get("dist_km", 1.0)))
        lim_str = format_mmss(job["time_limit"])
        if job.get("kind") in ("tf_taxi", "tf_client_car"):
            fee_note = ""
            if not job.get("tf_billed"):
                job["tf_billed"] = True
                fee_note = f" · {self.eco.bill_tf_gate_ticket()}"
            lbl = "CLIENT RING LAP" if job.get("kind") == "tf_client_car" else "RING TAXI LAP"
            self.eco.notify(f"{lbl} STARTED! Target {lim_str}{fee_note}", "info", True)
        elif job.get("is_track_delivery"):
            self.eco.notify(
                f"PIT-TO-PIT LAP STARTED! {job.get('track_route_label', 'Forward Lap')} ({job['dist_km']} km) -> {job['dest_name']} ({lim_str}).",
                "info", True
            )
        else:
            self.eco.notify(f"DEPARTED! {lim_str} timer started -> {job['dest_name']}.", "info", True)
        self.eco.persist(immediate=True)

    def _poi_radius(self, name: str, default: float = 65.0) -> float:
        """Returns the real POI/Garage arrival radius (+15m parking cushion) so offroad landmarks like Burgruine Nurburg trigger reliably."""
        nm = (name or "").strip().lower()
        if nm:
            for loc in list(self.eco.zones) + list(self.eco.garages):
                if (loc.get("name") or "").strip().lower() == nm:
                    return max(default, float(loc.get("radius", default)) + 15.0)
        return default

    def tick_background_timers(self, tel: TelemetryState):
        """Runs on EVERY tick (even while PAUSED, in Garage UI, or World Map!) for background loading/unloading & declined shift search timers."""
        now = time.time()
        job = self.eco.save.get("active_job")
        if job and job.get("hold_start_ts"):
            hk = job.get("hold_kind", "")
            el_h = max(0.0, now - float(job["hold_start_ts"]))
            job["hold_sec"] = round(min(STOP_HOLD_SECONDS, el_h), 2)
            if hk == "pickup" and job.get("stage") == "pickup" and el_h >= STOP_HOLD_SECONDS:
                job["hold_sec"] = 0.0
                job["hold_start_ts"] = None
                job["hold_kind"] = ""
                self.confirm_pickup_stage()
            elif hk == "dropoff" and job.get("stage") == "dropoff" and el_h >= STOP_HOLD_SECONDS:
                job["hold_sec"] = 0.0
                job["hold_start_ts"] = None
                job["hold_kind"] = ""
                self.complete_active_job(tel.coords if tel else [0.0, 0.0, 0.0])

        # Declined shift search timer (5-30s) -> pops new offer OR 'No other jobs available at the moment'
        sh = self.eco.save.get("active_shift")
        if isinstance(sh, dict) and not self.eco.save.get("active_job") and not sh.get("pending_offer") and float(sh.get("wait_until", 0.0)) > 0.0:
            if now >= float(sh["wait_until"]):
                sh["wait_until"] = 0.0
                if random.random() < 0.22:
                    sh["no_jobs_msg"] = True
                    self.eco.notify("No other jobs available at the moment.", "info", False)
                else:
                    sh["no_jobs_msg"] = False
                    coords = tel.coords if (tel and tel.connected) else [4041.4, 0.0, 4816.3]
                    sh["pending_offer"] = self._build_shift_offer(sh["kind"], coords)
                self.eco.persist()

    def poll_gforce_fast(self, tel: TelemetryState, dt: float, in_circuit_race: bool = False):
        """15 Hz radial G-force comfort / fragile-cargo tracker matching the circular G-force HUD 1:1.

        Uses smoothed radial G + brief sustained-exceedance grace so small road bumps & kerbs never penalize comfort,
        while genuine hard cornering/braking/acceleration above the ring drains smoothly.
        """
        now = time.time()
        self._last_gf_fast_ts = now
        job = self.eco.save.get("active_job")
        if not job or not tel.connected or tel.is_paused or in_circuit_race or job.get("stage") != "dropoff":
            self._smooth_mag_g = 0.0
            self._gf_over_sec = 0.0
            return
        if job.get("hold_kind") == "dropoff" and job.get("hold_start_ts"):
            self._gf_over_sec = 0.0
            return
        is_taxi_comfort = bool(job.get("kind") == "taxi" and job.get("urgency") not in ("hurry", "daredevil"))
        is_chauffeur = bool(job.get("kind") == "taxi" and job.get("urgency") == "chauffeur")
        is_fragile_cargo = bool(job.get("kind") == "freight" and job.get("urgency") == "fragile")
        if not (is_taxi_comfort or is_fragile_cargo):
            self._gf_over_sec = 0.0
            return
        lat_g = float(tel.acc_g[0]) if tel.acc_g else 0.0
        lon_g = float(tel.acc_g[2]) if tel.acc_g else 0.0
        # Smoothed 2D radial G magnitude (~180 ms EMA time constant) absorbs brief 1-2 tick road bumps & kerbs
        raw_mag = math.hypot(lat_g, lon_g)
        prev_mag = float(getattr(self, "_smooth_mag_g", 0.0))
        mag_g = 0.38 * raw_mag + 0.62 * prev_mag
        self._smooth_mag_g = mag_g

        prof_key = "chauffeur" if is_chauffeur else ("fragile" if is_fragile_cargo else "regular")
        # Tiny standstill-launch pad only under 18 km/h so crawling off the line doesn't falsely spike
        bump_pad = max(0.0, (18.0 - tel.speed_kmh) / 18.0) * 0.08
        g_lim = self.get_smoothness_g_limit(prof_key) + bump_pad
        step_dt = max(0.02, min(0.25, float(dt)))

        if mag_g > (g_lim - 0.05) and mag_g <= g_lim:
            self._last_gf_warn_ts = now
        if mag_g > g_lim:
            excess_g = mag_g - g_lim
            over_sec = float(getattr(self, "_gf_over_sec", 0.0)) + step_dt
            self._gf_over_sec = over_sec
            # Ignore short road bumps (<0.22s over limit) unless it's a huge impact/slam (>=0.32G excess)
            if over_sec < 0.22 and excess_g < 0.32:
                return
            c_mult = max(0.5, float(self.eco.bal("comfort_drop_mult") or 1.6))
            drain = min((excess_g * 7.5 + (excess_g ** 2) * 22.0) * c_mult * step_dt, 18.0 * c_mult * step_dt)
            if drain > 0.005:
                job["clean_drive_sec"] = 0.0
                old_c = float(job.get("comfort", 100.0))
                new_c = max(0.0, round(old_c - drain, 2))
                job["comfort"] = new_c
                self._last_gf_drain_ts = now
                if now - float(getattr(self, "_last_gf_flash_ts", 0.0)) >= 0.45:
                    self._last_gf_flash_ts = now
                    self.eco.trigger_flash("cargo" if is_fragile_cargo else "comfort", "error")
                if int(old_c // 15) > int(new_c // 15):
                    if is_fragile_cargo:
                        self.eco.notify_warning("fragile_cargo", f"FRAGILE CARGO DAMAGED! Integrity dropped to {new_c:.0f}% (affects payout).")
                    elif is_chauffeur:
                        self.eco.notify_warning("strict_discomfort", f"STRICT PASSENGER DISCOMFORT! Smoothness dropped to {new_c:.0f}%.")
                    else:
                        self.eco.notify_warning("pax_discomfort", f"PASSENGER DISCOMFORT! Smoothness dropped to {new_c:.0f}% (affects payout & tip).")
        else:
            # Decay bump accumulator quickly once back inside the ring
            self._gf_over_sec = max(0.0, float(getattr(self, "_gf_over_sec", 0.0)) - step_dt * 2.5)

    def tick_comfort_and_arrivals(self, tel: TelemetryState, dt: float, in_circuit_race: bool):
        self.tick_background_timers(tel)
        job = self.eco.save.get("active_job")

        # 1. DAREDEVIL ADRENALINE GAUGE (freezes completely while unloading so stopping never hurts score!)
        is_unloading = bool(job and job.get("hold_kind") == "dropoff" and job.get("hold_start_ts"))
        is_daredevil = bool(job and job.get("kind") in ("taxi", "tf_taxi", "tf_client_car") and job.get("urgency") == "daredevil")
        if is_daredevil and job.get("stage") == "dropoff" and not is_unloading and tel.connected and not in_circuit_race:
            now = time.time()
            raw_lat = abs(tel.acc_g[0])
            raw_lon = abs(tel.acc_g[2])
            self._smooth_lat_g = 0.55 * raw_lat + 0.45 * self._smooth_lat_g
            self._smooth_lon_g = 0.55 * raw_lon + 0.45 * self._smooth_lon_g
            lat_g = self._smooth_lat_g
            lon_g = self._smooth_lon_g
            decel_spike = max(0.0, (self.eco.last_speed - tel.speed_kmh) / max(0.1, dt))

            gain = 0.0
            is_ring_dd = job.get("kind") in ("tf_taxi", "tf_client_car")
            dd_lat_thr = self.get_daredevil_g_target(is_ring_dd)
            if is_ring_dd:
                # Circuit-tuned Nordschleife Daredevil: thrilled by high speed, hard cornering/braking & drifts
                if tel.speed_kmh > 160.0:
                    gain += ((tel.speed_kmh - 160.0) / 40.0) * 1.65 * dt
                if lat_g > dd_lat_thr:
                    gain += (lat_g - dd_lat_thr) * 10.5 * dt
                if lon_g > max(0.3, dd_lat_thr - 0.10):
                    gain += (lon_g - max(0.3, dd_lat_thr - 0.10)) * 7.8 * dt
                if decel_spike > 22.0:
                    gain += min(4.0, (decel_spike - 22.0) * 0.24) * dt
                # Drift / powerslide excitement bonus
                if lat_g >= max(0.4, dd_lat_thr - 0.07) and tel.speed_kmh >= 60.0 and tel.gas >= 0.45:
                    gain += 4.2 * dt
                max_gain_s = 12.0
                cool_fast, cool_slow, fast_spd = 0.28, 0.62, 130.0
            else:
                # Street-tuned Eifel Daredevil: gets very excited on high G-forces, drifts & spirited speed
                if tel.speed_kmh > 100.0:
                    gain += ((tel.speed_kmh - 100.0) / 36.0) * 1.45 * dt
                if lat_g > dd_lat_thr:
                    gain += (lat_g - dd_lat_thr) * 8.8 * dt
                if lon_g > max(0.25, dd_lat_thr - 0.03):
                    gain += (lon_g - max(0.25, dd_lat_thr - 0.03)) * 6.8 * dt
                if decel_spike > 18.0:
                    gain += min(3.0, (decel_spike - 18.0) * 0.22) * dt
                # Drift / powerslide excitement bonus
                if lat_g >= dd_lat_thr and tel.speed_kmh >= 45.0 and tel.gas >= 0.40:
                    gain += 3.8 * dt
                lim = self.eco.current_speed_limit
                if lim > 0 and tel.speed_kmh > lim + 25.0:
                    gain += 0.90 * dt
                max_gain_s = 9.5
                cool_fast, cool_slow, fast_spd = 0.08, 0.20, 85.0

            cur_adr = float(job.get("adrenaline", 25.0))
            if gain >= 0.35 * dt:
                new_adr = min(100.0, round(cur_adr + min(gain, max_gain_s * dt), 1))
                job["adrenaline"] = new_adr
                job["adrenaline_surging"] = True
                job["bored_sec"] = 0.0
                # Rare green positive feedback icon when actively pumping adrenaline high!
                last_pos = float(job.get("last_pos_flash_ts", 0.0))
                if gain >= 1.2 * dt and new_adr >= 60.0 and (now - last_pos >= 28.0):
                    job["last_pos_flash_ts"] = now
                    self.eco.trigger_flash("thrill", "ok")
                self.eco.persist()
            else:
                # Empties slowly when cruising gently or stopped
                cool = (cool_fast if tel.speed_kmh >= fast_spd else cool_slow) * dt
                new_adr = max(0.0, round(cur_adr - cool, 1))
                job["adrenaline"] = new_adr
                job["adrenaline_surging"] = False
                bored_s = float(job.get("bored_sec", 0.0)) + dt
                job["bored_sec"] = bored_s
                # Center-screen amber warning icon if the Daredevil passenger is getting bored!
                last_bored = float(job.get("last_bored_flash_ts", 0.0))
                if (bored_s >= 6.0 or (new_adr < 48.0 and bored_s >= 2.5)) and (now - last_bored >= 7.5):
                    job["last_bored_flash_ts"] = now
                    self.eco.trigger_flash("bored", "warn")
                self.eco.persist()

        # 2. Smoothness (15 Hz fast radial G-force tracker + 1 Hz Speed-Limit Compliance & Ultra-Slow Taxi Recovery)
        is_taxi_comfort = bool(job and job.get("kind") == "taxi" and job.get("urgency") not in ("hurry", "daredevil"))
        is_chauffeur = bool(job and job.get("kind") == "taxi" and job.get("urgency") == "chauffeur")
        is_fragile_cargo = bool(job and job.get("kind") == "freight" and job.get("urgency") == "fragile")
        if (
            (is_taxi_comfort or is_fragile_cargo)
            and job.get("stage") == "dropoff"
            and not is_unloading
            and tel.connected
            and not in_circuit_race
        ):
            now = time.time()
            if now - float(getattr(self, "_last_gf_fast_ts", 0.0)) > 0.6:
                self.poll_gforce_fast(tel, dt, in_circuit_race=in_circuit_race)
            prof_key = "chauffeur" if is_chauffeur else ("fragile" if is_fragile_cargo else "regular")
            c_mult = max(0.5, float(self.eco.bal("comfort_drop_mult") or 1.6))
            recent_gf_hit = (now - float(getattr(self, "_last_gf_drain_ts", 0.0)) < 1.1)
            jerky_warning = (now - float(getattr(self, "_last_gf_warn_ts", 0.0)) < 1.1)
            smooth_drain = 0.0

            # Speed-limit compliance with 5-second adjustment grace window BEFORE comfort drops:
            # - Strict Taxi ('chauffeur'): +10% tolerance over posted limit
            # - Regular Taxi: +25 km/h over posted limit (drops comfort when speeding excessively)
            speed_drain = 0.0
            speeding_now = False
            speeding_warn_only = False
            lim = self.eco.current_speed_limit
            spd_sec = float(job.get("speeding_sec", 0.0))
            if is_taxi_comfort and lim > 0 and now >= self.eco.speed_limit_grace_until:
                strict_max = lim * 1.10
                reg_max = lim + 25.0
                if is_chauffeur and tel.speed_kmh > strict_max:
                    speeding_now = True
                    spd_sec += dt
                    job["speeding_sec"] = spd_sec
                    if spd_sec < 5.0:
                        speeding_warn_only = True
                        if now - self.eco._last_speed_warn_ts >= 4.5:
                            self.eco._last_speed_warn_ts = now
                            rem_g = max(1, int(round(5.0 - spd_sec)))
                            self.eco.notify_warning(
                                "speed_warn_grace",
                                f"SPEEDING ({tel.speed_kmh:.0f} / {lim} km/h) — Slow down within {rem_g}s!",
                                max_shows=3,
                            )
                    else:
                        overspeed = max(1.0, tel.speed_kmh - strict_max)
                        speed_drain = min(2.8 * c_mult * dt, (1.1 + overspeed * 0.13) * c_mult * dt)
                        if now - self.eco._last_speed_warn_ts >= 5.5:
                            self.eco._last_speed_warn_ts = now
                            self.eco.notify_warning(
                                "speed_penalty",
                                f"SPEEDING PENALTY ({tel.speed_kmh:.0f} / {lim} km/h)! Strict passenger comfort dropping.",
                                max_shows=3,
                            )
                elif not is_chauffeur and tel.speed_kmh > reg_max:
                    speeding_now = True
                    spd_sec += dt
                    job["speeding_sec"] = spd_sec
                    if spd_sec < 5.0:
                        speeding_warn_only = True
                        if now - self.eco._last_speed_warn_ts >= 4.5:
                            self.eco._last_speed_warn_ts = now
                            rem_g = max(1, int(round(5.0 - spd_sec)))
                            self.eco.notify_warning(
                                "speed_warn_grace",
                                f"TOO FAST ({tel.speed_kmh:.0f} / {lim} km/h) — Ease off within {rem_g}s!",
                                max_shows=3,
                            )
                    else:
                        overspeed = max(1.0, tel.speed_kmh - reg_max)
                        speed_drain = min(2.0 * c_mult * dt, (0.85 + overspeed * 0.08) * c_mult * dt)
                        if now - self.eco._last_speed_warn_ts >= 5.5:
                            self.eco._last_speed_warn_ts = now
                            self.eco.notify_warning(
                                "speed_penalty",
                                f"EXCESSIVE SPEED ({tel.speed_kmh:.0f} / {lim} km/h)! Passenger comfort dropping.",
                                max_shows=3,
                            )
                else:
                    job["speeding_sec"] = max(0.0, spd_sec - dt * 3.0)
            else:
                job["speeding_sec"] = max(0.0, spd_sec - dt * 3.0)

            drain = smooth_drain + speed_drain
            if drain >= 0.15:
                job["clean_drive_sec"] = 0.0
                old_c = job.get("comfort", 100.0)
                new_c = max(0.0, round(old_c - drain, 1))
                job["comfort"] = new_c
                # Red icon flash when comfort / cargo is actively losing points
                if speed_drain >= smooth_drain and speeding_now:
                    self.eco.trigger_flash("speed", "error")
                elif is_fragile_cargo:
                    self.eco.trigger_flash("cargo", "error")
                else:
                    self.eco.trigger_flash("comfort", "error")
                if not speeding_now and int(old_c // 15) > int(new_c // 15):
                    if is_fragile_cargo:
                        self.eco.notify_warning("fragile_cargo", f"FRAGILE CARGO DAMAGED! Integrity dropped to {new_c:.0f}% (affects payout).")
                    elif is_chauffeur:
                        self.eco.notify_warning("strict_discomfort", f"STRICT PASSENGER DISCOMFORT! Smoothness dropped to {new_c:.0f}%.")
                    else:
                        self.eco.notify_warning("pax_discomfort", f"PASSENGER DISCOMFORT! Smoothness dropped to {new_c:.0f}% (affects payout & tip).")
                self.eco.persist()
            elif speeding_warn_only:
                # Pre-penalty amber speeding warning (during 10s adjustment grace!)
                self.eco.trigger_flash("speed", "warn")
            elif jerky_warning and not recent_gf_hit:
                # Pre-penalty amber jerky movement warning BEFORE comfort drops!
                self.eco.trigger_flash("cargo" if is_fragile_cargo else "comfort", "warn")
            elif is_taxi_comfort and tel.speed_kmh >= 10.0 and not speeding_now and not recent_gf_hit:
                # Ultra-slow comfort recovery on Taxi ONLY — scales with car class (slower on cheaper cars!)
                clean_s = float(job.get("clean_drive_sec", 0.0)) + dt
                job["clean_drive_sec"] = clean_s
                cur_c = float(job.get("comfort", 100.0))
                if clean_s >= 15.0 and cur_c < 100.0:
                    _, _, _, _, c_price, _ = self._car_spec_ctx()
                    lux_mult = 1.50 if c_price >= VIP_MIN_PRICE else 1.00
                    regen = (0.04 if is_chauffeur else 0.06) * lux_mult * dt
                    job["comfort"] = min(100.0, round(cur_c + regen, 2))
                    self.eco.persist()
                # Rare green positive feedback icon for sustained smooth driving / recovery!
                last_pos = float(job.get("last_pos_flash_ts", 0.0))
                if clean_s >= 22.0 and tel.speed_kmh >= 30.0 and (cur_c < 100.0 or cur_c >= 96.0) and (now - last_pos >= 32.0):
                    job["last_pos_flash_ts"] = now
                    self.eco.trigger_flash("smooth", "ok")
            elif is_fragile_cargo and tel.speed_kmh >= 25.0:
                clean_s = float(job.get("clean_drive_sec", 0.0)) + dt
                job["clean_drive_sec"] = clean_s
                last_pos = float(job.get("last_pos_flash_ts", 0.0))
                if clean_s >= 28.0 and float(job.get("comfort", 100.0)) >= 94.0 and (now - last_pos >= 35.0):
                    job["last_pos_flash_ts"] = now
                    self.eco.trigger_flash("cargo_ok", "ok")

        if job and tel.connected and not in_circuit_race:
            st = job.get("stage", "pickup")
            kind = job.get("kind", "")
            is_tf_run = kind in ("tf_taxi", "tf_client_car")
            is_car_swap_job = kind in ("car_delivery", "tf_client_car")
            if st == "pickup":
                # Keep an already-running loading bar advancing in the background even if player enters Garage/Map!
                if job.get("hold_kind") == "pickup" and job.get("hold_start_ts"):
                    if not self.eco.is_in_garage_ui(tel) and not self.eco.is_map_open() and math.hypot(tel.coords[0], tel.coords[2]) > 10.0 and tel.speed_kmh >= 3.0:
                        job["hold_sec"] = 0.0
                        job["hold_start_ts"] = None
                        job["hold_kind"] = ""
                        self.eco.notify_warning("moved_early_pickup", "MOVED TOO EARLY — Stop at pickup to load.")
                    return
                if self.eco.is_in_garage_ui(tel) or math.hypot(tel.coords[0], tel.coords[2]) <= 10.0:
                    return
                if is_car_swap_job:
                    pick_rad = max(350.0, self._poi_radius(job.get("origin_name", ""), 65.0))
                elif is_tf_run:
                    pick_rad = 140.0
                else:
                    pick_rad = self._poi_radius(job.get("origin_name", ""), 65.0)
                in_rad = math.hypot(tel.coords[0] - job["origin_x"], tel.coords[2] - job["origin_z"]) <= pick_rad
                car_ok = True
                if is_car_swap_job:
                    from economy import match_catalog_car_from_shm
                    matched = match_catalog_car_from_shm(tel.car_model)
                    car_ok = bool(matched and matched["id"] == job.get("delivery_car_id"))
                if is_car_swap_job and car_ok:
                    if job.get("swapped_at_origin") or job.get("entered_origin_garage") or (in_rad and tel.speed_kmh >= 2.0):
                        job["hold_sec"] = 0.0
                        job["hold_start_ts"] = None
                        job["hold_kind"] = ""
                        job["swapped_at_origin"] = False
                        job["entered_origin_garage"] = False
                        self.confirm_pickup_stage()
                        return
                if in_rad and car_ok and tel.speed_kmh < 2.0:
                    job["hold_start_ts"] = time.time()
                    job["hold_sec"] = 0.05
                    job["hold_kind"] = "pickup"
            elif st == "ready":
                if is_tf_run:
                    shm_live = 0.5 < float(getattr(tel, "current_lap_sec", 0.0)) < 60.0
                    br_cfg = getattr(self.eco, "btg_bridge", None) or {"x": 3901.4, "z": 4926.3, "r": 32.0}
                    if shm_live or btg_crossed_bridge(tel.coords[0], tel.coords[2], tel.speed_kmh, radius=float(br_cfg.get("r", 32.0)), center_xz=(float(br_cfg["x"]), float(br_cfg["z"]))):
                        self.start_dropoff_timer(tel.coords)
                        if shm_live:
                            job["pickup_ts"] = time.time() - float(tel.current_lap_sec)
                else:
                    if tel.speed_kmh >= 8.0:
                        self.start_dropoff_timer(tel.coords)
            elif st == "dropoff":
                # Keep an already-running unloading bar advancing in the background while mission bars stay FROZEN!
                if job.get("hold_kind") == "dropoff" and job.get("hold_start_ts"):
                    if not self.eco.is_in_garage_ui(tel) and not self.eco.is_map_open() and math.hypot(tel.coords[0], tel.coords[2]) > 10.0 and tel.speed_kmh >= 3.0:
                        job["hold_sec"] = 0.0
                        job["hold_start_ts"] = None
                        job["hold_kind"] = ""
                        job["frozen_elapsed"] = None
                        self.eco.notify_warning("moved_early_dropoff", "MOVED TOO EARLY — Stop at destination to unload.")
                    return
                if is_tf_run and not job.get("official_btg_sec"):
                    cur_shm_s = float(getattr(tel, "current_lap_sec", 0.0))
                    if 1.0 < cur_shm_s < 1800.0 and not job.get("gantry_lap_sec"):
                        job["shm_btg_live_sec"] = round(cur_shm_s, 2)
                    if not job.get("gantry_lap_sec"):
                        elapsed_now = time.time() - (job.get("pickup_ts") or time.time())
                        drv_lap = float(job.get("lap_driven_km", 0.0))
                        ga_cfg = getattr(self.eco, "btg_gantry", None) or {"x": 4321.4, "z": 4684.1, "r": 35.0}
                        if elapsed_now >= float(job.get("min_lap_sec", 300)) and drv_lap >= 17.5 and btg_at_gantry(tel.coords[0], tel.coords[2], radius=float(ga_cfg.get("r", 35.0)), center_xz=(float(ga_cfg["x"]), float(ga_cfg["z"]))):
                            g_sec = float(job.get("shm_btg_live_sec") or elapsed_now)
                            job["gantry_lap_sec"] = round(g_sec, 2)
                            self.eco.notify(
                                f"GANTRY CROSSED ({format_mmss(g_sec)}) — Slow down and park at Touristenfahrten Exit!",
                                "ok", False
                            )
                drop_rad = 115.0 if (is_tf_run or job.get("is_track_delivery")) else self._poi_radius(job.get("dest_name", ""), 65.0)
                in_rad = math.hypot(tel.coords[0] - job["dest_x"], tel.coords[2] - job["dest_z"]) <= drop_rad
                lap_ok = True
                if is_tf_run:
                    elapsed = float(job.get("official_btg_sec") or job.get("gantry_lap_sec") or (time.time() - (job.get("pickup_ts") or time.time())))
                    lap_ok = elapsed >= float(job.get("min_lap_sec", 300))
                elif job.get("is_track_delivery"):
                    elapsed = time.time() - (job.get("pickup_ts") or time.time())
                    min_s = float(job.get("min_lap_sec", 90))
                    min_km = float(job.get("dist_km", 5.0)) * 0.65
                    lap_ok = (elapsed >= min_s) and (float(job.get("dropoff_driven_km", 0.0)) >= min_km)
                if in_rad and lap_ok and tel.speed_kmh < 1.5:
                    # Freeze mission elapsed clock immediately so standing still never penalizes you!
                    job["frozen_elapsed"] = round(
                        float(job.get("official_btg_sec") or job.get("gantry_lap_sec") or max(1.0, time.time() - (job.get("pickup_ts") or time.time()))),
                        2,
                    )
                    job["hold_start_ts"] = time.time()
                    job["hold_sec"] = 0.05
                    job["hold_kind"] = "dropoff"

    def complete_active_job(self, player_coords: list = None):
        job = self.eco.save.get("active_job")
        if not job:
            return
        start_t = job.get("pickup_ts") or time.time()
        is_tf_taxi = job.get("kind") in ("tf_taxi", "tf_client_car")
        if job.get("frozen_elapsed") is not None:
            elapsed = max(1.0, float(job["frozen_elapsed"]))
        elif is_tf_taxi:
            elapsed = max(1.0, float(job.get("official_btg_sec") or job.get("gantry_lap_sec") or (time.time() - start_t)))
        else:
            elapsed = max(1.0, time.time() - start_t)
        limit = job["time_limit"]
        base = job["base_payout"]
        dmg_pen = job.get("damage_penalty", 0.0)
        is_taxi = (job.get("kind") == "taxi")
        is_chauffeur = (is_taxi and job.get("urgency") == "chauffeur")
        is_daredevil = (job.get("kind") in ("taxi", "tf_taxi", "tf_client_car") and job.get("urgency") == "daredevil")
        is_freight = (job.get("kind") == "freight")
        is_fragile = (is_freight and job.get("urgency") == "fragile")
        has_comfort = (is_taxi and job.get("urgency") not in ("hurry", "daredevil")) or is_freight
        comfort = job.get("comfort", 100.0)
        adrenaline = float(job.get("adrenaline", 25.0))

        # Universal clean bonus/penalty rules:
        #   Clean Bonus: +25% (+15% partial tier) — capped to 0% when hungry/exhausted
        #   Late Penalty: -15% if over time (-30% if > 2 min late)
        #   Quality Penalty: -0.5% per point under 75% Comfort/Cargo or 50% Adrenaline (max -35%)
        impaired = (self.eco.save["hunger"] > 80.0) or (self.eco.save["fatigue"] > 80.0)
        speed_tip = 0.0
        comfort_tip = 0.0
        late_pen = 0.0
        quality_pen = 0.0

        over_sec = elapsed - limit
        if over_sec > (45.0 if (is_tf_taxi and job.get("urgency") == "hotlap") else 0.0):
            late_pen = round(base * (0.30 if over_sec > 120.0 else 0.15), 2)

        if is_tf_taxi:
            if job.get("urgency") == "hotlap":
                if not impaired and dmg_pen == 0.0 and elapsed <= limit:
                    speed_tip = round(base * 0.25, 2)
                elif not impaired and elapsed <= limit + 45.0:
                    speed_tip = round(base * 0.15, 2)
            elif is_daredevil:
                if not impaired and dmg_pen == 0.0 and adrenaline >= 80.0:
                    comfort_tip = round(base * 0.25, 2)
                elif not impaired and adrenaline >= 60.0:
                    comfort_tip = round(base * 0.15, 2)
                elif adrenaline < 50.0:
                    quality_pen = round(base * min(0.35, (50.0 - adrenaline) * 0.005), 2)
            else:
                if not impaired and dmg_pen == 0.0 and elapsed <= limit:
                    comfort_tip = round(base * 0.25, 2)
            # Update BTG Personal Record & Car Collection Book across ALL cars if valid full lap
            if elapsed >= float(job.get("min_lap_sec", 300)):
                cid = job.get("delivery_car_id") if job.get("kind") == "tf_client_car" else (job.get("car_id") or "unknown")
                prev = self.eco.save["tf_records"].get(cid)
                if prev is None or elapsed < prev:
                    self.eco.save["tf_records"][cid] = round(elapsed, 2)
                self.eco.touch_car_collection(cid, btg_sec=round(elapsed, 2))
        else:
            if is_daredevil:
                if not impaired and dmg_pen == 0.0 and adrenaline >= 80.0:
                    comfort_tip = round(base * 0.25, 2)
                elif not impaired and adrenaline >= 60.0:
                    comfort_tip = round(base * 0.15, 2)
                elif adrenaline < 50.0:
                    quality_pen = round(base * min(0.35, (50.0 - adrenaline) * 0.005), 2)
            elif has_comfort:
                if not impaired and dmg_pen == 0.0 and comfort >= 90.0:
                    comfort_tip = round(base * 0.25, 2)
                elif comfort < 75.0:
                    quality_pen = round(base * min(0.35, (75.0 - comfort) * 0.005), 2)
            elif not impaired and dmg_pen == 0.0 and elapsed <= limit * 0.80:
                speed_tip = round(base * 0.25, 2)

        # Calculate whole-number 1 - 5 Star Rating
        stars_f = 5.0
        if is_daredevil:
            if adrenaline < 85.0:
                stars_f -= (85.0 - adrenaline) * 0.035
        elif has_comfort:
            if comfort < 95.0:
                stars_f -= (95.0 - comfort) * 0.035
        if elapsed > limit:
            stars_f -= 1.2
        elif elapsed <= limit * 0.80:
            stars_f += 0.2
        ring_dmg = float(job.get("ring_dmg_pct", 0.0))
        if is_tf_taxi and (ring_dmg >= 1.0 or dmg_pen > 0):
            if ring_dmg >= 25.0:
                stars_f -= 3.0
            elif ring_dmg >= 10.0:
                stars_f -= 2.0
            else:
                stars_f -= 1.0
        elif dmg_pen > 0:
            stars_f -= 1.5
        stars = int(max(1, min(5, round(stars_f))))

        self.eco.save["rating_sum"] = round(self.eco.save.get("rating_sum", 5.0) + stars, 2)
        self.eco.save["rating_count"] = self.eco.save.get("rating_count", 1) + 1

        if job.get("kind") == "car_delivery":
            self.eco.save["stats"]["cars_delivered"] = self.eco.save["stats"].get("cars_delivered", 0) + 1
        else:
            self.eco.save["stats"]["jobs_completed"] += 1
            if job.get("kind") == "freight":
                self.eco.save["stats"]["cargo_deliveries"] = int(self.eco.save["stats"].get("cargo_deliveries", 0)) + 1
        if stars == 5:
            self.eco.save["stats"]["five_star_jobs"] = int(self.eco.save["stats"].get("five_star_jobs", 0)) + 1
        self.eco.session_jobs = int(getattr(self.eco, "session_jobs", 0)) + 1

        if is_tf_taxi:
            if ring_dmg < 5.0:
                self.eco.save["stats"]["clean_ring_laps"] = int(self.eco.save["stats"].get("clean_ring_laps", 0)) + 1
            if stars == 5:
                self.eco.save["stats"]["ring_5star"] = int(self.eco.save["stats"].get("ring_5star", 0)) + 1

        sp_act = self.eco.get_active_sponsor_spec()
        sp_ring_bonus = 0.0
        if is_tf_taxi and sp_act and float(sp_act["perks"].get("ta_ring_bonus", 0.0)) > 0.0:
            sp_ring_bonus = round(base * float(sp_act["perks"]["ta_ring_bonus"]), 2)

        deductions = round(late_pen + quality_pen + dmg_pen, 2)
        prestige_m = self.eco.get_prestige_pay_mult()
        final_pay = max(40.0, round((base + speed_tip + comfort_tip + sp_ring_bonus - deductions) * prestige_m, 2))
        xp_earned = job.get("xp_reward", 45) + (20 if stars == 5 else 0)

        tx_reason = (
            "Ring Coach" if job.get("kind") == "tf_client_car"
            else ("Ring Taxi" if job.get("kind") == "tf_taxi"
                  else ("Car Delivery" if job.get("kind") == "car_delivery"
                        else ("Cargo" if job.get("kind") == "freight" else "Taxi fare")))
        )
        net_pay, loan_paid = self.eco.credit_earnings(final_pay, reason=tx_reason)
        j_cid = job.get("delivery_car_id") or job.get("car_id") or (self.eco.get_active_vehicle_info() or {}).get("car_id", "")
        if j_cid:
            self.eco.touch_car_collection(j_cid, job_done=True)
        self.eco.save["active_job"] = None
        self.job_board = []  # Generate a fresh 5-contract board after every completed job
        self.eco.grant_xp(xp_earned)
        if is_tf_taxi:
            self.eco.record_sponsor_event("ring_job")
        self.eco.refresh_sponsor_offers(notify_new=True)

        receipt = {
            "ts": time.time(),
            "title": job.get("item_name") or job["type"],
            "dest": job["dest_name"],
            "stars": stars,
            "time_mmss": format_mmss(elapsed),
            "base": base,
            "speed_tip": speed_tip,
            "comfort_tip": comfort_tip,
            "deductions": deductions,
            "loan_paid": loan_paid,
            "total": net_pay,
            "xp": xp_earned,
            "balance": round(float(self.eco.save["balance"]), 2),
        }
        self.eco.last_receipt = receipt
        self.eco.pending_job_receipt = receipt
        mh = self.eco.save.setdefault("mission_history", [])
        mh.insert(0, {
            "ts": round(time.time(), 1),
            "date": time.strftime("%Y-%m-%d"),
            "kind": job.get("kind", "job"),
            "title": job.get("item_name") or job.get("type", "Job"),
            "route": f"{job.get('origin_name', '')} → {job.get('dest_name', '')}",
            "payout": round(float(net_pay), 2),
            "stars": stars,
            "status": "done",
        })
        del mh[25:]

        star_str = "★" * stars + "☆" * (5 - stars)
        self.eco.add_log(f"JOB COMPLETE [{star_str} {stars}★] {receipt['title']} → {receipt['dest']} (+{net_pay:.0f} EUR, +{xp_earned} XP)")
        self.eco.check_achievements()
        # Hybrid Shift: queue the next shift job (held behind the job receipt popup until the user dismisses it!)
        sh = self.eco.save.get("active_shift")
        if isinstance(sh, dict) and job.get("from_shift") == sh.get("kind"):
            sh["streak"] = int(sh.get("streak", 0)) + 1
            sh["jobs_done"] = int(sh.get("jobs_done", 0)) + 1
            sh["wait_until"] = 0.0
            sh["no_jobs_msg"] = False
            coords_now = player_coords if (player_coords and math.hypot(player_coords[0], player_coords[2]) > 10.0) else [float(job.get("dest_x", 4041.4)), 0.0, float(job.get("dest_z", 4816.3))]
            sh["pending_offer"] = self._build_shift_offer(sh["kind"], coords_now)
        self.eco.persist(immediate=True)

    def get_race_base_purse(self, car_id: str = "", kind: str = "circuit_race") -> tuple[int, str]:
        """Auto-scales race/sprint base purse to active car class (no arbitrary manual series entry required)."""
        veh = self.eco.get_active_vehicle_info()
        cid = car_id or (veh["car_id"] if veh else "")
        cat = CAR_BY_ID.get(cid, {})
        rc = (cat.get("race_class") or "none").lower()
        price = float(cat.get("price", 30000))
        if rc == "f1" or price >= 1500000:
            base, cls_lbl = 9000, "F1 / Hypercar"
        elif rc == "gt3" or price >= 500000:
            base, cls_lbl = 6500, "GT3 Pro"
        elif rc == "cup_gt2" or price >= 260000:
            base, cls_lbl = 4800, "Cup / GT2"
        elif rc == "gt4_tcr" or price >= 120000:
            base, cls_lbl = 3200, "GT4 / Supercar"
        elif rc == "spec_cup" or price >= 45000:
            base, cls_lbl = 2000, "Sport / Spec Cup"
        else:
            base, cls_lbl = 1200, "Street Class"
        if kind == "sprint":
            base = round(base * 0.72)
        return int(base), cls_lbl

    def infer_session_license(self, car_id: str, track: str = "") -> str:
        """Determines the required 5-tier DMSB/FIA license for a live AC EVO circuit race from car & track."""
        cat = CAR_BY_ID.get(car_id, {})
        matched = [cat] if cat else []
        return _infer_acevo_license(cat.get("cat", ""), cat.get("name", ""), "", matched, track)

    def get_race_rental_fee(self, car_id: str, duration_min: float = 15.0) -> int:
        """Arrive & Drive race car rental fee when racing in an unowned car (non-Works seat)."""
        cat = CAR_BY_ID.get(car_id, {"rent": 35, "price": 50000})
        rate = float(cat.get("rent", 35))
        dur = max(12.0, min(60.0, float(duration_min or 15.0)))
        raw = rate * dur * 0.72
        # Round neatly to nearest 50 EUR and cap reasonably relative to race purse
        bp, _ = self.get_race_base_purse(car_id, "circuit_race")
        capped = min(raw, bp * 0.85)
        return max(150, int(round(capped / 50.0) * 50))

    def get_acevo_gg_races(self, force_refresh: bool = False) -> dict:
        """Returns live acevo.gg Daily Races gated strictly by License; unowned cars are available via Arrive & Drive Rental or Works Team Seat."""
        self.acevo_fetcher.ensure_fresh(force=force_refresh)
        owned_ids = {oc["car_id"] for oc in self.eco.save.get("owned_cars", [])}
        sp_act = self.eco.get_active_sponsor_spec()
        loaner_ids = set(sp_act.get("loaner_cars", [])) if sp_act else set()
        sp_split_pct = int(round(float(sp_act["perks"].get("driver_split", 1.0)) * 100)) if sp_act else 100
        cur_lic = self.eco.get_current_license()
        cur_lic_rank = LICENSE_ORDER.index(cur_lic) if cur_lic in LICENSE_ORDER else 0

        out_races = []
        for r in list(self.acevo_fetcher.races):
            raw_cars = r.get("cars") or []
            matched_cats = []
            seen_ids = set()
            for rc_name in raw_cars:
                m = match_acevo_car_to_catalog(rc_name)
                if m and m["id"] not in seen_ids:
                    seen_ids.add(m["id"])
                    matched_cats.append(m)

            if not matched_cats:
                cl = (r.get("car_class") or "").lower()
                if "gt3" in cl:
                    matched_cats = [c for c in CAR_CATALOG if c.get("race_class") == "gt3"]
                elif "f1" in cl:
                    matched_cats = [c for c in CAR_CATALOG if c.get("race_class") == "f1"]
                elif "mx-5" in cl or "roadster" in cl:
                    matched_cats = [c for c in CAR_CATALOG if c["id"] == "mazda_mx5_nd_cup"]
                elif "gt4" in cl or "tcr" in cl:
                    matched_cats = [c for c in CAR_CATALOG if c.get("race_class") == "gt4_tcr"]
                elif "gt2" in cl or "cup" in cl:
                    matched_cats = [c for c in CAR_CATALOG if c.get("race_class") == "cup_gt2"]

            req_lic = _infer_acevo_license(
                r.get("car_class", ""), r.get("title", ""), r.get("sr_req", ""), matched_cats, r.get("track", "")
            )
            req_lic_rank = LICENSE_ORDER.index(req_lic) if req_lic in LICENSE_ORDER else 0
            has_lic = cur_lic_rank >= req_lic_rank

            owned_matches = [c for c in matched_cats if c["id"] in owned_ids]
            loaner_matches = [c for c in matched_cats if c["id"] in loaner_ids]
            if owned_matches:
                access_mode = "owned"
            elif loaner_matches:
                access_mode = "works"
            else:
                access_mode = "rental"
            via_works_seat = (access_mode == "works")
            eligible = has_lic
            lock_reason = "" if has_lic else f"Need {req_lic}"

            sample_cid = (
                owned_matches[0]["id"] if owned_matches
                else (loaner_matches[0]["id"] if loaner_matches else (matched_cats[0]["id"] if matched_cats else ""))
            )
            bp, _ = self.get_race_base_purse(sample_cid, "circuit_race")
            is_enduro = ("75" in r.get("format_txt", "") or "enduro" in r.get("title", "").lower())
            if is_enduro:
                bp = round(bp * 1.45)
            est_dur = 45.0 if is_enduro else (25.0 if "25" in r.get("format_txt", "") else 15.0)
            rental_fee = self.get_race_rental_fee(sample_cid, est_dur) if access_mode == "rental" else 0

            cars_display = [c["name"] for c in matched_cats] if matched_cats else [re.split(r"\s+-\s+", x)[0] for x in raw_cars]
            out_races.append({
                "event_id": r.get("event_id", ""),
                "title": r.get("title", "Daily Race"),
                "category": r.get("category", "Daily Race"),
                "track": r.get("track", ""),
                "car_class": r.get("car_class", ""),
                "format_txt": r.get("format_txt", ""),
                "pitstops": r.get("pitstops", ""),
                "sr_req": r.get("sr_req", "Open to all"),
                "next_times": r.get("next_times", []),
                "cars": cars_display[:5],
                "cars_count": len(cars_display),
                "owned_match": [c["name"] for c in owned_matches][:2],
                "loaner_match": [c["name"] for c in loaner_matches][:2],
                "access_mode": access_mode,
                "rental_fee": rental_fee,
                "via_works_seat": via_works_seat,
                "works_team": sp_act["name"] if (via_works_seat and sp_act) else "",
                "driver_split_pct": sp_split_pct if via_works_seat else 100,
                "req_license": req_lic,
                "has_license": has_lic,
                "has_car": access_mode in ("owned", "works"),
                "eligible": eligible,
                "lock_reason": lock_reason,
                "win_purse": round(bp * 2.60),
                "podium_purse": round(bp * 1.75),
                "top_half_purse": bp,
                "url": r.get("url", "https://acevo.gg/daily-races"),
            })

        mode_ord = {"owned": 0, "works": 1, "rental": 2}
        out_races.sort(key=lambda x: (0 if x["eligible"] else 1, mode_ord.get(x["access_mode"], 2), x["title"]))
        return {
            "races": out_races,
            "fetching": self.acevo_fetcher.fetching,
            "last_error": self.acevo_fetcher.last_error,
            "updated_ago_min": round((time.time() - self.acevo_fetcher.last_fetch_ts) / 60.0) if self.acevo_fetcher.last_fetch_ts > 0 else None,
        }

    def get_ta_objectives(self, player_coords) -> list[dict]:
        """Lists ALL 11 official Eifel Time Attacks grouped by NO TIME SET -> NEW CAR -> BEAT PB, each sorted by road distance."""
        recs = self.eco.save.get("tt_records", {})
        dist_mult = self.eco.config.get("world_distance_mult", 1.15)
        px, pz = float(player_coords[0]), float(player_coords[2])
        has_pos = math.hypot(px, pz) > 10.0

        owned_cars = self.eco.save.get("owned_cars", [])
        newest_oc = owned_cars[-1] if owned_cars else None
        veh = self.eco.get_active_vehicle_info()
        focus_cid = newest_oc["car_id"] if newest_oc else (veh["car_id"] if veh else "")
        focus_cname = CAR_BY_ID.get(focus_cid, {}).get("name", veh["name"] if veh else "Your Car")
        active_cid = (veh.get("car_id") or "") if veh else focus_cid
        active_cname = CAR_BY_ID.get(active_cid, {}).get("name", (veh.get("name") if veh else "") or focus_cname)

        # Map each stage (and stage+car) to its best recorded medal from event_history for medal-colored PB display
        medal_rank = {"PLATINUM": 4, "GOLD": 3, "SILVER": 2, "BRONZE": 1}
        stage_best_medal = {}
        stage_car_medal = {}
        for h in self.eco.save.get("event_history", []):
            if h.get("kind") != "time_attack":
                continue
            htid = h.get("tt_id") or ""
            if not htid:
                continue
            m_raw = str(h.get("medal") or h.get("result") or "").upper()
            matched_m = next((k for k in ("PLATINUM", "GOLD", "SILVER", "BRONZE") if k in m_raw), "")
            if matched_m:
                cur_m = stage_best_medal.get(htid, "")
                if medal_rank.get(matched_m, 0) > medal_rank.get(cur_m, 0):
                    stage_best_medal[htid] = matched_m
                h_cid = str(h.get("car_id") or "")
                if h_cid:
                    cm_key = (htid, h_cid)
                    cur_cm = stage_car_medal.get(cm_key, "")
                    if medal_rank.get(matched_m, 0) > medal_rank.get(cur_cm, 0):
                        stage_car_medal[cm_key] = matched_m

        items = []
        for tt in TIME_TRIAL_ROUTES:
            tid = tt["id"]
            if has_pos:
                dkm = ROAD_ROUTER.route_km(px, pz, float(tt["sx"]), float(tt["sz"]), dist_mult)
            else:
                dkm = round(math.hypot(float(tt["sx"]) - 4041.4, float(tt["sz"]) - 4816.3) / 1000.0 * dist_mult, 1)
            route_km = max(1.0, round(ROAD_ROUTER.route_km(float(tt["sx"]), float(tt["sz"]), float(tt["ex"]), float(tt["ez"]), dist_mult), 1))

            stage_pbs = []
            by_car = {}
            car_pb = None
            for k, v in recs.items():
                if not isinstance(v, (int, float)) or v <= 0:
                    continue
                if k == tid or k.startswith(f"{tid}:"):
                    fv = float(v)
                    stage_pbs.append((k, fv))
                    if k.startswith(f"{tid}:"):
                        cid_rec = k.split(":", 1)[1]
                        if cid_rec and (cid_rec not in by_car or fv < by_car[cid_rec]):
                            by_car[cid_rec] = fv
                    if focus_cid and k == f"{tid}:{focus_cid}":
                        car_pb = fv
            best_any = min((v for _, v in stage_pbs), default=None)
            pb_str = f"{int(best_any // 60)}:{best_any % 60:05.2f}" if best_any else "No time"

            recorded_rows = []
            for cid_rec, sec_rec in by_car.items():
                cname_rec = CAR_BY_ID.get(cid_rec, {}).get("name", cid_rec)
                t_str = f"{int(sec_rec // 60)}:{sec_rec % 60:05.2f}"
                is_pb_row = bool(best_any is not None and abs(sec_rec - best_any) < 0.005)
                delta_str = "PB" if is_pb_row else f"+{sec_rec - best_any:.2f}s"
                recorded_rows.append({
                    "car_id": cid_rec,
                    "car_name": cname_rec,
                    "time_sec": round(sec_rec, 3),
                    "time_str": t_str,
                    "delta_str": delta_str,
                    "medal": stage_car_medal.get((tid, cid_rec), ""),
                    "is_current": bool(active_cid and cid_rec == active_cid),
                    "is_unrun": False,
                    "is_pb": is_pb_row,
                })
            recorded_rows.sort(key=lambda r: (r["time_sec"], r["car_name"].lower()))
            car_records = list(recorded_rows)
            if active_cid and active_cid not in by_car:
                car_records.insert(0, {
                    "car_id": active_cid,
                    "car_name": active_cname,
                    "time_sec": None,
                    "time_str": "—",
                    "delta_str": "NO TIME",
                    "medal": "",
                    "is_current": True,
                    "is_unrun": True,
                    "is_pb": False,
                })

            if best_any is None:
                bucket, obj_type, tag, bonus = 0, "unset", "NO TIME SET", 400
                subtitle = f"{tt['start_name']} → {tt['end_name']} ({route_km} km)"
            elif focus_cid and car_pb is None:
                bucket, obj_type, tag, bonus = 1, "new_car", "NEW CAR", 400
                subtitle = f"Set a time in your {focus_cname} ({route_km} km)"
            else:
                bucket, obj_type, tag, bonus = 2, "beat_pb", "BEAT PB", 450
                subtitle = f"Improve your {pb_str} PB · {tt['start_name']} → {tt['end_name']} ({route_km} km)"

            items.append((bucket, round(dkm, 1), {
                "id": f"{obj_type}:{tid}",
                "tt_id": tid,
                "type": obj_type,
                "tag": tag,
                "name": tt["name"],
                "start_name": tt["start_name"],
                "end_name": tt["end_name"],
                "dist_km": round(dkm, 1),
                "route_km": route_km,
                "pb_str": pb_str,
                "pb_medal": stage_best_medal.get(tid, ""),
                "target_car_id": focus_cid if obj_type == "new_car" else "",
                "subtitle": subtitle,
                "bonus": bonus,
                "recorded_count": len(recorded_rows),
                "car_records": car_records,
            }))

        # Strict group order: NO TIME SET (0) -> NEW CAR (1) -> BEAT PB (2), sorted by distance to event within each group!
        items.sort(key=lambda x: (x[0], x[1]))
        return [x[2] for x in items]

    def get_sprint_objectives(self, player_coords) -> list[dict]:
        """Lists all 6 official Eifel Sprint Races sorted by distance, with objective bonuses & best finish badges (just like Time Attack!)."""
        s_recs = self.eco.save.get("sprint_records", {})
        dist_mult = self.eco.config.get("world_distance_mult", 1.15)
        px, pz = float(player_coords[0]), float(player_coords[2])
        has_pos = math.hypot(px, pz) > 10.0

        owned_cars = self.eco.save.get("owned_cars", [])
        newest_oc = owned_cars[-1] if owned_cars else None
        veh = self.eco.get_active_vehicle_info()
        focus_cid = newest_oc["car_id"] if newest_oc else (veh["car_id"] if veh else "")
        focus_cname = CAR_BY_ID.get(focus_cid, {}).get("name", veh["name"] if veh else "Your Car")
        active_cid = (veh.get("car_id") or "") if veh else focus_cid
        active_cname = CAR_BY_ID.get(active_cid, {}).get("name", (veh.get("name") if veh else "") or focus_cname)

        tier_rank = {"win": 4, "podium": 3, "top_half": 2, "finish": 1}
        tier_label = {"win": "WIN (P1)", "podium": "PODIUM", "top_half": "TOP HALF", "finish": "FINISHED"}

        out = []
        for sr in EIFEL_SPRINT_ROUTES:
            sid = sr["id"]
            if has_pos:
                dkm = ROAD_ROUTER.route_km(px, pz, float(sr["sx"]), float(sr["sz"]), dist_mult)
            else:
                dkm = round(math.hypot(float(sr["sx"]) - 4041.4, float(sr["sz"]) - 4816.3) / 1000.0 * dist_mult, 1)
            route_km = max(1.0, round(ROAD_ROUTER.route_km(float(sr["sx"]), float(sr["sz"]), float(sr["ex"]), float(sr["ez"]), dist_mult), 1))

            best_tier = ""
            car_tier = ""
            by_car = {}
            for k, v in s_recs.items():
                if not isinstance(v, str) or v not in tier_rank:
                    continue
                if k == sid or k.startswith(f"{sid}:"):
                    if tier_rank[v] > tier_rank.get(best_tier, 0):
                        best_tier = v
                    if k.startswith(f"{sid}:"):
                        cid_rec = k.split(":", 1)[1]
                        if cid_rec and tier_rank[v] > tier_rank.get(by_car.get(cid_rec, ""), 0):
                            by_car[cid_rec] = v
                    if focus_cid and k == f"{sid}:{focus_cid}":
                        car_tier = v

            recorded_rows = []
            for cid_rec, t_val in by_car.items():
                cname_rec = CAR_BY_ID.get(cid_rec, {}).get("name", cid_rec)
                recorded_rows.append({
                    "car_id": cid_rec,
                    "car_name": cname_rec,
                    "tier": t_val,
                    "tier_label": tier_label.get(t_val, t_val.upper()),
                    "is_current": bool(active_cid and cid_rec == active_cid),
                    "is_unrun": False,
                    "is_best": bool(best_tier and t_val == best_tier),
                })
            recorded_rows.sort(key=lambda r: (-tier_rank.get(r["tier"], 0), r["car_name"].lower()))
            car_records = list(recorded_rows)
            if active_cid and active_cid not in by_car:
                car_records.insert(0, {
                    "car_id": active_cid,
                    "car_name": active_cname,
                    "tier": "",
                    "tier_label": "NO TIME",
                    "is_current": True,
                    "is_unrun": True,
                    "is_best": False,
                })

            if not best_tier:
                obj_type, tag, bonus = "unset", "NO FINISH YET", 450
                subtitle = f"Race from {sr['start_name']} → {sr['end_name']} ({route_km} km)"
            elif best_tier != "win":
                obj_type, tag, bonus = "beat_pb", "WIN TARGET", 450
                subtitle = f"Claim P1 Win from {sr['start_name']} → {sr['end_name']} ({route_km} km)"
            elif focus_cid and not car_tier:
                obj_type, tag, bonus = "new_car", "NEW CAR", 400
                subtitle = f"Enter this sprint in your {focus_cname} ({route_km} km)"
            else:
                obj_type, tag, bonus = "beat_pb", "DEFEND WIN", 300
                subtitle = f"Defend your P1 title ({sr['start_name']} → {sr['end_name']} · {route_km} km)"

            out.append({
                "id": f"sprint:{sid}",
                "sr_id": sid,
                "type": obj_type,
                "tag": tag,
                "name": sr["name"],
                "start_name": sr["start_name"],
                "end_name": sr["end_name"],
                "dist_km": round(dkm, 1),
                "route_km": route_km,
                "best_tier": best_tier,
                "best_label": tier_label.get(best_tier, "No finish"),
                "subtitle": subtitle,
                "bonus": bonus,
                "recorded_count": len(recorded_rows),
                "car_records": car_records,
            })

        out.sort(key=lambda o: o["dist_km"])
        return out

    def claim_race_result(self, tier: str, kind_override: str = None) -> tuple[bool, str]:
        """Claims a 3-tier race/sprint payout ONLY when AC EVO genuinely detected a completed race (anti-cheat)."""
        tier = (tier or "top_half").lower()
        tier_map = {
            "win":      ("WIN (P1)",       2.60, 320, 1.0),
            "podium":   ("PODIUM (P2–P3)", 1.75, 220, 1.0),
            "top_half": ("TOP HALF",       1.00, 140, 0.5),
            "finish":   ("FINISHED",       0.35,  70, 0.0),
        }
        if tier not in tier_map:
            return False, "Invalid finish tier."
        lbl, mult, base_xp, sp_frac = tier_map[tier]

        src = self.eco.pending_race_claim
        if not src or src.get("kind") not in ("circuit_race", "sprint"):
            return False, "Complete a Circuit Race or Eifel Sprint in AC EVO first — manual claiming is disabled."

        kind = src["kind"]
        sr_id = str(src.get("sr_id") or "")
        ev_name = src.get("name") or ("Eifel Sprint" if kind == "sprint" else "Circuit Race")
        car_id = src.get("car_id") or ""
        car_name = src.get("car_name") or "Active Car"
        race_dmg = float(src.get("race_damage", 0.0))

        # Eifel Sprint Objective bonus & best-result tracking (parallel to Time Attack objectives)
        sprint_obj_bonus = 0
        if kind == "sprint" and sr_id:
            s_recs = self.eco.save.setdefault("sprint_records", {})
            trank = {"win": 4, "podium": 3, "top_half": 2, "finish": 1}
            prev_any = ""
            for k, v in s_recs.items():
                if isinstance(v, str) and v in trank and (k == sr_id or k.startswith(f"{sr_id}:")):
                    if trank[v] > trank.get(prev_any, 0):
                        prev_any = v
            car_k = f"{sr_id}:{car_id}" if car_id else sr_id
            prev_car = s_recs.get(car_k, "")
            if not prev_any:
                sprint_obj_bonus = 450
            elif prev_any != "win" and tier == "win":
                sprint_obj_bonus = 450
            elif car_id and not prev_car:
                sprint_obj_bonus = 400
            if trank.get(tier, 0) > trank.get(prev_car, 0):
                s_recs[car_k] = tier
            if trank.get(tier, 0) > trank.get(s_recs.get(sr_id, ""), 0):
                s_recs[sr_id] = tier

        base_purse, cls_lbl = self.get_race_base_purse(car_id, kind)
        raw_purse = round(base_purse * mult)

        # Apply active dynamic sponsor perks & Arrive & Drive rental deduction (if racing an unowned non-Works car!)
        owned_ids = {oc["car_id"] for oc in self.eco.save.get("owned_cars", [])}
        sp = self.eco.get_active_sponsor_spec()
        used_loaner = bool(sp and car_id and car_id not in owned_ids and car_id in (sp.get("loaner_cars") or []))
        used_rental = bool(kind == "circuit_race" and car_id and car_id not in owned_ids and not used_loaner)
        rent_fee = self.get_race_rental_fee(car_id, float(src.get("duration_min", 15.0))) if used_rental else 0

        split_mult = float(sp["perks"].get("driver_split", 1.0)) if used_loaner else 1.0
        purse = round(raw_purse * split_mult)
        clean_bonus = round(purse * 0.25) if (race_dmg < 0.05 and tier != "finish") else 0

        sponsor_bonus = 0
        if sp:
            p = sp["perks"]
            sponsor_bonus += int(p.get("retainer", 0))
            if tier == "win":
                sponsor_bonus += int(p.get("win_bonus", 0)) or int(p.get("podium_bonus", 0))
            elif tier == "podium":
                sponsor_bonus += int(p.get("podium_bonus", 0))
            elif tier == "top_half":
                sponsor_bonus += round(int(p.get("podium_bonus", 0)) * 0.35)

        total_payout = purse + clean_bonus + sponsor_bonus + sprint_obj_bonus
        xp_gain = round(base_xp * (0.65 if kind == "circuit_race" else 0.48)) + (25 if clean_bonus > 0 else 0) + (30 if sprint_obj_bonus > 0 else 0)

        if tier == "win":
            self.eco.save["wins"] = self.eco.save.get("wins", 0) + 1
        if tier in ("win", "podium"):
            self.eco.save["podiums"] = self.eco.save.get("podiums", 0) + 1

        net_gross = total_payout - rent_fee
        if rent_fee > 0:
            self.eco.session_costs["rentals"] = round(self.eco.session_costs.get("rentals", 0.0) + rent_fee, 2)
        if net_gross >= 0:
            net_pay, loan_paid = self.eco.credit_earnings(net_gross, reason="Sprint purse" if kind == "sprint" else "Race purse")
        else:
            self.eco.save["balance"] = round(self.eco.save["balance"] + net_gross, 2)
            self.eco.record_tx(net_gross, "Race rental", "rentals")
            net_pay, loan_paid = round(net_gross, 2), 0.0
        if car_id:
            self.eco.touch_car_collection(car_id, race_done=True)
        self.eco.save["stats"]["daily_races"] = self.eco.save["stats"].get("daily_races", 0) + 1
        if race_dmg < 0.05 and tier in ("win", "podium", "top_half"):
            self.eco.save["stats"]["clean_good_races"] = int(self.eco.save["stats"].get("clean_good_races", 0)) + 1
        self.eco.pending_race_claim = None
        if self.eco.active_event and self.eco.active_event.get("kind") in ("circuit_race", "sprint"):
            self.eco.active_event = None
        self.eco.save["active_daily_race"] = None
        self.eco.grant_xp(xp_gain)
        self.eco.record_sponsor_event("race", tier=tier)
        self.eco.refresh_sponsor_offers(notify_new=True)

        split_note = f" · Works {int(round(split_mult*100))}%" if used_loaner else ""
        rent_note = f" · -{rent_fee:,}€ Rent" if rent_fee > 0 else ""
        sp_note = f" · +{sponsor_bonus}€ Sponsor" if sponsor_bonus > 0 else ""
        obj_note = f" · +{sprint_obj_bonus}€ Obj" if sprint_obj_bonus > 0 else ""
        hist = self.eco.save.setdefault("event_history", [])
        hist.insert(0, {
            "ts": time.time(),
            "kind": kind,
            "sr_id": sr_id,
            "track": src.get("track") or ("Eifel Sprint" if kind == "sprint" else ev_name),
            "name": ev_name,
            "car": car_name,
            "result": lbl,
            "detail": f"{cls_lbl}" + (" · Clean" if clean_bonus > 0 else "") + obj_note + split_note + rent_note,
            "payout": round(net_pay),
            "xp": xp_gain,
        })
        self.eco.save["event_history"] = hist[:20]

        loan_str = f" (-{loan_paid:,.0f}€ Loan)" if loan_paid > 0 else ""
        clean_str = f" +{clean_bonus}€ Clean" if clean_bonus > 0 else ""
        sign_p = "+" if net_pay >= 0 else ""
        msg = f"{ev_name.upper()} [{lbl}]: {sign_p}{net_pay:,.0f} EUR{clean_str}{obj_note}{sp_note}{rent_note}{loan_str} & +{xp_gain} XP!"
        ev_lines = [{"label": f"{lbl} Purse ({cls_lbl})", "amount": f"+{purse:,.0f} €", "pos": True}]
        if clean_bonus > 0:
            ev_lines.append({"label": "Clean Event Bonus (+25%)", "amount": f"+{clean_bonus:,.0f} €", "pos": True})
        if sprint_obj_bonus > 0:
            ev_lines.append({"label": "Sprint Objective Bonus", "amount": f"+{sprint_obj_bonus:,.0f} €", "pos": True})
        if sponsor_bonus > 0:
            ev_lines.append({"label": f"Sponsor Bonus ({sp['name'] if sp else 'Sponsor'})", "amount": f"+{sponsor_bonus:,.0f} €", "pos": True})
        if rent_fee > 0:
            ev_lines.append({"label": "Arrive & Drive Rental", "amount": f"-{rent_fee:,.0f} €", "pos": False})
        def_rep = round(float(getattr(self.eco, "_deferred_event_repair", 0.0) or 0.0), 2)
        if def_rep > 0.5:
            ev_lines.append({"label": "Event Damage Repair", "amount": f"-{def_rep:,.0f} €", "pos": False})
            self.eco._deferred_event_repair = None
        def_fuel = round(float(getattr(self.eco, "_deferred_event_fuel", 0.0) or 0.0), 2)
        if def_fuel > 0.5:
            ev_lines.append({"label": "Event Fuel", "amount": f"-{def_fuel:,.0f} €", "pos": False})
            self.eco._deferred_event_fuel = None
        if loan_paid > 0:
            ev_lines.append({"label": "Bank Loan Auto-Pay (25%)", "amount": f"-{loan_paid:,.0f} €", "pos": False})
        self.eco.pending_event_receipt = {
            "ts": time.time(),
            "title": f"EVENT RECEIPT · {lbl}",
            "subtitle": f"{ev_name} · {car_name}",
            "lines": ev_lines,
            "net_total": round(net_pay - def_rep - def_fuel, 2),
            "xp": xp_gain,
            "kind": kind,
        }
        self.eco.add_log(msg)
        self.eco.persist(immediate=True)
        return True, msg

    def score_time_attack_run(self, ev: dict) -> dict:
        """Automatic Time Attack scorer: compares finish time to AC EVO's real online WR + Top-6 leaderboard (or offline PB/duration fallback)."""
        ev_id = str(ev.get("event_id") or "ta")
        tt_id = str(ev.get("tt_id") or "")
        stage_name = ev.get("name") or f"Time Attack #{ev_id}"
        finish_sec = max(5.0, float(ev.get("finish_sec", 0.0)))
        was_pb_game = bool(ev.get("was_pb", False))
        lb_refs = ev.get("lb_refs") or {}
        lb_entries = int(ev.get("lb_entries", 0))
        car_id = ev.get("car_id") or "unknown"
        car_name = ev.get("car_name") or "Active Car"
        race_dmg = float(ev.get("race_damage", 0.0))

        recs = self.eco.save.setdefault("tt_records", {})
        rec_key = f"{tt_id}:{car_id}" if tt_id else f"ta_{ev_id}:{car_id}"
        prev_pb = recs.get(rec_key)
        prev_stage_any = min(
            (float(v) for k, v in recs.items() if tt_id and (k == tt_id or k.startswith(f"{tt_id}:")) and isinstance(v, (int, float)) and v > 0),
            default=None
        )
        is_pb = was_pb_game or (prev_pb is None) or (finish_sec < float(prev_pb))

        # Check if this run fulfills an active Time Attack Objective!
        obj_bonus = 0
        obj_note = ""
        if tt_id:
            if prev_stage_any is None:
                obj_bonus, obj_note = 400, "Objective: First Stage Time"
            elif prev_pb is None:
                obj_bonus, obj_note = 400, f"Objective: New Car ({car_name})"
            elif finish_sec < prev_stage_any:
                obj_bonus, obj_note = 450, "Objective: Beat Stage PB"

        if prev_pb is None or finish_sec < float(prev_pb):
            recs[rec_key] = round(finish_sec, 3)

        # Online leaderboard mode when AC EVO logged ref times (e.g., ref 1 = real WR for this exact car & stage!)
        ref_secs = sorted(float(v["sec"]) for v in lb_refs.values() if float(v.get("sec", 0)) > 5.0)
        wr_sec = ref_secs[0] if ref_secs else None
        rank_est = None
        pct_of_wr = None

        MEDAL_RANK = {"CLEAN RUN": 1, "BRONZE": 2, "SILVER": 3, "SILVER (PB)": 3, "GOLD": 4, "GOLD (PB)": 4, "PLATINUM": 5}
        MEDAL_PAY = {"PLATINUM": (2400, 300), "GOLD": (1700, 230), "SILVER": (1100, 165), "BRONZE": (650, 110), "CLEAN RUN": (350, 75)}
        medal_store = self.eco.save.setdefault("tt_medals", {})
        prev_best_medal = str(medal_store.get(rec_key) or "").upper()
        # Recover previous best medal from history if tt_medals wasn't populated yet
        if not prev_best_medal and prev_pb is not None:
            for h_it in self.eco.save.get("event_history", []):
                if h_it.get("kind") == "time_attack" and str(h_it.get("tt_id") or "") == tt_id and str(h_it.get("car_id") or "") == car_id:
                    hm = str(h_it.get("medal") or "").upper()
                    if MEDAL_RANK.get(hm, 0) > MEDAL_RANK.get(prev_best_medal, 0):
                        prev_best_medal = hm

        if wr_sec:
            pct_of_wr = round((finish_sec / wr_sec) * 100.0, 1)
            beat_top = sum(1 for s in ref_secs if finish_sec <= s + 0.05)
            rank_est = (len(ref_secs) - beat_top + 1) if beat_top > 0 else None
            dur_mult = max(0.75, min(2.2, wr_sec / 120.0))
            if pct_of_wr <= 104.5 or (rank_est == 1):
                medal, base_p, xp_b = "PLATINUM", 2400, 300
            elif pct_of_wr <= 111.0 or (rank_est is not None and rank_est <= 6 and lb_entries >= 8):
                medal, base_p, xp_b = "GOLD", 1700, 230
            elif pct_of_wr <= 118.0:
                medal, base_p, xp_b = "SILVER", 1100, 165
            elif pct_of_wr <= 128.0:
                medal, base_p, xp_b = "BRONZE", 650, 110
            else:
                medal, base_p, xp_b = "CLEAN RUN", 350, 75
            mode_used = "online_wr"
        else:
            dur_mult = max(0.75, min(2.2, finish_sec / 120.0))
            if prev_pb is not None and finish_sec < float(prev_pb):
                if MEDAL_RANK.get(prev_best_medal, 0) >= MEDAL_RANK["GOLD"]:
                    medal, base_p, xp_b = "GOLD (PB)", 1700, 230
                else:
                    medal, base_p, xp_b = "SILVER (PB)", 1100, 165
            else:
                medal, base_p, xp_b = "BRONZE", 700, 115
            mode_used = "offline_pb"

        # Monotonicity guard: NEVER downgrade a medal when matching or beating your previous PB on the same stage & car!
        if prev_pb is not None and finish_sec <= float(prev_pb) + 0.01 and MEDAL_RANK.get(prev_best_medal, 0) > MEDAL_RANK.get(medal.upper(), 0):
            medal = prev_best_medal.replace(" (PB)", "")
            base_p, xp_b = MEDAL_PAY.get(medal, (base_p, xp_b))
        if MEDAL_RANK.get(medal.upper(), 0) > MEDAL_RANK.get(prev_best_medal, 0):
            medal_store[rec_key] = medal.replace(" (PB)", "")

        # 4-part TA prize: Medal Prize (stage-scaled) + Clean Run Bonus (+15%) + Objective/PB Bonus + Sponsor Bonus
        raw_prize = round(base_p * dur_mult)
        is_clean_ta = (race_dmg < 0.03)
        clean_ta_bonus = round(raw_prize * 0.15) if is_clean_ta else 0
        pb_obj_bonus = obj_bonus if obj_bonus > 0 else (200 if is_pb else 0)
        sp_act = self.eco.get_active_sponsor_spec()
        sp_ta_bonus = round(raw_prize * float(sp_act["perks"].get("ta_ring_bonus", 0.0))) if sp_act else 0
        total_prize = raw_prize + clean_ta_bonus + pb_obj_bonus + sp_ta_bonus
        xp_gain = round(xp_b * 0.50 * max(0.8, min(1.8, dur_mult))) + (25 if (is_pb or obj_bonus > 0) else 0) + (15 if is_clean_ta else 0)

        # Track real Time Attack medal stats for 5-tier License Merit & Sponsor Scouting
        st_d = self.eco.save["stats"]
        m_up = medal.upper()
        if any(k in m_up for k in ("PLATINUM", "GOLD", "SILVER", "BRONZE")):
            st_d["ta_medals"] = int(st_d.get("ta_medals", 0)) + 1
            if is_clean_ta:
                st_d["clean_ta"] = int(st_d.get("clean_ta", 0)) + 1
        if any(k in m_up for k in ("PLATINUM", "GOLD", "SILVER")):
            if is_clean_ta:
                st_d["ta_silvers"] = int(st_d.get("ta_silvers", 0)) + 1
        if "GOLD" in m_up or "PLATINUM" in m_up:
            st_d["ta_golds"] = int(st_d.get("ta_golds", 0)) + 1
        if "PLATINUM" in m_up:
            st_d["ta_platinums"] = int(st_d.get("ta_platinums", 0)) + 1

        net_pay, loan_paid = self.eco.credit_earnings(total_prize, reason="Time Attack")
        if car_id:
            self.eco.touch_car_collection(
                car_id,
                ta_medal=any(k in m_up for k in ("PLATINUM", "GOLD", "SILVER", "BRONZE")),
            )
        self.eco.grant_xp(xp_gain)
        self.eco.record_sponsor_event("time_attack")
        self.eco.refresh_sponsor_offers(notify_new=True)

        fin_str = f"{int(finish_sec // 60)}:{finish_sec % 60:05.2f}"
        wr_str = f"{int(wr_sec // 60)}:{wr_sec % 60:05.2f}" if wr_sec else "—"
        rank_txt = f"P{rank_est}/{lb_entries}" if (rank_est and lb_entries) else (f"{pct_of_wr:.1f}% WR" if pct_of_wr else "Offline")

        result_rec = {
            "ts": time.time(),
            "kind": "time_attack",
            "event_id": ev_id,
            "tt_id": tt_id,
            "name": stage_name,
            "car": car_name,
            "car_id": car_id,
            "time_sec": finish_sec,
            "time_str": fin_str,
            "wr_str": wr_str,
            "pct_of_wr": pct_of_wr,
            "rank_txt": rank_txt,
            "lb_entries": lb_entries,
            "medal": medal,
            "mode": mode_used,
            "dur_mult": round(dur_mult, 2),
            "is_pb": is_pb,
            "clean": race_dmg < 0.03,
            "obj_bonus": obj_bonus,
            "obj_note": obj_note,
            "gross_paid": total_prize,
            "payout": round(net_pay),
            "xp": xp_gain,
            "result": f"{medal} ({fin_str})",
            "detail": f"{rank_txt}" + (" · NEW PB!" if is_pb else "") + (f" · +{obj_bonus}€ Obj" if obj_bonus else ""),
        }
        self.eco.last_ta_result = result_rec
        hist = self.eco.save.setdefault("event_history", [])
        hist.insert(0, result_rec)
        self.eco.save["event_history"] = hist[:20]

        pb_tag = " · NEW PB!" if is_pb else ""
        obj_tag = f" · +{obj_bonus}€ Obj" if obj_bonus else ""
        wr_tag = f" ({pct_of_wr:.1f}% of {wr_str} WR)" if wr_sec else ""
        loan_str = f" (-{loan_paid:.0f}€ Loan)" if loan_paid > 0 else ""
        ta_lines = [{"label": f"{medal} Prize ({fin_str})", "amount": f"+{raw_prize:,.0f} €", "pos": True}]
        if clean_ta_bonus > 0:
            ta_lines.append({"label": "Clean Run Bonus (+15%)", "amount": f"+{clean_ta_bonus:,.0f} €", "pos": True})
        if pb_obj_bonus > 0:
            ta_lines.append({"label": obj_note or "New PB Bonus", "amount": f"+{pb_obj_bonus:,.0f} €", "pos": True})
        if sp_ta_bonus > 0:
            ta_lines.append({"label": f"Sponsor Bonus ({sp_act['name'] if sp_act else 'Sponsor'})", "amount": f"+{sp_ta_bonus:,.0f} €", "pos": True})
        def_rep_ta = round(float(getattr(self.eco, "_deferred_event_repair", 0.0) or 0.0), 2)
        if def_rep_ta > 0.5:
            ta_lines.append({"label": "Event Damage Repair", "amount": f"-{def_rep_ta:,.0f} €", "pos": False})
            self.eco._deferred_event_repair = None
        def_fuel_ta = round(float(getattr(self.eco, "_deferred_event_fuel", 0.0) or 0.0), 2)
        if def_fuel_ta > 0.5:
            ta_lines.append({"label": "Event Fuel", "amount": f"-{def_fuel_ta:,.0f} €", "pos": False})
            self.eco._deferred_event_fuel = None
        if loan_paid > 0:
            ta_lines.append({"label": "Bank Loan Auto-Pay (25%)", "amount": f"-{loan_paid:,.0f} €", "pos": False})
        self.eco.pending_event_receipt = {
            "ts": time.time(),
            "title": f"EVENT RECEIPT · {medal}",
            "subtitle": f"{stage_name} · {car_name}{wr_tag}",
            "lines": ta_lines,
            "net_total": round(net_pay - def_rep_ta - def_fuel_ta, 2),
            "xp": xp_gain,
            "kind": "time_attack",
        }
        self.eco.add_log(
            f"TIME ATTACK [{medal}] {fin_str}{wr_tag}{pb_tag}{obj_tag}: +{net_pay:,.0f} EUR{loan_str} & +{xp_gain} XP!"
        )
        self.eco.persist(immediate=True)
        return result_rec
