import copy
import difflib
import json
import math
import os
import random
import re
import shutil
import time
import unicodedata

from catalog_data import (
    ACHIEVEMENTS_CATALOG, CAR_BY_ID, CAR_CATALOG, CARGO_RANK,
    DEFAULT_GARAGES, DEFAULT_ZONES, EIFEL_SPRINT_ROUTES, LEVEL_MILESTONES,
    LICENSE_CATALOG, LICENSE_ORDER, RANK_TO_CARGO, SPEED_CAMERA_SPOTS,
    SPONSOR_BY_ID, SPONSOR_CATALOG, TIME_TRIAL_ROUTES, TRIM_LEVELS, TUTORIAL_TIPS,
    reload_catalog_overrides,
)
from paths import GITHUB_REPO, bundle_path, data_path
from telemetry import TelemetryState

CONFIG_FILE = data_path("config.json")
SAVE_FILE = data_path("career_save.json")
BACKUPS_DIR = data_path("backups")
NUM_SAVE_SLOTS = 3
LOCATIONS_FILE = bundle_path("eifel_locations.json")
SPEED_LIMITS_FILE = bundle_path("eifel_speed_limits.json")
CAR_VARIANTS_FILE = bundle_path("eifel_car_variants.json")
BALANCE_FILE = bundle_path("balance.json")

DEFAULT_BALANCE = {
    "starting_balance": 18000.0,
    "fuel_price_per_liter": 1.85,
    "tow_fee": 200.0,
    "emergency_sleep_tow_fee": 600.0,
    "hunger_drain_per_min": 1.5,
    "fatigue_drain_per_min": 0.5,
    "test_drive_free_sec": 600.0,
    "flashbacks_per_month": 4,
    "default_country_limit": 100,
    "speed_sign_hold_m": 650.0,
    "offroad_snap_max_m": 22.0,
    "speed_limit_grace_sec": 2.5,
    "speeding_tolerance_kmh": 5.0,
    "radar_detect_m": 100.0,
    "radar_trigger_m": 22.0,
    "active_cameras_per_session": 2,
    "camera_cooldown_sec": 45.0,
    "comfort_drop_mult": 1.6,
    "dispute_cooldown_min": 60.0,
    # Insurance & Repairs
    "ins_policy_km": 300.0,
    "vollkasko_deductible": 300.0,
    "service_interval_km": 300.0,
    "repair_cost_mult": 1.0,
    "oil_service_cost_mult": 1.0,
    "owned_garage_repair_disc": 0.25,
    # Jobs, Unlocks & G-Force Limits
    "urgent_min_level": 3,
    "urgent_min_rating": 4.0,
    "taxi_min_level": 2,
    "taxi_min_cargo": 10,
    "vip_min_car_price": 65000.0,
    "premium_min_rating": 4.5,
    "stop_hold_seconds": 5.0,
    "g_limit_strict_taxi": 0.50,
    "g_limit_fragile_cargo": 0.60,
    "g_limit_regular_taxi": 0.70,
    "g_target_daredevil_street": 0.55,
    "g_target_daredevil_ring": 0.72,
    "job_payout_mult": 1.0,
    "xp_gain_mult": 1.0,
    "shift_streak_step_pct": 5,
    "shift_streak_max_pct": 25,
    # Loans & Venues
    "loan_auto_repay_pct": 25.0,
    "price_espresso": 6.0,
    "price_energy_drink": 8.0,
    "price_snack": 12.0,
    "price_meal": 35.0,
    "price_hotel_nap": 45.0,
    "price_hotel_room": 120.0,
    "price_hotel_suite": 280.0,
}


def _point_in_polygon(x: float, z: float, poly: list) -> bool:
    """Ray-casting point-in-polygon check for [[x, z], ...] town/speed zones."""
    n = len(poly)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, zi = float(poly[i][0]), float(poly[i][1])
        xj, zj = float(poly[j][0]), float(poly[j][1])
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / ((zj - zi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


from eifel_world import (
    ACEvoPaintshopWatcher, BTG_BRIDGE_XZ, BTG_GANTRY_XZ, BTG_GATE_XZ, EifelRoadRouter,
    ROAD_GRAPH_FILE, ROAD_ROUTER, btg_at_gantry, btg_crossed_bridge, is_eifel_freeroam_track
)

try:
    with open(CAR_VARIANTS_FILE, "r", encoding="utf-8") as _vf:
        CAR_VARIANTS = json.load(_vf)
except Exception:
    CAR_VARIANTS = {}

KS_ID_TO_CAR_ID = {
    v.get("ks_id", "").lower(): cid
    for cid, v in CAR_VARIANTS.items()
    if v.get("ks_id")
}


def get_car_variants(car_id: str) -> list:
    """Returns real AC EVO 0.10 in-game variants and trims for a catalog car."""
    ent = CAR_VARIANTS.get(car_id)
    if ent and ent.get("variants"):
        return ent["variants"]
    return [{"name": "Standard", "mult": 1.0, "trims": [{"name": "Standard", "mult": 1.0}]}]


def pick_random_variant_trim(car_id: str) -> tuple[str, str]:
    """Randomly picks a valid in-game AC EVO (Variant, Trim) pair for client-car missions or used deals."""
    vlist = get_car_variants(car_id)
    v = random.choice(vlist)
    trims = v.get("trims") or [{"name": "Standard", "mult": 1.0}]
    t = random.choice(trims)
    return v["name"], t["name"]


def format_variant_trim(variant: str, trim: str) -> str:
    v = (variant or "Standard").strip()
    t = (trim or "Standard").strip()
    if v.lower() == t.lower():
        return v
    return f"{v} · {t}"

DEFAULT_CONFIG = {
    "shm_schema_ver": 2,
    "poll_hz": 15,
    "overlay_alpha": 0.94,
    "window_x": 36,
    "window_y": 84,
    "window_w": 460,
    "window_h": 820,
    "pills_x": None,
    "pills_y": 46,
    "pills_right_gap": 16,
    "pills_align": "right",
    "hud_safe_x": 0,
    "hud_safe_y": 0,
    "sign_right": 190,
    "sign_bottom": 175,
    "gforce_offset_x": 0,
    "gforce_offset_y": 0,
    "circles_offset_x": 0,
    "circles_offset_y": 0,
    "hud_pos_reset_ver": 1,
    "show_hud_stats": False,
    "show_tutorials": True,
    "show_taskbar_icon": False,
    "text_scale": 100,
    "distance_unit": "km",
    "language": "en",
    "world_distance_mult": 1.15,
    "auto_close_with_game": False,
    "update_repo": GITHUB_REPO,
    "ace_logs_dir": "",
    "input_phone_toggle": {"type": "key", "code": 9, "label": "TAB"},
    "input_hud_toggle": None,
    "wheel_toggle_btn": -1,
    "wheel_mini_btn": -1,
    "wheel_pin_btn": -1,
    "shm_physics": "Local\\acevo_pmf_physics",
    "shm_graphics": "Local\\acevo_pmf_graphics",
    "shm_static": "Local\\acevo_pmf_static",
    "offsets": {
        "physics_packet_id": 0,
        "physics_fuel": 12,
        "physics_speed_kmh": 28,
        "physics_acc_g": 44,
        "physics_car_damage": 224,
        "physics_tyre_contact_point": 420,
        "graphics_packet_id": 0,
        "graphics_status": 4,
        "graphics_tyre_compound": 256,
        "graphics_car_model": 3086,
        "static_session_name": 36,
        "static_track": 136,
        "static_max_fuel": 324
    }
}


def load_json(path: str, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path: str, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def format_mmss(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    return f"{sec // 60:02d}:{sec % 60:02d}"


_PRESET_ACRONYMS = {
    "gti": "GTI", "gt3": "GT3", "gt4": "GT4", "gt2": "GT2", "gt": "GT", "rs": "RS",
    "amg": "AMG", "bmw": "BMW", "vw": "VW", "oem": "OEM", "cs": "CS", "tcr": "TCR",
    "r": "R", "s": "S", "m2": "M2", "m3": "M3", "m4": "M4", "mk1": "Mk1", "mk2": "Mk2",
    "mk8": "Mk8", "evo": "EVO", "awd": "AWD", "rwd": "RWD", "fwd": "FWD",
}
_BRAND_PREFIX_RE = re.compile(
    r"^(?:ks|vw|volkswagen|bmw|audi|porsche|ferrari|lamborghini|mercedes|amg|alfa|romeo|honda|toyota|mazda|ford|hyundai|alpine|abarth|chevrolet|caterham|lotus|morgan|mini|renault|datsun)\s+",
    re.IGNORECASE,
)


def format_mech_preset(raw: str) -> str:
    """Converts internal AC EVO mechanical preset IDs (e.g. 'preset_gtimk1_mech_1') into clean display names."""
    s = (raw or "").strip()
    if not s:
        return "Factory Default"
    low = s.lower()
    if low in ("default", "factory", "factory default", "standard", "stock"):
        return "Factory Default"
    # Extract trailing spec number if present (e.g. _mech_1 -> #1)
    m_mech = re.search(r"mech[_ ]*(\d+)$", low)
    if m_mech:
        num = int(m_mech.group(1))
        # Check for descriptive trim words before mech_N
        for kw, lbl in (
            ("clubsport", "Clubsport"), ("track", "Track Pack"), ("sport", "Sport"),
            ("race", "Race Spec"), ("cup", "Cup Spec"), ("weissach", "Weissach"),
            ("aero", "Aero Pack"), ("stage2", "Stage 2"), ("stage1", "Stage 1"),
            ("street", "Street"), ("touring", "Touring"),
        ):
            if kw in low:
                return f"{lbl} Spec #{num}"
        return f"Mechanical Spec #{num}"
    # Generic humanizer: strip leading 'preset_' / 'ks_' and model codes, replace underscores with spaces
    cleaned = re.sub(r"^(?:ks_|preset_)+", "", s, flags=re.IGNORECASE)
    tokens = [t for t in re.split(r"[_\-]+", cleaned) if t and t.lower() not in ("preset", "mech", "car", "default")]
    if not tokens:
        return "Factory Default"
    words = []
    for t in tokens:
        tl = t.lower()
        if tl in _PRESET_ACRONYMS:
            words.append(_PRESET_ACRONYMS[tl])
        elif tl.isdigit():
            words.append(f"#{int(tl)}")
        else:
            words.append(t.capitalize())
    return " ".join(words)


def clean_paint_name(raw: str) -> str:
    """Turns raw AC EVO paint strings (e.g. 'Vw Paint Green Lhasa', 'mazda_ext_paint_soul_red_01') into clean names."""
    s = (raw or "").strip()
    if not s:
        return "Factory Solid"
    s = re.sub(r"[_\-]+", " ", s)
    s = re.sub(r"\b(?:ext|exterior|mat|car|body)\b", "", s, flags=re.IGNORECASE)
    s = _BRAND_PREFIX_RE.sub("", s).strip()
    s = re.sub(r"^paint\s+", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"\s+\d{1,3}$", "", s).strip()
    s = re.sub(r"\s+", " ", s)
    return s.title() if s == s.lower() else (s or "Factory Solid")


def compute_level_from_xp(xp: int):
    """Slow-burn Level 1 to 20 progression: 500 + (lvl - 1) * 350 XP per level (Lv4=2.55k, Lv8=9.85k, Lv12=22.75k, Lv20=65.35k)."""
    lvl = 1
    rem = max(0, int(xp or 0))
    while lvl < 20:
        req = 500 + (lvl - 1) * 350
        if rem >= req:
            rem -= req
            lvl += 1
        else:
            return lvl, rem, req
    return 20, rem, 0


def xp_required_for_level(target_lvl: int) -> int:
    total = 0
    for lv in range(1, max(1, min(20, int(target_lvl)))):
        total += 500 + (lv - 1) * 350
    return total


NON_PAINT_MESH_CATS = ("custom_part", "aero", "rims", "exhaust", "suspension", "brakes", "engine")


def compute_paintshop_diff_items(items_keyed: list, installed_costs: dict | None, removed_custom_count: int = 0) -> tuple[list[tuple[str, float]], float, dict]:
    """Price-difference billing for all customization categories EXCEPT exterior_paint (always full cost).
    Returns (line_items, net_total, updated_installed_costs). Positive net_total = charge; negative = refund.
    """
    updated = {str(k): round(float(v), 2) for k, v in (installed_costs or {}).items() if float(v or 0.0) > 0.0}
    line_items: list[tuple[str, float]] = []
    net_total = 0.0
    for cat_key, val in (items_keyed or []):
        lbl, raw_cost = val
        new_cost = round(float(raw_cost or 0.0), 2)
        if cat_key == "exterior_paint":
            # Re-painting is ALWAYS full cost — never diffed or stored as reusable credit.
            line_items.append((str(lbl), new_cost))
            net_total += new_cost
            continue
        old_cost = round(float(updated.get(cat_key, 0.0)), 2)
        diff = round(new_cost - old_cost, 2)
        if diff > 0:
            tag = f"{lbl} (diff)" if old_cost > 0 else str(lbl)
            line_items.append((tag, diff))
        elif diff < 0:
            line_items.append((f"{lbl} (refund)", diff))
        else:
            line_items.append((f"{lbl} (no diff)", 0.0))
        net_total += diff
        if new_cost > 0:
            updated[cat_key] = new_cost
        else:
            updated.pop(cat_key, None)
    # Refund previously-paid mesh parts if removed below baseline count
    rem_n = max(0, int(removed_custom_count or 0))
    if rem_n > 0:
        for _ in range(rem_n):
            cand_key = next((k for k in NON_PAINT_MESH_CATS if updated.get(k, 0.0) > 0.0), None)
            if not cand_key:
                break
            old_v = round(float(updated.pop(cand_key)), 2)
            nice = cand_key.replace("_", " ").title()
            line_items.append((f"{nice} Removed (refund)", -old_v))
            net_total -= old_v
    return line_items, round(net_total, 2), updated


def match_catalog_car_from_shm(shm_model: str):
    if not shm_model or shm_model == "Not Connected":
        return None
    low = shm_model.strip().lower()
    if low in KS_ID_TO_CAR_ID:
        return CAR_BY_ID.get(KS_ID_TO_CAR_ID[low])
    norm = re.sub(r"[^a-z0-9]", "", low)
    if not norm:
        return None
    for ks_k, cid in KS_ID_TO_CAR_ID.items():
        if re.sub(r"[^a-z0-9]", "", ks_k) == norm:
            return CAR_BY_ID.get(cid)
    # Exact/substring pass
    for c in CAR_CATALOG:
        cid_norm = re.sub(r"[^a-z0-9]", "", c["id"].lower())
        cname_norm = re.sub(r"[^a-z0-9]", "", c["name"].lower())
        if norm in cid_norm or cid_norm in norm or norm in cname_norm or cname_norm in norm:
            return c
    # Token-overlap fallback (handles 'Alfa Romeo 75 Turbo Evoluzione', 'ks_alfa_romeo_75_evoluzione', missing '1.8', evo/evoluzione, etc.)
    def _toks(s: str) -> set[str]:
        s = re.sub(r"^ks[_\s]+", "", s.lower())
        s = s.replace("evoluzione", "evo").replace("competizione", "comp")
        return {t for t in re.split(r"[^a-z0-9]+", s) if t and t not in ("the", "standard", "pack", "edition")}
    q_toks = _toks(low)
    best_c, best_score = None, 0.0
    for c in CAR_CATALOG:
        c_toks = _toks(c["name"]) | _toks(c["id"])
        if not q_toks or not c_toks:
            continue
        inter = len(q_toks & c_toks)
        if inter < 2:
            continue
        score = inter / max(1, len(q_toks))
        # Enforce model number agreement (e.g. '75', '155', '911', 'm3', '296') so 'Alfa Romeo 155' never matches 'Alfa Romeo Junior'
        q_nums = {t for t in q_toks if any(ch.isdigit() for ch in t) and not re.match(r"^\d+\.\d+$", t)}
        c_nums = {t for t in c_toks if any(ch.isdigit() for ch in t)}
        if q_nums and not (q_nums & c_nums):
            continue
        if score > best_score:
            best_score = score
            best_c = c
    return best_c if best_score >= 0.6 else None


class CareerEconomy:
    def __init__(self):
        self.config = load_json(CONFIG_FILE, DEFAULT_CONFIG.copy())
        if self.config.get("shm_schema_ver", 1) < DEFAULT_CONFIG["shm_schema_ver"]:
            # Upgrade legacy AC/ACC placeholder offsets to verified AC EVO 0.10 layout
            self.config["shm_schema_ver"] = DEFAULT_CONFIG["shm_schema_ver"]
            self.config["world_distance_mult"] = DEFAULT_CONFIG["world_distance_mult"]
            self.config["offsets"] = DEFAULT_CONFIG["offsets"].copy()
        for k, v in DEFAULT_CONFIG.items():
            if k != "offsets":
                self.config.setdefault(k, v)
        for k, v in DEFAULT_CONFIG["offsets"].items():
            self.config.setdefault("offsets", {}).setdefault(k, v)
        # Clear any previously auto-scanned bogus graphics_clock offset so clock never reads session elapsed timer
        if self.config["offsets"].get("graphics_clock") != 1628:
            self.config["offsets"]["graphics_clock"] = 1628
        # One-time reset of all HUD/overlay positions to clean defaults (v1: separate G-meter & Feedback Circles layers)
        if int(self.config.get("hud_pos_reset_ver", 0)) < int(DEFAULT_CONFIG["hud_pos_reset_ver"]):
            for pos_k in (
                "window_x", "window_y", "window_w", "window_h",
                "pills_x", "pills_y", "pills_right_gap", "pills_align",
                "hud_safe_x", "hud_safe_y", "sign_right", "sign_bottom",
                "gforce_offset_x", "gforce_offset_y", "circles_offset_x", "circles_offset_y",
            ):
                self.config[pos_k] = DEFAULT_CONFIG[pos_k]
            self.config["hud_pos_reset_ver"] = DEFAULT_CONFIG["hud_pos_reset_ver"]
        save_json(CONFIG_FILE, self.config)

        loc_data = load_json(LOCATIONS_FILE, None)
        if not loc_data:
            loc_data = {"garages": DEFAULT_GARAGES, "zones": DEFAULT_ZONES}
            save_json(LOCATIONS_FILE, loc_data)
        self.garages = loc_data.get("garages", DEFAULT_GARAGES)
        self.zones = loc_data.get("zones", DEFAULT_ZONES)

        bal_data = load_json(BALANCE_FILE, None) or {}
        self.balance = dict(DEFAULT_BALANCE)
        if isinstance(bal_data, dict):
            for k, v in bal_data.items():
                if k in self.balance and isinstance(v, (int, float)):
                    self.balance[k] = v

        spd_data = load_json(SPEED_LIMITS_FILE, None) or {}
        self.default_country_limit = int(spd_data.get("default_country_limit", self.balance.get("default_country_limit", 100)))
        self.town_zones = spd_data.get("town_zones", [])
        self.town_gates = spd_data.get("town_gates", [])
        self.speed_signs = spd_data.get("signs", [])
        self.btg_bridge = spd_data.get("btg_bridge") or {"x": BTG_BRIDGE_XZ[0], "z": BTG_BRIDGE_XZ[1], "r": 32.0}
        self.btg_gantry = spd_data.get("btg_gantry") or {"x": BTG_GANTRY_XZ[0], "z": BTG_GANTRY_XZ[1], "r": 35.0}
        raw_cams = spd_data.get("cameras")
        self.camera_spots = list(raw_cams) if isinstance(raw_cams, list) and len(raw_cams) > 0 else list(SPEED_CAMERA_SPOTS)
        self.current_speed_limit = self.default_country_limit  # 0 = Unlimited (Nordschleife TF / Race)
        self.speed_limit_source = "Country Road"
        self.speed_limit_grace_until = 0.0
        self.speed_limit_changed_ts = 0.0
        self.speed_limit_change_dir = "down"  # "up" (green flash) or "down" (yellow flash)
        self.is_speeding = False
        self._active_sign_limit = None
        self._sign_driven_m = 0.0
        self._last_town_name = ""
        self._last_sign_hit_key = ""
        self._last_gate_hit_key = ""
        self._prev_sign_coords = None
        self._move_heading = None
        self._last_speed_warn_ts = 0.0
        self.flash_alert = {"icon": "", "kind": "warn", "ts": 0.0}

        self.is_awake = False
        self.active_slot = None  # 1..3 when awake; None when Dreaming
        self._last_flush_ts = time.time()
        self._dirty = False
        self._migrate_legacy_save_to_slot1()
        self._prune_old_backups(days=30)
        # Keep an in-memory placeholder career object while Dreaming (never persisted while asleep)
        self.save = {}
        self.reset_new_career(save_to_disk=False)

        self.last_damage = None
        self.last_damage_vec = [0.0, 0.0, 0.0, 0.0, 0.0]
        self._uninsured_notified_uid = ""
        self._ins_low_warn_uid = ""
        self.last_fuel = None
        self._parked_entry_fuel = None
        self.last_shm_car = ""
        self.last_speed = 0.0
        self.last_coords = None
        self._last_valid_coords = None
        self._last_session_key = ""
        self._last_session_name = ""
        self._last_pkt_id = -1
        self._last_garage_ui_ts = 0.0
        self._last_zero_coord_ts = 0.0
        self._last_non_live_ts = 0.0
        self._connected_since = 0.0
        self._last_car_swap_ts = 0.0
        self.last_crash_dispute = None
        self._tf_gate_notice_ts = 0.0
        self._tf_last_auto_lap_ts = 0.0
        self._was_at_tf_gate = False
        self.energy_boost_until = 0.0
        self.current_zone = None
        self.current_garage = None
        self.nearest_poi = ("Touristenfahrten", 0.0)
        self.active_event = None         # Auto-detected live Time Attack, Sprint Race, or Circuit Race
        self.pending_race_claim = None   # Auto-detected finished Sprint/Circuit Race awaiting 3-tier claim
        self.last_ta_result = None       # Most recent auto-scored Time Attack run (for UI + optional offline override)
        self.used_cars = []

        # Live Under-Pill Notification Banner, Survival Alerts & Paintshop Watcher
        self.banner = {"msg": "", "kind": "info", "ts": 0.0}
        self.unpaid_rental_lock = False
        self.last_receipt = None
        self.paintshop_watcher = ACEvoPaintshopWatcher(self.config.get("ace_logs_dir", ""))
        self._hng_warn_tier = 0
        self._ftg_warn_tier = 0
        self.dismissed_park_zone = ""
        self._fuel_notice_zone = ""
        self._home_rest_garage = ""
        self._home_rest_started_g = ""
        self.pending_food_restore = 0.0
        self.pending_energy_restore = 0.0
        self._pending_food_total = 0.0
        self._pending_energy_total = 0.0
        self._pending_zone_id = ""
        self._pending_label = ""
        self._pending_venue = ""
        self._home_start_hunger = 0.0
        self._home_start_fatigue = 0.0
        self.active_recovery = None

        self._dirty = False
        self._last_flush_ts = time.time()
        self.sleep_blackout_ts = 0.0
        # Session state: random Eifel Speed Cameras (Blitzer), Radar HUD, StVO Fines, Tutorials, Session Summary
        n_cams = max(0, min(int(self.bal("active_cameras_per_session")), len(self.camera_spots)))
        self.session_cameras = random.sample(self.camera_spots, n_cams) if n_cams > 0 else []
        self._cam_cooldowns = {}
        self._cam_approached = {}
        self.radar_alert = None
        self.radar_result = None      # {"caught": bool, "limit": int, "ts": float}
        self.pending_payment_ack = None  # {"ts", "title", "items": [{"label", "amount"}], "total", "balance"}
        self.pending_job_receipt = None  # Shown on job completion; next shift offer waits until dismissed!
        self.pending_event_receipt = None  # Unified cash receipt shown after Time Attack / Sprint / Race returns to Free Roam
        self._last_event_end_ts = 0.0
        self._deferred_event_repair = None  # Tracks auto-repair billed inside an event so garage logic never double-charges!
        self._event_start_fuel = None       # Fuel snapshot when an event starts so auto-refuel lands on Event Receipt!
        self._deferred_event_fuel = None    # Tracks refuel cost billed during/right after an event (zero double-charging!)
        self._free_roam_settled_ts = 0.0    # Delays Event Receipt briefly until Free Roam settles fuel & repair data
        self.pending_tutorial = None
        self.pending_repair_choice = None  # {"ts", "uid", "car_name", "cash_cost", "deductible", "sp_saved", "sp_name"}
        self._oil_warn_uid = ""
        self.session_start_ts = time.time()
        self.session_earned = 0.0
        self.session_costs = {"fuel": 0.0, "repairs": 0.0, "fines": 0.0, "rentals": 0.0, "other": 0.0}
        self.balance_delta = None  # {"amount": float, "reason": str, "ts": float} for HUD Balance Change Chip
        self.session_km = 0.0
        self.session_jobs = 0
        self._last_ach_check_ts = 0.0
        self._last_shm_btg_laps = 0
        self._last_shm_btg_time = 0.0
        self._last_btg_record_ts = 0.0
        self._hot_reload_mtimes = {}
        self._last_hot_reload_check = 0.0
        self._snapshot_hot_reload_mtimes()
        self.refresh_used_cars()

    _WATCHED_DATA_FILES = (
        "balance.json",
        "eifel_speed_limits.json",
        "eifel_locations.json",
        "eifel_cars_override.json",
        "eifel_car_variants.json",
        "eifel_sponsors.json",
        "eifel_progression.json",
        "eifel_road_graph.json",
    )

    def _snapshot_hot_reload_mtimes(self):
        for fn in self._WATCHED_DATA_FILES:
            p = bundle_path(fn)
            try:
                self._hot_reload_mtimes[fn] = os.path.getmtime(p) if os.path.exists(p) else 0.0
            except Exception:
                self._hot_reload_mtimes[fn] = 0.0

    def hot_reload_if_changed(self, force: bool = False) -> list:
        """Automatically hot-reloads any Admin Panel JSON edited on disk (real-time, zero restart needed)."""
        now = time.time()
        if not force and (now - self._last_hot_reload_check < 1.8):
            return []
        self._last_hot_reload_check = now
        changed = []
        for fn in self._WATCHED_DATA_FILES:
            p = bundle_path(fn)
            try:
                mt = os.path.getmtime(p) if os.path.exists(p) else 0.0
            except Exception:
                mt = 0.0
            if mt != self._hot_reload_mtimes.get(fn, 0.0):
                self._hot_reload_mtimes[fn] = mt
                changed.append(fn)
        if not changed:
            return []
        self.reload_world_data(changed)
        return changed

    def bal(self, key: str):
        """Returns a live-tunable economy/gameplay parameter from balance.json (or DEFAULT_BALANCE)."""
        return self.balance.get(key, DEFAULT_BALANCE.get(key))

    def reload_world_data(self, changed_files: list | None = None):
        """Reloads balance, speed limits, locations, cars, variants, sponsors, progression & road graph live."""
        cf = set(changed_files) if changed_files else set(self._WATCHED_DATA_FILES)
        if "balance.json" in cf:
            bal_data = load_json(bundle_path("balance.json"), None) or {}
            self.balance = dict(DEFAULT_BALANCE)
            if isinstance(bal_data, dict):
                for k, v in bal_data.items():
                    if k in self.balance and isinstance(v, (int, float)):
                        self.balance[k] = v
            self.INS_POLICY_KM = max(50.0, float(self.bal("ins_policy_km") or 300.0))
            self.VOLLKASKO_DEDUCTIBLE = max(0.0, float(self.bal("vollkasko_deductible") or 300.0))
            self.SERVICE_INTERVAL_KM = max(50.0, float(self.bal("service_interval_km") or 300.0))
        if "eifel_locations.json" in cf:
            loc_data = load_json(bundle_path("eifel_locations.json"), None)
            if isinstance(loc_data, dict):
                self.garages = loc_data.get("garages", self.garages)
                self.zones = loc_data.get("zones", self.zones)
        if "eifel_speed_limits.json" in cf or "balance.json" in cf:
            spd_data = load_json(bundle_path("eifel_speed_limits.json"), None) or {}
            self.default_country_limit = int(spd_data.get("default_country_limit", self.balance.get("default_country_limit", 100)))
            self.town_zones = spd_data.get("town_zones", [])
            self.town_gates = spd_data.get("town_gates", [])
            self.speed_signs = spd_data.get("signs", [])
            self.btg_bridge = spd_data.get("btg_bridge") or {"x": BTG_BRIDGE_XZ[0], "z": BTG_BRIDGE_XZ[1], "r": 32.0}
            self.btg_gantry = spd_data.get("btg_gantry") or {"x": BTG_GANTRY_XZ[0], "z": BTG_GANTRY_XZ[1], "r": 35.0}
            raw_cams = spd_data.get("cameras")
            self.camera_spots = list(raw_cams) if isinstance(raw_cams, list) and len(raw_cams) > 0 else list(SPEED_CAMERA_SPOTS)
            # Re-pick active speed cameras if pool or active count changed
            if hasattr(self, "pick_session_cameras"):
                try:
                    self.pick_session_cameras()
                except Exception:
                    pass
        if "eifel_car_variants.json" in cf:
            cv_new = load_json(bundle_path("eifel_car_variants.json"), None)
            if isinstance(cv_new, dict):
                CAR_VARIANTS.clear()
                CAR_VARIANTS.update(cv_new)
                KS_ID_TO_CAR_ID.clear()
                KS_ID_TO_CAR_ID.update({v.get("ks_id", "").lower(): cid for cid, v in CAR_VARIANTS.items() if isinstance(v, dict) and v.get("ks_id")})
        if cf & {"eifel_cars_override.json", "eifel_sponsors.json", "eifel_progression.json"}:
            reload_catalog_overrides()
        if "eifel_road_graph.json" in cf:
            ROAD_ROUTER.reload()
        if changed_files:
            short = ", ".join(fn.replace("eifel_", "").replace(".json", "") for fn in changed_files[:3])
            self.notify(f"Admin changes applied live ({short}).", "info", False)

    def is_map_open(self) -> bool:
        return bool(getattr(self.paintshop_watcher, "map_open", False))

    def is_on_eifel_map(self, tel: TelemetryState = None) -> bool:
        """True ONLY when driving on the Eifel Free Roam map (False on Mount Panorama, Monza, Suzuka, GP circuits, etc.)."""
        if tel and tel.connected and tel.track:
            if not is_eifel_freeroam_track(tel.track):
                return False
        log_t = getattr(self.paintshop_watcher, "current_log_track", "")
        if log_t and not is_eifel_freeroam_track(log_t):
            return False
        return True

    def settle_active_rental(self, reason_prefix: str = "RENTAL ENDED"):
        """Settles an active per-minute rental in ONE lump sum at the end instead of notifying every minute."""
        r = self.save.get("active_rental")
        if not r:
            return
        elapsed_s = float(r.get("elapsed_sec", 0.0))
        total_cost = round(float(r.get("accrued_rent", 0.0)))
        r_name = r.get("name", "Rental")
        self.save["active_rental"] = None
        self.unpaid_rental_lock = False
        if total_cost > 0:
            self.save["balance"] = round(self.save["balance"] - total_cost, 2)
            self.record_tx(
                -total_cost, "Car rent", "rentals",
                items=[(f"{r_name} ({format_mmss(elapsed_s)})", total_cost)],
                title="RENTAL RECEIPT",
            )
            self.notify(f"{reason_prefix}: {r_name} ({format_mmss(elapsed_s)}) -> -{total_cost:,} EUR", "amber", True)
        else:
            self.notify(f"{reason_prefix}: Returned {r_name} (0 EUR).", "ok", True)
        self.persist(immediate=True)

    def is_in_garage_ui(self, tel: TelemetryState = None) -> bool:
        """True while inside AC EVO's Garage / Paintshop / Showroom UI (hides Speed Limit & Blitzer Radar)."""
        pw = getattr(self, "paintshop_watcher", None)
        if tel and tel.connected:
            prev_gs_g = getattr(self, "_prev_g_status_gar", None)
            cur_gs_g = int(getattr(tel, "graphics_status", 0))
            self._prev_g_status_gar = cur_gs_g
            # Returning from non-live status (garage/menu/pause) back to live (2) clears stale garage UI flags even while parked!
            if prev_gs_g is not None and prev_gs_g != 2 and cur_gs_g == 2 and pw is not None:
                pw.in_garage_ui = False
                pw.in_paintshop = False
                pw.leaderboard_open = False
                pw.in_car_select = False
            if tel.speed_kmh >= 3.0:
                if pw is not None:
                    pw.in_garage_ui = False
                    pw.in_paintshop = False
                    pw.leaderboard_open = False
                    pw.in_car_select = False
                return False
        if pw is not None and (getattr(pw, "in_garage_ui", False) or getattr(pw, "in_paintshop", False)):
            return True
        if tel and tel.connected and getattr(tel, "graphics_status", 2) != 2:
            return True
        if (
            tel
            and tel.connected
            and tel.speed_kmh < 1.0
            and self.current_garage is not None
            and (time.time() - getattr(self, "_last_car_swap_ts", 0.0) <= 8.0)
        ):
            return True
        return False

    def record_tx(self, delta_eur: float, reason: str, category: str = "other", items: list = None, show_receipt: bool = True, title: str = None):
        """Records a live balance change, updates session costs, and queues an itemized payment receipt on expenses."""
        delta = round(float(delta_eur), 2)
        if abs(delta) < 0.01:
            return
        now = time.time()
        self.balance_delta = {"amount": delta, "reason": (reason or "Transaction")[:24], "ts": now}
        tx_hist = self.save.setdefault("tx_history", [])
        tx_entry = {
            "ts": now,
            "time_str": time.strftime("%H:%M", time.localtime(now)),
            "amount": delta,
            "reason": str(reason or "Transaction")[:42],
            "category": str(category or "other"),
        }
        if items:
            tx_entry["items"] = [
                {"label": str(it[0]) if isinstance(it, (list, tuple)) else str(it.get("label", "")),
                 "amount": round(float(it[1] if isinstance(it, (list, tuple)) else it.get("amount", 0)), 2)}
                for it in items if (isinstance(it, (list, tuple)) and len(it) >= 2) or isinstance(it, dict)
            ][:10]
        tx_hist.insert(0, tx_entry)
        if len(tx_hist) > 40:
            del tx_hist[40:]
        if delta < 0:
            cat = category if category in self.session_costs else "other"
            self.session_costs[cat] = round(self.session_costs[cat] + abs(delta), 2)
            # All expenses (including speed camera fines) show a unified itemized payment receipt
            if show_receipt:
                line_items = []
                if items:
                    for lbl, amt in items:
                        line_items.append({"label": str(lbl), "amount": round(abs(float(amt)), 2)})
                else:
                    line_items.append({"label": str(reason or "Payment"), "amount": round(abs(delta), 2)})
                cat_titles = {
                    "fuel": "FUEL RECEIPT",
                    "rentals": "RENTAL RECEIPT",
                    "repairs": "REPAIR RECEIPT",
                    "fines": "SPEED CAMERA RECEIPT",
                }
                rec_title = title or cat_titles.get(cat, "PAYMENT RECEIPT")
                cur = self.pending_payment_ack
                if cur and (now - float(cur.get("ts", 0.0)) <= 2.0):
                    cur["items"].extend(line_items)
                    cur["total"] = round(float(cur.get("total", 0.0)) + abs(delta), 2)
                    cur["balance"] = round(float(self.save.get("balance", 0.0)), 2)
                    cur["ts"] = now
                    if cur.get("title") != rec_title:
                        cur["title"] = "PAYMENT RECEIPT"
                else:
                    self.pending_payment_ack = {
                        "ts": now,
                        "title": rec_title,
                        "items": line_items,
                        "total": round(abs(delta), 2),
                        "balance": round(float(self.save.get("balance", 0.0)), 2),
                    }

    def touch_car_collection(
        self,
        car_id: str,
        km_add: float = 0.0,
        btg_sec: float = None,
        ta_medal: bool = False,
        race_done: bool = False,
        job_done: bool = False,
        notify_new: bool = False,
    ):
        """Updates the persistent Car Collection Book for every AC EVO car driven."""
        if not car_id or car_id not in CAR_BY_ID:
            return
        coll = self.save.setdefault("car_collection", {})
        is_new = car_id not in coll
        rec = coll.setdefault(car_id, {
            "first_ts": time.time(),
            "km": 0.0,
            "best_btg": None,
            "ta_medals": 0,
            "races": 0,
            "jobs": 0,
        })
        if km_add > 0.0:
            rec["km"] = round(float(rec.get("km", 0.0)) + float(km_add), 3)
        if btg_sec is not None and btg_sec > 0.0:
            prev_b = rec.get("best_btg")
            if prev_b is None or float(btg_sec) < float(prev_b):
                rec["best_btg"] = round(float(btg_sec), 2)
        if ta_medal:
            rec["ta_medals"] = int(rec.get("ta_medals", 0)) + 1
        if race_done:
            rec["races"] = int(rec.get("races", 0)) + 1
        if job_done:
            rec["jobs"] = int(rec.get("jobs", 0)) + 1
        if is_new and notify_new:
            cname = CAR_BY_ID[car_id]["name"]
            self.notify(f"COLLECTION LOGGED: {cname} ({len(coll)}/{len(CAR_CATALOG)} cars driven)!", "info", False)
            self.persist()

    def get_car_collection_summary(self) -> dict:
        """Builds the Car Collection Book summary & per-car stats for My Garage > Collection."""
        coll = self.save.get("car_collection", {})
        owned_ids = {oc["car_id"] for oc in self.save.get("owned_cars", [])}
        tf_recs = self.save.get("tf_records", {})
        tt_recs = self.save.get("tt_records", {})
        rows = []
        driven_cnt = 0
        for c in CAR_CATALOG:
            cid = c["id"]
            rec = coll.get(cid)
            is_owned = cid in owned_ids
            is_driven = rec is not None
            if is_driven:
                driven_cnt += 1
            btg_s = (rec or {}).get("best_btg")
            if cid in tf_recs and isinstance(tf_recs[cid], (int, float)):
                if btg_s is None or tf_recs[cid] < btg_s:
                    btg_s = float(tf_recs[cid])
            btg_txt = f"{int(btg_s // 60)}:{btg_s % 60:05.2f}" if (btg_s and btg_s > 0) else "—"
            ta_stages = sum(1 for k in tt_recs.keys() if k.endswith(f":{cid}"))
            rows.append({
                "id": cid,
                "name": c["name"],
                "driven": is_driven,
                "owned": is_owned,
                "legal": bool(c.get("legal", True)),
                "price": int(c["price"]),
                "km": round(float((rec or {}).get("km", 0.0)), 1),
                "best_btg": btg_txt,
                "ta_medals": max(int((rec or {}).get("ta_medals", 0)), ta_stages),
                "races": int((rec or {}).get("races", 0)),
                "jobs": int((rec or {}).get("jobs", 0)),
            })
        rows.sort(key=lambda r: (1 if r["driven"] else 0, 1 if r["owned"] else 0, r["km"], -r["price"]), reverse=True)
        total = len(CAR_CATALOG)
        return {
            "driven": driven_cnt,
            "owned": len(owned_ids),
            "total": total,
            "pct": round((driven_cnt / max(1, total)) * 100.0, 1),
            "cars": rows,
        }

    def notify(self, msg: str, kind: str = "info", log_it: bool = False):
        now = time.time()
        if log_it:
            self.add_log(msg)
        # Deduplicate identical banners within 1.5s and avoid overlapping just-queued receipt/fine popups
        if self.banner and self.banner.get("msg") == msg and (now - float(self.banner.get("ts", 0.0))) < 1.5:
            return
        if kind != "error":
            ppa = self.pending_payment_ack
            if ppa and (now - float(ppa.get("ts", 0.0))) < 0.25:
                return
        self.banner = {"msg": msg, "kind": kind, "ts": now}

    def notify_warning(self, key: str, msg: str, max_shows: int = 3):
        """Shows a repetitive yellow mission warning up to max_shows times, then auto-mutes it (resettable in Settings)."""
        counts = self.save.setdefault("warning_counts", {})
        cur = int(counts.get(key, 0))
        if cur >= max_shows:
            return
        cur += 1
        counts[key] = cur
        if cur == max_shows:
            msg = f"{msg} (auto-muted after this — reset in Settings)"
        self.notify(msg, "amber", False)
        self.persist()

    def trigger_flash(self, icon: str, kind: str = "warn"):
        """Triggers a compact blinking center-screen icon alert (comfort / speed / cargo / car / bored / thrill / smooth)."""
        now = time.time()
        # Never allow a green positive feedback icon to overwrite an active warning/error alert
        if kind == "ok":
            cur = getattr(self, "flash_alert", None) or {}
            if cur.get("kind") in ("warn", "error") and (now - float(cur.get("ts", 0.0)) < 2.2):
                return
        self.flash_alert = {"icon": icon, "kind": kind, "ts": now}

    # Insurance Driver Rating: -2..0 = High-Risk Surcharge, 1 = Standard, 2..10 = Safe-Driver Discount up to -50%
    SF_MULTS = {-2: 1.35, -1: 1.20, 0: 1.10, 1: 1.00, 2: 0.94, 3: 0.88, 4: 0.82, 5: 0.76, 6: 0.70, 7: 0.65, 8: 0.60, 9: 0.55, 10: 0.50}
    INS_POLICY_KM = 300.0
    VOLLKASKO_DEDUCTIBLE = 300.0
    SERVICE_INTERVAL_KM = 300.0

    def get_sf_info(self) -> dict:
        sf = max(-2, min(10, int(self.save.get("sf_class", 1))))
        mult = float(self.SF_MULTS.get(sf, 1.0))
        disc_pct = int(round((1.0 - mult) * 100))  # positive = discount, negative = surcharge
        if sf >= 2:
            lbl = f"Tier +{sf - 1}"
        elif sf == 1:
            lbl = "Standard"
        elif sf == 0:
            lbl = "Risk +1"
        elif sf == -1:
            lbl = "Risk +2"
        else:
            lbl = "High Risk"
        return {
            "sf_class": sf,
            "sf_label": lbl,
            "mult": mult,
            "disc_pct": disc_pct,
            "policy_km": int(self.INS_POLICY_KM),
        }

    def calc_car_ins_quote(self, car_id: str, tier: str) -> int:
        cat = CAR_BY_ID.get(car_id, {})
        if not cat.get("legal", True):
            return 0
        tier = (tier or "liability").lower()
        if tier in ("haftpflicht", "liability"):
            price = float(cat.get("price", 25000))
            base = max(90.0, min(420.0, 75.0 + price * 0.0012))
        elif tier in ("vollkasko", "full_cover"):
            price = float(cat.get("price", 25000))
            base = max(280.0, min(1450.0, 210.0 + price * 0.0042))
        else:
            return 0
        sf_mult = self.get_sf_info()["mult"]
        return max(60, int(round((base * sf_mult) / 10.0) * 10))

    def calc_repair_cost(self, car_id: str, dmg_fraction: float, at_owned_garage: bool = False) -> float:
        """Balanced car-value repair scale: 100% totaled = 1,000 EUR + 25% of car value (-owned garage discount)."""
        price = float(CAR_BY_ID.get(car_id, {}).get("price", 25000))
        mult = max(0.1, float(self.bal("repair_cost_mult") or 1.0))
        g_disc = max(0.0, min(0.9, float(self.bal("owned_garage_repair_disc") or 0.25)))
        full_cost = (1000.0 + price * 0.25) * mult
        garage_mult = (1.0 - g_disc) if at_owned_garage else 1.0
        return max(50.0, round(max(0.0, float(dmg_fraction)) * full_cost * garage_mult, 2))

    def evaluate_damage_zones(self, tel_damage: list, car_id: str, at_owned_garage: bool = False, active_oc: dict | None = None) -> dict | None:
        """Returns itemized damage breakdown across Front/Rear/Left/Right/Center + eligibility tags."""
        vec = list(tel_damage or [])[:5]
        while len(vec) < 5:
            vec.append(0.0)
        vec = [max(0.0, float(v)) for v in vec]
        dir_sum = sum(vec[:4])
        total_frac = dir_sum if dir_sum >= 0.005 else (vec[4] if vec[4] >= 0.005 else 0.0)
        if total_frac < 0.005:
            return None
        raw_cost = self.calc_repair_cost(car_id, total_frac, at_owned_garage)
        names = ("Front", "Rear", "Left", "Right", "Center")
        weights = list(vec[:4]) + ([vec[4]] if dir_sum < 0.005 else [0.0])
        w_sum = sum(weights) or 1.0
        zones = []
        for nm, val, w in zip(names, vec, weights):
            if val < 0.005:
                continue
            pct = round(min(100.0, val * 100.0), 1)
            z_cost = round(raw_cost * (w / w_sum), 2) if w > 0 else 0.0
            zones.append({"name": nm, "pct": pct, "cost": z_cost})
        tags = []
        final_cost = raw_cost
        if at_owned_garage:
            tags.append("Owned Garage -25%")
        if self.save.get("free_repair_credit"):
            tags.append("Disputed Claim (Free)")
            final_cost = 0.0
        else:
            sp = self.get_active_sponsor_spec()
            sp_disc = float(sp["perks"].get("repair_disc", 0.0)) if sp else 0.0
            if sp and sp_disc > 0.0:
                sp_saved = round(final_cost * sp_disc, 2)
                final_cost = round(max(0.0, final_cost - sp_saved), 2)
                tags.append(f"Sponsor -{int(round(sp_disc * 100))}%")
            c_ins = self.get_car_insurance(active_oc)
            if c_ins["active"] and c_ins["tier"] == "vollkasko":
                tags.append(f"Full Cover ({self.VOLLKASKO_DEDUCTIBLE:.0f}€ cap)")
        return {
            "total_pct": round(min(100.0, total_frac * 100.0), 1),
            "raw_cost": raw_cost,
            "final_cost": final_cost,
            "zones": zones,
            "tags": tags,
        }

    def calc_service_cost(self, car_id: str) -> int:
        """Oil & Brakes service cost scaled to car value (180 EUR hatchback -> 650 EUR supercar)."""
        price = float(CAR_BY_ID.get(car_id, {}).get("price", 25000))
        mult = max(0.1, float(self.bal("oil_service_cost_mult") or 1.0))
        raw = max(180.0, min(650.0, 140.0 + price * 0.0018)) * mult
        sp = self.get_active_sponsor_spec()
        disc = float(sp["perks"].get("repair_disc", 0.0)) if sp else 0.0
        return max(80, int(round((raw * (1.0 - disc)) / 10.0) * 10))

    @staticmethod
    def get_car_insurance(oc: dict | None) -> dict:
        if not oc or not isinstance(oc, dict):
            return {
                "tier": "expired", "label": "Expired", "short_label": "Expired",
                "remaining_km": 0.0, "used_km": 300.0, "total_km": 300.0, "pct": 0.0, "used_pct": 100.0,
                "auto_renew": False, "active": False, "road_valid": False,
                "track_exempt": False, "free_tow": False, "claims_this_term": 0,
            }
        car_cat = CAR_BY_ID.get(oc.get("car_id", ""), {})
        if not car_cat.get("legal", True):
            return {
                "tier": "track_exempt", "label": "Track Exempt", "short_label": "Track Only",
                "remaining_km": 0.0, "used_km": 0.0, "total_km": 0.0, "pct": 100.0, "used_pct": 0.0,
                "auto_renew": False, "active": False, "road_valid": True,
                "track_exempt": True, "free_tow": False, "claims_this_term": 0,
            }
        ins = oc.get("insurance")
        if not isinstance(ins, dict):
            ins = {"tier": "liability", "remaining_km": 0.0, "total_km": 300.0, "auto_renew": True, "claims_this_term": 0}
            oc["insurance"] = ins
        raw_tier = str(ins.get("tier", "liability")).lower()
        if raw_tier in ("haftpflicht", "liability"):
            tier = "liability"
        elif raw_tier in ("vollkasko", "full_cover", "teilkasko"):
            tier = "vollkasko"
        else:
            tier = "expired"
        rem = max(0.0, float(ins.get("remaining_km", 0.0)))
        tot = max(rem, float(ins.get("total_km", 300.0 if rem > 0 else 300.0)))
        active = tier in ("liability", "vollkasko") and rem > 0.0
        if not active:
            tier = "expired"
            rem = 0.0
        lbl_map = {
            "expired": ("Expired", "Expired"),
            "liability": ("Liability", "Liability"),
            "vollkasko": ("Full Cover", "Full Cover"),
        }
        lbl, slbl = lbl_map[tier]
        used_km = round(max(0.0, tot - rem), 1) if active else round(tot, 1)
        used_pct = round(min(100.0, (used_km / max(1.0, tot)) * 100.0), 1) if active else 100.0
        return {
            "tier": tier,
            "label": lbl,
            "short_label": slbl,
            "remaining_km": round(rem, 1),
            "used_km": used_km,
            "total_km": round(tot, 0),
            "pct": round(min(100.0, (rem / max(1.0, tot)) * 100.0), 1) if active else 0.0,
            "used_pct": used_pct,
            "auto_renew": bool(ins.get("auto_renew", False)),
            "active": active,
            "road_valid": active,
            "track_exempt": False,
            "free_tow": (tier == "vollkasko" and active),
            "claims_this_term": int(ins.get("claims_this_term", 0)),
        }

    def has_any_vollkasko(self) -> bool:
        for oc in self.save.get("owned_cars", []):
            ci = self.get_car_insurance(oc)
            if ci["active"] and ci["tier"] == "vollkasko":
                return True
        return False

    def is_active_car_road_insured(self) -> tuple[bool, str]:
        """Returns (True, '') if the active vehicle can legally accept road jobs; otherwise (False, reason)."""
        if self.save.get("active_rental"):
            return True, ""
        uid = self.save.get("active_car_uid")
        oc = next((c for c in self.save.get("owned_cars", []) if c["uid"] == uid), None)
        if not oc:
            return True, ""
        ci = self.get_car_insurance(oc)
        if ci["track_exempt"] or ci["road_valid"]:
            return True, ""
        return False, "Insurance Expired — Renew Liability"

    def calc_upgrade_full_cover_quote(self, oc: dict) -> int:
        """Prorated cost to upgrade an active Liability policy to Full Cover without losing unused km value."""
        if not oc:
            return 0
        vk_cost = self.calc_car_ins_quote(oc["car_id"], "vollkasko")
        cur = self.get_car_insurance(oc)
        if cur["active"] and cur["tier"] == "liability":
            liab_cost = self.calc_car_ins_quote(oc["car_id"], "liability")
            credit = liab_cost * min(1.0, float(cur["remaining_km"]) / self.INS_POLICY_KM)
            diff = max(60.0, vk_cost - credit)
            return int(round(diff / 10.0) * 10)
        return vk_cost

    def buy_car_insurance(self, uid: str, tier: str, km: float = 300.0) -> tuple[bool, str]:
        oc = next((c for c in self.save.get("owned_cars", []) if c.get("uid") == uid), None)
        if not oc:
            return False, "Owned car not found."
        car_cat = CAR_BY_ID.get(oc["car_id"], {})
        car_name = car_cat.get("name", oc["car_id"])
        if not car_cat.get("legal", True):
            return False, f"{car_name} is a track-only race car (no road insurance needed — sponsors cover track repairs)."
        tier_raw = (tier or "liability").lower()
        if tier_raw in ("haftpflicht", "liability"):
            tier_norm = "liability"
            lbl = "Liability"
        elif tier_raw in ("vollkasko", "full_cover"):
            tier_norm = "vollkasko"
            lbl = "Full Cover"
        else:
            return False, "Invalid insurance tier."
        km = float(km or self.INS_POLICY_KM)
        cur = self.get_car_insurance(oc)

        # Prevent accidental downgrade money-loss while Full Cover is still active
        if cur["active"] and cur["tier"] == "vollkasko" and tier_norm == "liability":
            return False, f"Full Cover is active on {car_name} ({cur['remaining_km']:.0f} km left) — wait until it expires to switch to Liability."

        is_upgrade = bool(cur["active"] and cur["tier"] == "liability" and tier_norm == "vollkasko")
        cost = self.calc_upgrade_full_cover_quote(oc) if is_upgrade else self.calc_car_ins_quote(oc["car_id"], tier_norm)
        if self.save["balance"] < cost:
            return False, f"Need {cost:,.0f} EUR for {lbl} on {car_name}."
        self.save["balance"] = round(self.save["balance"] - cost, 2)
        self.record_tx(
            -cost, f"Ins {lbl.split(' ')[0]}", "other",
            items=[(f"{lbl} · {car_name} (+{km:.0f} km)", cost)],
            title="INSURANCE RECEIPT",
        )
        if cur["active"] and cur["tier"] == tier_norm:
            # Additive renewal: adds +300 km without resetting driven progress
            new_rem = round(cur["remaining_km"] + km, 1)
            new_tot = round(max(cur["total_km"] + km, new_rem), 1)
            claims_cnt = int((oc.get("insurance") or {}).get("claims_this_term", 0))
        elif is_upgrade:
            # Prorated upgrade: keeps existing remaining km (minimum 300 km) & upgrades coverage cleanly
            new_rem = round(max(km, cur["remaining_km"]), 1)
            new_tot = round(max(cur["total_km"], new_rem), 1)
            claims_cnt = int((oc.get("insurance") or {}).get("claims_this_term", 0))
        else:
            # Fresh direct purchase (Liability OR Full Cover directly!)
            new_rem = round(km, 1)
            new_tot = round(km, 1)
            claims_cnt = 0
        oc["insurance"] = {
            "tier": tier_norm, "remaining_km": new_rem, "total_km": new_tot,
            "auto_renew": False, "claims_this_term": claims_cnt,
        }
        sf_lbl = self.get_sf_info()["sf_label"]
        verb = "UPGRADED TO" if is_upgrade else ("EXTENDED" if (cur["active"] and cur["tier"] == tier_norm) else "INSURANCE")
        self.notify(f"{verb} {lbl.upper()}: {car_name} ({new_rem:,.0f} km left · -{cost:,.0f} EUR · {sf_lbl})!", "ok", True)
        self._uninsured_notified_uid = ""
        self._ins_low_warn_uid = ""
        self.persist(immediate=True)
        return True, f"{lbl} active on {car_name} ({new_rem:,.0f} km)."

    def resolve_repair_choice(self, mode: str) -> tuple[bool, str]:
        """Resolves pending Vollkasko garage repair choice: 'claim' (-300 EUR, -2 SF) or 'cash' (pay full, keep SF)."""
        ch = self.pending_repair_choice
        if not ch:
            return False, "No pending repair settlement."
        self.pending_repair_choice = None
        mode = (mode or "claim").lower()
        cash_cost = round(float(ch.get("cash_cost", 0.0)), 2)
        deduct = round(float(ch.get("deductible", self.VOLLKASKO_DEDUCTIBLE)), 2)
        uid = ch.get("uid", "")
        oc = next((c for c in self.save.get("owned_cars", []) if c.get("uid") == uid), None)
        if mode == "cash":
            self.save["balance"] = round(self.save["balance"] - cash_cost, 2)
            self.record_tx(
                -cash_cost, "Garage repair (cash)", "repairs",
                items=ch.get("items") or [(f"{ch.get('car_name', 'Car')} repair", cash_cost)],
                title="REPAIR RECEIPT",
            )
            msg = f"REPAIR PAID IN CASH: -{cash_cost:,.0f} EUR (Driver Rating protected!)."
            self.notify(msg, "info", True)
        else:
            covered = round(max(0.0, cash_cost - deduct), 2)
            old_sf = max(-2, min(10, int(self.save.get("sf_class", 1))))
            new_sf = max(-2, old_sf - 2)
            self.save["sf_class"] = new_sf
            if oc and isinstance(oc.get("insurance"), dict):
                oc["insurance"]["claims_this_term"] = int(oc["insurance"].get("claims_this_term", 0)) + 1
            self.save["balance"] = round(self.save["balance"] - deduct, 2)
            self.record_tx(
                -deduct, "Full Cover deductible", "repairs",
                items=[(f"{ch.get('car_name', 'Car')} Full Cover deductible", deduct)],
                title="REPAIR RECEIPT",
            )
            sf_lbl = self.get_sf_info()["sf_label"]
            msg = f"FULL COVER CLAIMED: -{deduct:,.0f} EUR deductible (Insurer paid {covered:,.0f} EUR · Driver Rating: {sf_lbl})."
            self.notify(msg, "amber", True)
        self.persist(immediate=True)
        return True, msg

    def toggle_car_ins_autorenew(self, uid: str, enabled: bool) -> tuple[bool, str]:
        oc = next((c for c in self.save.get("owned_cars", []) if c.get("uid") == uid), None)
        if not oc:
            return False, "Owned car not found."
        ins = oc.setdefault("insurance", {"tier": "liability", "remaining_km": 0.0, "total_km": 300.0, "auto_renew": True, "claims_this_term": 0})
        ins["auto_renew"] = bool(enabled)
        self.persist(immediate=True)
        car_name = CAR_BY_ID.get(oc["car_id"], {}).get("name", oc["car_id"])
        st = "ON" if enabled else "OFF"
        self.notify(f"INSURANCE AUTO-RENEW {st}: {car_name}.", "info", False)
        return True, f"Auto-renew {st} for {car_name}."

    def toggle_all_ins_autorenew(self, enabled: bool) -> tuple[bool, str]:
        for oc in self.save.get("owned_cars", []):
            ins = oc.setdefault("insurance", {"tier": "liability", "remaining_km": 0.0, "total_km": 300.0, "auto_renew": False, "claims_this_term": 0})
            ins["auto_renew"] = bool(enabled)
        self.persist(immediate=True)
        st = "ON" if enabled else "OFF"
        self.notify(f"INSURANCE AUTO-RENEW {st} for all owned vehicles.", "info", False)
        return True, f"Auto-renew {st} for all cars."

    # --- 3-Slot "Dreaming" Save System, 30-Day Backup Archive & Monthly Flashback ---
    @staticmethod
    def slot_path(slot: int) -> str:
        return data_path(f"save_slot_{int(slot)}.json")

    @staticmethod
    def _session_snap_path(slot: int) -> str:
        os.makedirs(BACKUPS_DIR, exist_ok=True)
        return os.path.join(BACKUPS_DIR, f"session_snap_slot_{int(slot)}.json")

    def _migrate_legacy_save_to_slot1(self):
        s1 = self.slot_path(1)
        if not os.path.exists(s1) and os.path.exists(SAVE_FILE):
            try:
                data = load_json(SAVE_FILE, None)
                if isinstance(data, dict):
                    data.setdefault("slot_name", "SLOT 1")
                    save_json(s1, data)
            except Exception:
                pass

    def _backup_slot(self, slot: int, reason: str = "backup"):
        sp = self.slot_path(slot)
        if not os.path.exists(sp):
            return
        try:
            os.makedirs(BACKUPS_DIR, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime())
            dst = os.path.join(BACKUPS_DIR, f"slot_{int(slot)}_{reason}_{stamp}.json")
            shutil.copy2(sp, dst)
        except Exception:
            pass
        self._prune_old_backups(days=30)

    @staticmethod
    def _prune_old_backups(days: int = 30):
        if not os.path.isdir(BACKUPS_DIR):
            return
        cutoff = time.time() - days * 86400.0
        try:
            for fn in os.listdir(BACKUPS_DIR):
                fp = os.path.join(BACKUPS_DIR, fn)
                if os.path.isfile(fp) and not fn.startswith("session_snap_slot_"):
                    try:
                        if os.path.getmtime(fp) < cutoff:
                            os.remove(fp)
                    except Exception:
                        pass
        except Exception:
            pass

    def get_flashback_status(self) -> dict:
        ym = time.strftime("%Y-%m", time.localtime())
        usage = self.config.setdefault("flashback_usage", {})
        used = int(usage.get(ym, 0))
        limit = max(0, int(self.bal("flashbacks_per_month") or 4))
        has_snap = bool(self.is_awake and self.active_slot and os.path.exists(self._session_snap_path(self.active_slot)))
        return {"month": ym, "used": used, "limit": limit, "remaining": max(0, limit - used), "available": bool(has_snap and used < limit)}

    def get_save_slots_summary(self) -> list[dict]:
        out = []
        for idx in range(1, NUM_SAVE_SLOTS + 1):
            sp = self.slot_path(idx)
            data = load_json(sp, None) if os.path.exists(sp) else None
            if isinstance(data, dict):
                st = data.get("stats") or {}
                drive_s = float(st.get("drive_sec", 0.0))
                out.append({
                    "slot": idx,
                    "exists": True,
                    "active": bool(self.is_awake and self.active_slot == idx),
                    "name": str(data.get("slot_name") or f"SLOT {idx}").strip()[:24] or f"SLOT {idx}",
                    "balance": round(float(data.get("balance", 0.0))),
                    "cars": len(data.get("owned_cars") or []),
                    "garages": len(data.get("owned_garages") or []),
                    "hours": round(drive_s / 3600.0, 1),
                    "drive_sec": round(drive_s, 1),
                    "km": round(float(st.get("km_driven", 0.0)), 1),
                })
            else:
                out.append({
                    "slot": idx, "exists": False, "active": False,
                    "name": f"SLOT {idx}", "balance": 0, "cars": 0, "garages": 0,
                    "hours": 0.0, "drive_sec": 0.0, "km": 0.0,
                })
        return out

    def get_status_label(self) -> str:
        if not self.is_awake or self.active_slot is None:
            return "DREAMING"
        nm = str(self.save.get("slot_name") or f"SLOT {self.active_slot}").strip().upper()
        return f"AWAKE - {nm}"

    def _reset_runtime_session_state(self):
        self.last_damage = None
        self.last_damage_vec = [0.0, 0.0, 0.0, 0.0, 0.0]
        self._uninsured_notified_uid = ""
        self._ins_low_warn_uid = ""
        self.last_fuel = None
        self._parked_entry_fuel = None
        self.last_shm_car = ""
        self.last_coords = None
        self._last_valid_coords = None
        self._last_session_key = ""
        self._last_session_name = ""
        self._connected_since = 0.0
        self.radar_alert = None
        self.radar_result = None
        self.pending_payment_ack = None
        self.pending_job_receipt = None
        self.pending_event_receipt = None
        self._deferred_event_repair = None
        self._deferred_event_fuel = None
        self._event_start_fuel = None
        self.pending_repair_choice = None
        self.pending_tutorial = None
        self.active_recovery = None
        self.last_crash_dispute = None
        self.banner = {"msg": "", "kind": "info", "ts": 0.0}
        self.balance_delta = None
        self.is_speeding = False
        self.current_speed_limit = 0
        self.session_start_ts = time.time()
        self.session_earned = 0.0
        self.session_costs = {"fuel": 0.0, "repairs": 0.0, "fines": 0.0, "rentals": 0.0, "other": 0.0}
        self.session_km = 0.0
        self.session_jobs = 0

    def wake_up_slot(self, slot: int) -> tuple[bool, str]:
        slot = int(slot)
        if slot not in range(1, NUM_SAVE_SLOTS + 1):
            return False, "Invalid save slot."
        if self.is_awake and self.active_slot is not None:
            self.persist(immediate=True)
        sp = self.slot_path(slot)
        data = load_json(sp, None) if os.path.exists(sp) else None
        self.active_slot = slot
        self.is_awake = True
        self._reset_runtime_session_state()
        if isinstance(data, dict):
            self.save = data
            self.save.setdefault("slot_name", f"SLOT {slot}")
            self._migrate_save()
            # Snapshot for "It Was All a Dream" Flashback
            save_json(self._session_snap_path(slot), self.save)
            self.persist(immediate=True)
            nm = self.save["slot_name"]
            self.notify(f"AWAKE — Loaded {nm}.", "ok", False)
            return True, f"Loaded {nm}."
        else:
            self.reset_new_career(save_to_disk=True, slot_name=f"SLOT {slot}")
            save_json(self._session_snap_path(slot), self.save)
            return True, f"Started new career in SLOT {slot}."

    def enter_dreaming(self) -> tuple[bool, str]:
        if self.is_awake and self.active_slot is not None:
            self.persist(immediate=True)
        self.is_awake = False
        self.active_slot = None
        self._reset_runtime_session_state()
        return True, "Entered Dreaming state."

    def rename_slot(self, slot: int, new_name: str) -> tuple[bool, str]:
        slot = int(slot)
        if slot not in range(1, NUM_SAVE_SLOTS + 1):
            return False, "Invalid save slot."
        clean = (new_name or "").strip()[:24] or f"SLOT {slot}"
        sp = self.slot_path(slot)
        if self.is_awake and self.active_slot == slot:
            self.save["slot_name"] = clean
            self.persist(immediate=True)
            return True, f"Renamed slot {slot} to {clean}."
        if os.path.exists(sp):
            data = load_json(sp, None)
            if isinstance(data, dict):
                data["slot_name"] = clean
                save_json(sp, data)
                return True, f"Renamed slot {slot} to {clean}."
        return False, "Slot is empty."

    def copy_slot(self, src_slot: int, dst_slot: int) -> tuple[bool, str]:
        src_slot, dst_slot = int(src_slot), int(dst_slot)
        if src_slot == dst_slot or src_slot not in range(1, NUM_SAVE_SLOTS + 1) or dst_slot not in range(1, NUM_SAVE_SLOTS + 1):
            return False, "Invalid source or destination slot."
        if self.is_awake and self.active_slot == src_slot:
            self.persist(immediate=True)
        sp = self.slot_path(src_slot)
        if not os.path.exists(sp):
            return False, f"Slot {src_slot} is empty."
        self._backup_slot(dst_slot, reason="overwrite")
        data = load_json(sp, None)
        if not isinstance(data, dict):
            return False, "Could not read source slot."
        data["slot_name"] = f"{str(data.get('slot_name') or f'SLOT {src_slot}')[:18]} COPY"
        save_json(self.slot_path(dst_slot), data)
        if self.is_awake and self.active_slot == dst_slot:
            self.save = data
            self._migrate_save()
        return True, f"Copied Slot {src_slot} to Slot {dst_slot} (previous backup saved)."

    def delete_slot(self, slot: int) -> tuple[bool, str]:
        slot = int(slot)
        if slot not in range(1, NUM_SAVE_SLOTS + 1):
            return False, "Invalid save slot."
        if self.is_awake and self.active_slot == slot:
            self.enter_dreaming()
        self._backup_slot(slot, reason="deleted")
        sp = self.slot_path(slot)
        if os.path.exists(sp):
            try:
                os.remove(sp)
            except Exception as exc:
                return False, f"Could not delete slot: {exc}"
        snap = self._session_snap_path(slot)
        if os.path.exists(snap):
            try:
                os.remove(snap)
            except Exception:
                pass
        return True, f"Deleted Slot {slot} (30-day backup archived)."

    def reset_slot(self, slot: int) -> tuple[bool, str]:
        slot = int(slot)
        if slot not in range(1, NUM_SAVE_SLOTS + 1):
            return False, "Invalid save slot."
        self._backup_slot(slot, reason="reset")
        if self.is_awake and self.active_slot == slot:
            self.reset_new_career(save_to_disk=True, slot_name=f"SLOT {slot}")
            save_json(self._session_snap_path(slot), self.save)
            return True, f"Slot {slot} reset (30-day backup archived)."
        # Temporarily build and write a fresh save for inactive slot
        prev_save = self.save
        prev_awake = self.is_awake
        prev_slot = self.active_slot
        try:
            self.active_slot = slot
            self.is_awake = True
            self.reset_new_career(save_to_disk=True, slot_name=f"SLOT {slot}")
        finally:
            self.save = prev_save
            self.is_awake = prev_awake
            self.active_slot = prev_slot
        return True, f"Slot {slot} reset (30-day backup archived)."

    def trigger_flashback(self) -> tuple[bool, str]:
        """'It Was All a Dream': reverts the active slot to the wake-up snapshot (4 activations/calendar month)."""
        if not self.is_awake or self.active_slot is None:
            return False, "Wake up into a save slot first."
        fb = self.get_flashback_status()
        if fb["remaining"] <= 0:
            return False, f"No Flashbacks remaining this month ({fb['used']}/{fb['limit']} used)."
        snap_p = self._session_snap_path(self.active_slot)
        if not os.path.exists(snap_p):
            return False, "No wake-up snapshot available for this session."
        snap_data = load_json(snap_p, None)
        if not isinstance(snap_data, dict):
            return False, "Wake-up snapshot is unreadable."
        self._backup_slot(self.active_slot, reason="pre_flashback")
        self.save = copy.deepcopy(snap_data)
        self._migrate_save()
        usage = self.config.setdefault("flashback_usage", {})
        usage[fb["month"]] = fb["used"] + 1
        save_json(CONFIG_FILE, self.config)
        self._reset_runtime_session_state()
        self.persist(immediate=True)
        rem = max(0, fb["limit"] - (fb["used"] + 1))
        self.notify(f"IT WAS ALL A DREAM — Session reverted! ({rem} Flashbacks left this month)", "ok", True)
        return True, f"Session reverted ({rem} left this month)."

    def reset_new_career(self, save_to_disk: bool = True, slot_name: str = ""):
        starter_candidates = [g for g in self.garages if g.get("starter")]
        chosen_starter = random.choice(starter_candidates or self.garages[:3])
        self.save = {
            "slot_name": slot_name or (f"SLOT {self.active_slot}" if self.active_slot else "SLOT 1"),
            "balance": float(self.bal("starting_balance")),
            "xp": 0,
            "podiums": 0,
            "wins": 0,
            "rating_sum": 5.0,
            "rating_count": 1,
            "sponsor_id": "sp_none",
            "owned_licenses": ["National C"],
            "active_sponsor": None,
            "sponsor_offers": [],
            "visited_pois": [],
            "completed_regions": [],
            "seen_tutorials": [],
            "warning_counts": {},
            "achievements": {},
            "car_collection": {},
            "active_daily_race": None,
            "hunger": 12.0,
            "fatigue": 10.0,
            "tf_laps": 0,
            "tf_season_pass": False,
            "tf_active_run": None,
            "tf_records": {},
            "tt_records": {},
            "sprint_records": {},
            "event_history": [],
            "loans": [],
            "owned_garages": [chosen_starter["id"]],
            "owned_cars": [],
            "active_car_uid": None,
            "active_rental": None,
            "insurance": None,
            "sf_class": 1,
            "sf_clean_km": 0.0,
            "active_job": None,
            "free_repair_credit": False,
            "xp_v20_migrated": True,
            "stats": {
                "jobs_completed": 0, "cargo_deliveries": 0, "cars_delivered": 0, "daily_races": 0,
                "total_earned": 0.0, "km_driven": 0.0, "drive_sec": 0.0,
                "ta_medals": 0, "clean_ta": 0, "ta_silvers": 0, "ta_golds": 0, "ta_platinums": 0,
                "clean_good_races": 0,
                "clean_ring_laps": 0, "ring_5star": 0,
                "five_star_jobs": 0, "speed_fines": 0,
            },
            "mission_history": [],
            "log": [
                f"EIFEL CAREER STARTED // Starter Garage: {chosen_starter['name']} ({chosen_starter['town']}).",
                "Starting Capital: 18,000 EUR | Level 1 | National C License."
            ]
        }
        if save_to_disk:
            self.persist(immediate=True)

    def _migrate_save(self):
        self.save.setdefault("balance", 18000.0)
        self.save.setdefault("xp", 0)
        self.save.setdefault("podiums", 0)
        self.save.setdefault("wins", 0)
        self.save.setdefault("rating_sum", 5.0)
        self.save.setdefault("rating_count", 1)
        self.save.setdefault("sponsor_id", "sp_none")
        self.save.setdefault("owned_licenses", ["National C"])
        if "National C" not in self.save["owned_licenses"]:
            self.save["owned_licenses"].insert(0, "National C")
        self.save.setdefault("active_sponsor", None)
        self.save.setdefault("sponsor_offers", [])
        self.save.setdefault("visited_pois", [])
        self.save.setdefault("completed_regions", [])
        self.save.setdefault("seen_tutorials", [])
        self.save.setdefault("achievements", {})
        coll = self.save.setdefault("car_collection", {})
        # Seed Car Collection Book from existing owned cars, BTG records, and TT records
        for oc in self.save.get("owned_cars", []):
            cid = oc.get("car_id")
            if cid in CAR_BY_ID:
                rec = coll.setdefault(cid, {"first_ts": time.time(), "km": 0.0, "best_btg": None, "ta_medals": 0, "races": 0, "jobs": 0})
                if float(oc.get("odometer_km", 0.0)) > float(rec.get("km", 0.0)):
                    rec["km"] = round(float(oc.get("odometer_km", 0.0)), 2)
        for cid, sec in (self.save.get("tf_records") or {}).items():
            if cid in CAR_BY_ID and isinstance(sec, (int, float)) and sec > 0:
                rec = coll.setdefault(cid, {"first_ts": time.time(), "km": 0.0, "best_btg": None, "ta_medals": 0, "races": 0, "jobs": 0})
                if rec.get("best_btg") is None or sec < rec["best_btg"]:
                    rec["best_btg"] = round(float(sec), 2)
        self.save.setdefault("active_daily_race", None)
        self.save.setdefault("hunger", 0.0)
        self.save.setdefault("fatigue", 0.0)
        self.save.setdefault("tf_laps", 0)
        self.save.setdefault("tf_season_pass", False)
        # One-time migration to Slow-Burn Level 1-20 ladder & Pay-Per-Lap TF (refunds unused prepaid TF passes)
        if not self.save.get("xp_v20_migrated"):
            self.save["xp_v20_migrated"] = True
            if int(self.save.get("xp", 0)) > 2000:
                self.save["xp"] = 1650  # Rescale to Level 3 (300 / 1,200 XP toward Level 4)
            refund_tf = 0.0
            if self.save.get("tf_season_pass"):
                refund_tf += 1400.0
            if int(self.save.get("tf_laps", 0)) > 0:
                refund_tf += int(self.save.get("tf_laps", 0)) * 25.0
            if refund_tf > 0.0:
                self.save["balance"] = round(float(self.save.get("balance", 0.0)) + refund_tf, 2)
            self.save["tf_laps"] = 0
            self.save["tf_season_pass"] = False
        self.save.setdefault("tf_active_run", None)
        self.save.setdefault("tf_records", {})
        self.save.setdefault("tt_records", {})
        self.save.setdefault("sprint_records", {})
        self.save.setdefault("event_history", [])
        self.save.setdefault("loans", [])
        self.save.setdefault("owned_garages", [self.garages[0]["id"]])
        self.save.setdefault("owned_cars", [])
        for oc in self.save["owned_cars"]:
            oc.setdefault("trim_name", "Standard Factory Spec")
            oc.setdefault("paint_color", "Factory Solid")
            oc.setdefault("raw_paint_id", "")
            oc.setdefault("mech_preset", "")
            oc.setdefault("custom_parts_count", 0)
            oc.setdefault("workshop_spend", 0.0)
            oc.setdefault("workshop_history", [])
            oc.setdefault("mods", [])
            oc.setdefault("installed_part_costs", {})
            oc.setdefault("owned_tires", ["eco", oc.get("equipped_tire", "eco")])
            oc.setdefault("purchase_price", CAR_BY_ID.get(oc["car_id"], {"price": 20000})["price"])
            oc.setdefault("odometer_km", 0.0)
            oc.setdefault("wear_pct", 0.0)
            oc.setdefault("damage_pct", 0.0)
            oc.setdefault("crashes", 0)
            oc.setdefault("insurance", {"tier": "haftpflicht", "remaining_km": 0.0, "total_km": 0.0, "auto_renew": False})
        self.save.setdefault("active_car_uid", None)
        self.save.setdefault("active_rental", None)
        self.save.setdefault("free_repair_credit", False)
        self.save.setdefault("sf_class", 1)
        self.save.setdefault("manual_dispute_ts", [])
        self.save.setdefault("active_shift", None)
        if not self.save.get("v3_ins_migrated"):
            self.save["v3_ins_migrated"] = True
            if int(self.save.get("sf_class", 1)) < 1:
                self.save["sf_class"] = 1
            for oc in self.save["owned_cars"]:
                car_cat = CAR_BY_ID.get(oc["car_id"], {})
                if not car_cat.get("legal", True):
                    oc["insurance"] = {"tier": "track_exempt", "remaining_km": 0.0, "total_km": 0.0, "auto_renew": False, "claims_this_term": 0}
                    continue
                ins = oc.get("insurance") if isinstance(oc.get("insurance"), dict) else {}
                old_t = str(ins.get("tier", "")).lower()
                old_rem = float(ins.get("remaining_km", 0.0))
                if old_t in ("vollkasko", "teilkasko") and old_rem > 0:
                    rem_c = min(300.0, round(old_rem, 1))
                    oc["insurance"] = {"tier": "vollkasko", "remaining_km": rem_c, "total_km": 300.0, "auto_renew": bool(ins.get("auto_renew", True)), "claims_this_term": 0}
                else:
                    oc["insurance"] = {"tier": "liability", "remaining_km": 300.0, "total_km": 300.0, "auto_renew": True, "claims_this_term": 0}
        self.save["insurance"] = None
        for ln in self.save.get("loans", []):
            ln.setdefault("original", ln.get("remaining", 0.0))
        self.save.setdefault("active_job", None)
        self.save.setdefault("stats", {"jobs_completed": 0, "cars_delivered": 0, "daily_races": 0, "total_earned": 0.0, "km_driven": 0.0})
        for sk, sv in (
            ("cargo_deliveries", 0), ("km_driven", 0.0), ("drive_sec", 0.0), ("ta_medals", 0), ("ta_golds", 0),
            ("ta_platinums", 0), ("clean_ring_laps", 0), ("ring_5star", 0),
            ("five_star_jobs", 0), ("speed_fines", 0),
        ):
            self.save["stats"].setdefault(sk, sv)
        self.save.setdefault("mission_history", [])
        # Seed clean TA / race metrics on upgrade from existing track history (never from dispatch job counts!)
        self.save["stats"].setdefault("clean_ta", int(self.save["stats"].get("ta_medals", 0)))
        self.save["stats"].setdefault("ta_silvers", int(self.save["stats"].get("ta_golds", 0)))
        self.save["stats"].setdefault("clean_good_races", int(self.save.get("podiums", 0)))
        self.save.setdefault("log", [])
        self.refresh_sponsor_offers(notify_new=False)

    def persist(self, immediate: bool = False):
        if not self.is_awake or self.active_slot is None:
            return
        self._dirty = True
        now = time.time()
        if immediate or (now - self._last_flush_ts >= 3.0):
            save_json(self.slot_path(self.active_slot), self.save)
            self._dirty = False
            self._last_flush_ts = now

    def flush_if_dirty(self):
        if not self.is_awake or self.active_slot is None:
            return
        if self._dirty and (time.time() - self._last_flush_ts >= 3.0):
            save_json(self.slot_path(self.active_slot), self.save)
            self._dirty = False
            self._last_flush_ts = time.time()

    def persist_locations(self):
        save_json(LOCATIONS_FILE, {"garages": self.garages, "zones": self.zones})

    def add_log(self, msg: str):
        stamp = time.strftime("%H:%M:%S")
        self.save["log"].insert(0, f"[{stamp}] {msg}")
        self.save["log"] = self.save["log"][:60]
        self.persist()

    def get_driver_rating(self) -> float:
        cnt = max(1, self.save.get("rating_count", 1))
        return round(self.save.get("rating_sum", 5.0) / cnt, 2)

    def get_current_license(self) -> str:
        owned = self.save.get("owned_licenses") or ["National C"]
        highest = "National C"
        for lic in LICENSE_ORDER:
            if lic in owned:
                highest = lic
        return highest

    def get_active_sponsor_spec(self) -> dict | None:
        act = self.save.get("active_sponsor")
        if not isinstance(act, dict):
            return None
        return SPONSOR_BY_ID.get(act.get("id"))

    def get_license_status_list(self) -> list[dict]:
        """Returns all 5 DMSB/FIA licenses with live merit checklists, sponsor discounts, and purchase eligibility."""
        owned = set(self.save.get("owned_licenses") or ["National C"])
        lvl, _, _ = compute_level_from_xp(self.save.get("xp", 0))
        rating = self.get_driver_rating()
        wins = int(self.save.get("wins", 0))
        pods = int(self.save.get("podiums", 0))
        st = self.save.get("stats", {})
        races = int(st.get("daily_races", 0))
        ta_m = int(st.get("ta_medals", 0))
        ta_g = int(st.get("ta_golds", 0))
        ta_p = int(st.get("ta_platinums", 0))
        clean_ring = int(st.get("clean_ring_laps", 0))

        sp = self.get_active_sponsor_spec()
        lic_disc = float(sp["perks"].get("license_disc", 0.0)) if sp else 0.0
        sp_name = sp["name"] if sp else ""

        out = []
        for lic in LICENSE_CATALOG:
            name = lic["name"]
            is_owned = name in owned
            prereq = lic.get("prereq")
            prereq_met = (prereq is None) or (prereq in owned)
            reqs = lic.get("reqs") or {}

            checks = []
            if prereq:
                checks.append({"label": f"Hold {prereq}", "met": prereq_met, "val": "Held" if prereq_met else "Missing"})
            if reqs.get("min_level", 1) > 1:
                need = int(reqs["min_level"])
                checks.append({"label": f"Driver Level {need}+", "met": lvl >= need, "val": f"LVL {lvl}/{need}"})
            if reqs.get("min_rating", 0.0) > 0:
                need = float(reqs["min_rating"])
                checks.append({"label": f"Driver Rating >= {need:.1f}★", "met": rating >= need, "val": f"{rating:.1f}★"})
            if "min_ta_or_races" in reqs:
                n_ta, n_rc = reqs["min_ta_or_races"]
                met = (ta_m >= n_ta) or (races >= n_rc)
                checks.append({"label": f"{n_ta}+ TA Medals or {n_rc}+ Races", "met": met, "val": f"{ta_m} TA / {races} Races"})
            if "min_clean_ring_laps" in reqs:
                need = int(reqs["min_clean_ring_laps"])
                checks.append({"label": f"{need}+ Clean Nordschleife Laps (<5% dmg)", "met": clean_ring >= need, "val": f"{clean_ring}/{need}"})
            if "min_podiums" in reqs:
                need = int(reqs["min_podiums"])
                checks.append({"label": f"{need}+ Race Podiums", "met": pods >= need, "val": f"{pods}/{need}"})
            if "min_wins" in reqs:
                need = int(reqs["min_wins"])
                checks.append({"label": f"{need}+ Race Wins", "met": wins >= need, "val": f"{wins}/{need}"})
            if "min_ta_golds" in reqs:
                need = int(reqs["min_ta_golds"])
                checks.append({"label": f"{need}+ Gold/Platinum Time Attacks", "met": ta_g >= need, "val": f"{ta_g}/{need}"})
            if "min_ta_platinums" in reqs:
                need = int(reqs["min_ta_platinums"])
                checks.append({"label": f"{need}+ Platinum Time Attack", "met": ta_p >= need, "val": f"{ta_p}/{need}"})

            merit_met = all(c["met"] for c in checks) if checks else True
            base_fee = int(lic["fee"])
            final_fee = round(base_fee * (1.0 - lic_disc)) if base_fee > 0 else 0
            disc_txt = f"{int(round(lic_disc * 100))}% off via {sp_name}" if (base_fee > 0 and lic_disc > 0.0) else ""
            can_buy = (not is_owned) and merit_met and (self.save["balance"] >= final_fee)

            out.append({
                "name": name,
                "short": lic["short"],
                "owned": is_owned,
                "merit_met": merit_met,
                "can_buy": can_buy,
                "base_fee": base_fee,
                "final_fee": final_fee,
                "discount_txt": disc_txt,
                "real_life": lic["real_life"],
                "unlocks": lic["unlocks"],
                "checks": checks,
            })
        return out

    def purchase_license(self, lic_name: str) -> tuple[bool, str]:
        """Purchases an earned racing license after verifying merit, prerequisite, and fee (with Sponsor discount)."""
        st_list = self.get_license_status_list()
        rec = next((x for x in st_list if x["name"] == lic_name), None)
        if not rec:
            return False, "Unknown racing license."
        if rec["owned"]:
            return False, f"You already hold the {lic_name} License."
        if not rec["merit_met"]:
            return False, f"Complete all on-track merit requirements for {lic_name} first."
        fee = int(rec["final_fee"])
        if self.save["balance"] < fee:
            return False, f"Requires {fee:,} EUR registration fee."
        self.save["balance"] = round(self.save["balance"] - fee, 2)
        if fee > 0:
            self.record_tx(-fee, "License fee", "other")
        self.save.setdefault("owned_licenses", ["National C"]).append(lic_name)
        fee_txt = "FREE (Sponsor Covered!)" if fee == 0 else f"-{fee:,} EUR"
        msg = f"LICENSE ISSUED: {lic_name} Racing License obtained ({fee_txt})!"
        self.notify(msg, "ok", True)
        self.refresh_sponsor_offers(notify_new=True)
        self.persist(immediate=True)
        return True, msg

    def _sponsor_req_met(self, sp: dict) -> bool:
        req = sp.get("req") or {}
        rating = self.get_driver_rating()
        if rating < float(req.get("min_rating", 4.5)):
            return False
        if req.get("min_license"):
            cur_r = LICENSE_ORDER.index(self.get_current_license())
            need_r = LICENSE_ORDER.index(req["min_license"])
            if cur_r < need_r:
                return False
        any_of = req.get("any_of") or {}
        if not any_of:
            return True
        st = self.save.get("stats", {})
        checks = {
            "clean_ta": int(st.get("clean_ta", 0)),
            "ta_silvers": int(st.get("ta_silvers", 0)),
            "ta_medals": int(st.get("ta_medals", 0)),
            "ta_golds": int(st.get("ta_golds", 0)),
            "ta_platinums": int(st.get("ta_platinums", 0)),
            "clean_good_races": int(st.get("clean_good_races", 0)),
            "podiums": int(self.save.get("podiums", 0)),
            "wins": int(self.save.get("wins", 0)),
        }
        return any(checks.get(k, 0) >= int(v) for k, v in any_of.items())

    def refresh_sponsor_offers(self, notify_new: bool = False):
        """Scouts up to 3 dynamic sponsor offers matching the player's current form, results & licenses."""
        act_id = (self.save.get("active_sponsor") or {}).get("id")
        prev_ids = set(self.save.get("sponsor_offers") or [])
        eligible = [sp for sp in SPONSOR_CATALOG if sp["id"] != act_id and self._sponsor_req_met(sp)]
        # Pick up to 3 diverse offers prioritizing highest tier per archetype (works/factory, club, parts)
        eligible.sort(key=lambda x: (-x["tier"], x["name"]))
        picked = []
        used_arch = set()
        for sp in eligible:
            if sp["archetype"] not in used_arch:
                picked.append(sp)
                used_arch.add(sp["archetype"])
            if len(picked) >= 3:
                break
        for sp in eligible:
            if len(picked) >= 3:
                break
            if sp not in picked:
                picked.append(sp)
        new_ids = [sp["id"] for sp in picked]
        self.save["sponsor_offers"] = new_ids
        if notify_new:
            fresh = [sp for sp in picked if sp["id"] not in prev_ids]
            if fresh:
                top = fresh[0]
                self.notify(f"NEW SPONSOR OFFER: {top['name']} ({top['archetype_label']}) — Check Club & Finance > Sponsors!", "ok", True)
                self.maybe_show_tutorial("sponsor_first")

    def _serialize_sponsor(self, sp: dict) -> dict:
        p = sp["perks"]
        chips = []
        if sp.get("loaner_cars"):
            c_names = [CAR_BY_ID[cid]["name"] for cid in sp["loaner_cars"] if cid in CAR_BY_ID]
            chips.append(f"Loaner: {', '.join(c_names[:2])}" + (f" +{len(c_names)-2}" if len(c_names) > 2 else ""))
        if p.get("license_disc", 0) > 0:
            chips.append(f"-{int(round(p['license_disc']*100))}% License Fees")
        if p.get("repair_disc", 0) > 0:
            chips.append(f"-{int(round(p['repair_disc']*100))}% Repairs")
        if p.get("free_tf"):
            chips.append("Free TF Laps")
        if p.get("ta_ring_bonus", 0) > 0:
            chips.append(f"+{int(round(p['ta_ring_bonus']*100))}% TA/Ring Pay")
        if p.get("retainer", 0) > 0:
            chips.append(f"+{p['retainer']:,}€/Race Retainer")
        if p.get("podium_bonus", 0) > 0:
            chips.append(f"+{p['podium_bonus']:,}€ Podium")
        if p.get("driver_split", 1.0) < 1.0:
            chips.append(f"{int(round(p['driver_split']*100))}% Split on Loaner")
        return {
            "id": sp["id"],
            "name": sp["name"],
            "archetype": sp["archetype"],
            "archetype_label": sp["archetype_label"],
            "tier": sp["tier"],
            "duration": sp["duration"],
            "chips": chips,
            "loaner_cars": [CAR_BY_ID[cid]["name"] for cid in sp.get("loaner_cars", []) if cid in CAR_BY_ID],
            "clause_label": sp["clause"]["label"],
            "completion_bonus": sp["completion_bonus"],
            "pitch": sp["pitch"],
        }

    def get_sponsor_state(self) -> dict:
        act = self.save.get("active_sponsor")
        act_out = None
        if isinstance(act, dict) and act.get("id") in SPONSOR_BY_ID:
            sp = SPONSOR_BY_ID[act["id"]]
            base = self._serialize_sponsor(sp)
            base["events_done"] = int(act.get("events_done", 0))
            base["target_hits"] = int(act.get("target_hits", 0))
            base["target_needed"] = int(sp["clause"].get("target", 0))
            act_out = base
        offers_out = [
            self._serialize_sponsor(SPONSOR_BY_ID[oid])
            for oid in (self.save.get("sponsor_offers") or [])
            if oid in SPONSOR_BY_ID
        ]
        return {"active": act_out, "offers": offers_out}

    def accept_sponsor_offer(self, sp_id: str) -> tuple[bool, str]:
        sp = SPONSOR_BY_ID.get(sp_id)
        if not sp or sp_id not in (self.save.get("sponsor_offers") or []):
            return False, "Sponsor offer is no longer available."
        self.save["active_sponsor"] = {
            "id": sp_id,
            "events_done": 0,
            "target_hits": 0,
            "signed_ts": time.time(),
        }
        self.save["sponsor_id"] = sp_id
        self.refresh_sponsor_offers(notify_new=False)
        msg = f"SPONSOR SIGNED: {sp['name']} ({sp['archetype_label']} · {sp['duration']} events)!"
        self.notify(msg, "ok", True)
        self.persist(immediate=True)
        return True, msg

    def terminate_sponsor(self) -> tuple[bool, str]:
        sp = self.get_active_sponsor_spec()
        if not sp:
            return False, "No active sponsor contract."
        self.save["active_sponsor"] = None
        self.save["sponsor_id"] = "sp_none"
        self.refresh_sponsor_offers(notify_new=False)
        msg = f"SPONSOR ENDED: Left {sp['name']}. New offers available."
        self.notify(msg, "info", True)
        self.persist(immediate=True)
        return True, msg

    def record_sponsor_event(self, event_kind: str, tier: str = "", crash_pct: float = 0.0):
        """Advances active sponsor contract progress, checks target clauses, and pays completion bonuses."""
        act = self.save.get("active_sponsor")
        sp = self.get_active_sponsor_spec()
        if not act or not sp:
            return
        clause = sp["clause"]
        ctype = clause["type"]

        # Crash clause breach check (Parts sponsors)
        if event_kind == "crash":
            if ctype == "max_dmg" and crash_pct >= float(clause.get("max_at_fault_dmg", 15.0)):
                self.save["active_sponsor"] = None
                self.save["sponsor_id"] = "sp_none"
                self.notify(f"SPONSOR DROPPED: {sp['name']} terminated contract after {crash_pct:.0f}% at-fault crash!", "error", True)
                self.refresh_sponsor_offers(notify_new=False)
                self.persist(immediate=True)
            return

        # Parts sponsors count TA, Ring Taxi/Coach, and Races; Club/Works/Factory count Races & Sprints
        counts = (
            (sp["archetype"] == "parts" and event_kind in ("time_attack", "ring_job", "race"))
            or (sp["archetype"] != "parts" and event_kind == "race")
        )
        if not counts:
            return

        act["events_done"] = int(act.get("events_done", 0)) + 1
        if ctype == "race_top_half" and tier in ("win", "podium", "top_half"):
            act["target_hits"] = int(act.get("target_hits", 0)) + 1
        elif ctype == "race_podium" and tier in ("win", "podium"):
            act["target_hits"] = int(act.get("target_hits", 0)) + 1

        if act["events_done"] >= int(sp["duration"]):
            target_need = int(clause.get("target", 0))
            met = (target_need == 0) or (act["target_hits"] >= target_need)
            self.save["active_sponsor"] = None
            self.save["sponsor_id"] = "sp_none"
            if met:
                bonus = int(sp["completion_bonus"])
                net_b, _ = self.credit_earnings(bonus, reason="Sponsor bonus")
                self.notify(f"SPONSOR CONTRACT COMPLETE: {sp['name']} paid +{net_b:,.0f} EUR completion bonus!", "ok", True)
            else:
                self.notify(f"SPONSOR EXPIRED: {sp['name']} target missed ({act['target_hits']}/{target_need}) — no completion bonus.", "amber", True)
            self.refresh_sponsor_offers(notify_new=True)
            self.persist(immediate=True)

    def grant_xp(self, amount: int):
        old_lvl, _, _ = compute_level_from_xp(self.save.get("xp", 0))
        self.save["xp"] = self.save.get("xp", 0) + amount
        new_lvl, _, _ = compute_level_from_xp(self.save["xp"])
        if new_lvl > old_lvl:
            hit_ms = [m for m in LEVEL_MILESTONES if old_lvl < m["level"] <= new_lvl]
            if hit_ms:
                top_m = hit_ms[-1]
                self.notify(
                    f"LEVEL {top_m['level']} MILESTONE ({top_m['title']}): {top_m['unlocks']}!",
                    "ok", True,
                )
            else:
                self.notify(f"LEVEL UP: Now Level {new_lvl} (+8,000 € Bank Credit Limit)!", "ok", True)
            self.refresh_sponsor_offers(notify_new=True)

    def get_loan_credit_limit(self) -> float:
        lvl, _, _ = compute_level_from_xp(self.save.get("xp", 0))
        if lvl >= 20:
            return 200000.0
        return float(15000 + lvl * 8000)

    def get_prestige_pay_mult(self) -> float:
        lvl, _, _ = compute_level_from_xp(self.save.get("xp", 0))
        if lvl >= 20:
            return 1.15
        return 1.00

    def get_level_title(self, lvl: int = None) -> str:
        if lvl is None:
            lvl, _, _ = compute_level_from_xp(self.save.get("xp", 0))
        title = LEVEL_MILESTONES[0]["title"]
        for m in LEVEL_MILESTONES:
            if lvl >= m["level"]:
                title = m["title"]
        return title

    def get_level_milestones_list(self) -> list[dict]:
        lvl, _, _ = compute_level_from_xp(self.save.get("xp", 0))
        next_set = False
        out = []
        for m in LEVEL_MILESTONES:
            un = lvl >= m["level"]
            is_next = (not un) and (not next_set)
            if is_next:
                next_set = True
            out.append({
                "level": m["level"],
                "title": m["title"],
                "credit": m["credit"],
                "unlocks": m["unlocks"],
                "xp_needed": xp_required_for_level(m["level"]),
                "unlocked": un,
                "is_next": is_next,
            })
        return out

    def get_total_debt(self) -> float:
        return round(sum(float(ln.get("remaining", 0.0)) for ln in self.save.get("loans", [])), 2)

    def credit_earnings(self, gross_amount: float, reason: str = "Earnings") -> tuple[float, float]:
        """Credits job/race/TT earnings and automatically applies 25% toward active bank/finance loans."""
        gross = round(max(0.0, float(gross_amount)), 2)
        if gross <= 0.0:
            return 0.0, 0.0
        loans = self.save.get("loans", [])
        paid_total = 0.0
        if loans:
            garnish_budget = round(gross * 0.25, 2)
            remaining_loans = []
            for ln in loans:
                rem = float(ln.get("remaining", 0.0))
                if garnish_budget > 0.01 and rem > 0.01:
                    pay = round(min(rem, garnish_budget), 2)
                    rem = round(rem - pay, 2)
                    ln["remaining"] = rem
                    garnish_budget = round(garnish_budget - pay, 2)
                    paid_total = round(paid_total + pay, 2)
                if rem > 0.5:
                    remaining_loans.append(ln)
                else:
                    self.add_log(f"LOAN PAID OFF: {ln['label']} settled in full!")
            self.save["loans"] = remaining_loans
        net = round(gross - paid_total, 2)
        self.save["balance"] = round(self.save["balance"] + net, 2)
        self.save["stats"]["total_earned"] = round(self.save["stats"].get("total_earned", 0.0) + gross, 2)
        self.session_earned = round(getattr(self, "session_earned", 0.0) + net, 2)
        self.record_tx(net, reason, "earn")
        return net, paid_total

    def bill_tf_gate_ticket(self) -> str:
        """Pay-per-lap Nordschleife TF Gate fee: 30 EUR/lap (or 0 EUR when covered by an active Club/RAVENOL sponsor)."""
        sp = self.get_active_sponsor_spec()
        if sp and sp["perks"].get("free_tf"):
            return f"Sponsor Covered ({sp['name']} · 0 EUR)"
        self.save["balance"] = round(self.save["balance"] - 30.0, 2)
        self.record_tx(-30.0, "TF Gate ticket", "other")
        return "-30 EUR TF Gate ticket"

    def abort_btg_lap(self, reason: str = "Aborted by driver") -> tuple[bool, str]:
        """Aborts the active Nordschleife BTG lap cleanly without recording a time."""
        if not self.save.get("tf_active_run"):
            return False, "No active BTG lap."
        self.save["tf_active_run"] = None
        self._btg_tf_park_since = 0.0
        self._btg_last_pos = None
        self._tf_last_auto_lap_ts = time.time() - 95.0  # allow quick retry after ~25s once back at Bridge
        msg = f"BTG LAP ABORTED ({reason})."
        self.notify(msg, "amber", True)
        self.persist(immediate=True)
        return True, msg

    def charge_tf_lap_and_start(self, car_id: str) -> str:
        """Starts a Nordschleife BTG lap, using Season Pass, prepaid ticket, or auto-billing 30 EUR."""
        fee_note = self.bill_tf_gate_ticket()
        msg = f"NORDSCHLEIFE TF LAP STARTED ({fee_note})."
        self.save["tf_active_run"] = {"start_ts": time.time(), "car_id": car_id or "unknown", "lap_driven_km": 0.0}
        self._btg_tf_park_since = 0.0
        self._btg_last_pos = None
        self.notify(msg, "info", True)
        self.persist(immediate=True)
        return msg

    def get_owned_car_effective_specs(self, oc: dict) -> dict:
        base = CAR_BY_ID.get(oc["car_id"], {"name": oc["car_id"], "cargo": "small", "seats": 2, "legal": True, "race_class": "none", "price": 20000})
        trim_name = oc.get("trim_name", "Standard Factory Spec")
        paint = oc.get("paint_color", "Factory Solid")
        mods = oc.get("mods", [])

        seats = base["seats"]
        if any(k in trim_name for k in ("Clubsport", "Weissach", "Track Pack")):
            seats = max(2, seats - 2) if seats >= 4 else seats
        if "interior_strip" in mods and seats > 2:
            seats = 2
        if "interior_touring" in mods and base["legal"] and seats < 4:
            seats = 4

        cargo_rank = CARGO_RANK[base["cargo"]]
        if "cargo_roofbox" in mods and base["legal"] and cargo_rank < 2:
            cargo_rank += 1

        mod_value = len(mods) * 2000.0 + oc.get("workshop_spend", 0.0)
        odo = oc.get("odometer_km", 0.0)
        wear = oc.get("wear_pct", 0.0)
        dmg_pct = oc.get("damage_pct", 0.0)
        crashes = oc.get("crashes", 0)
        # Clean 2-factor resale: 65% base value minus mileage & current damage (floored at 35%)
        depreciation = max(0.35, 0.65 - (odo * 0.0002) - (dmg_pct * 0.0025))
        resale = round((oc.get("purchase_price", base["price"]) + mod_value) * depreciation)

        v_name = oc.get("variant_name", "")
        spec_lbl = format_variant_trim(v_name, trim_name) if v_name else trim_name
        return {
            "name": f"{base['name']} [{spec_lbl}]",
            "short_name": base["name"],
            "variant_name": v_name or "Standard",
            "trim_name": trim_name,
            "paint_color": clean_paint_name(paint),
            "mech_preset": format_mech_preset(oc.get("mech_preset", "")),
            "workshop_spend": round(oc.get("workshop_spend", 0.0)),
            "workshop_history": oc.get("workshop_history", [])[-4:],
            "cargo": RANK_TO_CARGO[cargo_rank],
            "seats": seats,
            "legal": base["legal"],
            "race_class": base.get("race_class", "none"),
            "tire": oc.get("equipped_tire", "eco"),
            "owned_tires": oc.get("owned_tires", ["eco"]),
            "mods": mods,
            "odometer_km": round(odo, 1),
            "wear_pct": round(wear, 1),
            "damage_pct": round(dmg_pct, 1),
            "crashes": crashes,
            "resale": resale
        }

    def get_active_vehicle_info(self, tel: TelemetryState = None):
        job = self.save.get("active_job")
        shm_matched = (
            match_catalog_car_from_shm(tel.car_model)
            if (tel and tel.connected and tel.car_model and tel.car_model != "Not Connected")
            else None
        )
        # 1. Active Car Delivery / Ring Coach Client Car (once picked up OR as soon as sitting in that car in SHM!)
        if job and job.get("kind") in ("car_delivery", "tf_client_car"):
            in_target_shm = bool(shm_matched and shm_matched["id"] == job.get("delivery_car_id"))
            if job.get("stage") != "pickup" or in_target_shm:
                is_client = (job.get("kind") == "tf_client_car")
                spec = CAR_BY_ID.get(job["delivery_car_id"], {"name": job["delivery_car_name"], "cargo": "none", "seats": 2, "legal": True})
                vt_txt = format_variant_trim(job.get("delivery_variant", ""), job.get("delivery_trim", ""))
                v_suffix = f" ({vt_txt})" if (job.get("delivery_variant") or job.get("delivery_trim")) else ""
                return {
                    "mode": "client" if is_client else "delivery",
                    "status_tag": "CLIENT CAR" if is_client else "DELIVERY CAR",
                    "name": f"{spec['name']}{v_suffix}",
                    "short_name": spec["name"],
                    "car_id": job["delivery_car_id"],
                    "cargo": spec["cargo"],
                    "seats": spec["seats"],
                    "legal": spec["legal"],
                    "tire": "sport",
                    "wear_pct": 0.0,
                    "damage_pct": round(max(0.0, 100.0 - float(job.get("car_condition", 100.0))), 1),
                    "odometer_km": 0.0,
                }

        # 2. Circuit Race Works Team Loaner or Arrive & Drive Race Rental (unowned car in session_type == 2 or non-Eifel circuit)
        if tel and tel.connected and (tel.session_type == 2 or not self.is_on_eifel_map(tel)) and shm_matched:
            owned_m = next((c for c in self.save["owned_cars"] if c["car_id"] == shm_matched["id"]), None)
            if not owned_m:
                sp = self.get_active_sponsor_spec()
                is_works = bool(sp and shm_matched["id"] in (sp.get("loaner_cars") or []))
                return {
                    "mode": "works" if is_works else "race_rental",
                    "status_tag": "WORKS SEAT" if is_works else "RACE RENTAL",
                    "name": shm_matched["name"],
                    "short_name": shm_matched["name"],
                    "car_id": shm_matched["id"],
                    "cargo": shm_matched.get("cargo", "none"),
                    "seats": shm_matched.get("seats", 1),
                    "legal": shm_matched.get("legal", False),
                    "tire": "slick",
                    "rent_per_min": int(shm_matched.get("rent", 0)),
                    "accrued_rent": 0.0,
                    "wear_pct": 0.0,
                    "damage_pct": round(float(tel.total_damage) * 100.0, 1),
                    "odometer_km": 0.0,
                }

        # 3. Active Free Roam Auto-Rental (or unowned live SHM car in Free Roam)
        rental = self.save.get("active_rental")
        if rental:
            spec = CAR_BY_ID.get(rental["car_id"], {"name": rental["name"], "cargo": "small", "seats": 2, "legal": True})
            rpm = int(rental.get("rent_per_min", spec.get("rent", 0)))
            el_s = float(rental.get("elapsed_sec", 0.0))
            acc_r = round(float(rental.get("accrued_rent", 0.0)))
            r_tag = f"RENTAL · {format_mmss(el_s)} · {acc_r:,} €" if el_s >= 5.0 else f"RENTAL · {rpm} €/MIN"
            return {
                "mode": "rental",
                "status_tag": r_tag,
                "name": spec["name"],
                "short_name": spec["name"],
                "car_id": rental["car_id"],
                "cargo": spec["cargo"],
                "seats": spec["seats"],
                "legal": spec["legal"],
                "tire": rental.get("equipped_tire", "sport"),
                "rent_per_min": rpm,
                "elapsed_sec": round(el_s, 1),
                "accrued_rent": acc_r,
                "wear_pct": 0.0,
                "damage_pct": round(rental.get("damage_pct", 0.0), 1),
                "odometer_km": 0.0,
            }
        if shm_matched:
            owned_m = next((c for c in self.save["owned_cars"] if c["car_id"] == shm_matched["id"]), None)
            if not owned_m:
                rpm = int(shm_matched.get("rent", 0))
                return {
                    "mode": "rental",
                    "status_tag": f"RENTAL · {rpm} €/MIN",
                    "name": shm_matched["name"],
                    "short_name": shm_matched["name"],
                    "car_id": shm_matched["id"],
                    "cargo": shm_matched.get("cargo", "small"),
                    "seats": shm_matched.get("seats", 2),
                    "legal": shm_matched.get("legal", True),
                    "tire": "sport",
                    "rent_per_min": rpm,
                    "accrued_rent": 0.0,
                    "wear_pct": 0.0,
                    "damage_pct": round(float(tel.total_damage) * 100.0, 1) if tel else 0.0,
                    "odometer_km": 0.0,
                }

        # 4. Active Owned Car
        uid = self.save.get("active_car_uid")
        for oc in self.save["owned_cars"]:
            if oc["uid"] == uid:
                eff = self.get_owned_car_effective_specs(oc)
                eff["mode"] = "owned"
                eff["status_tag"] = "OWNED"
                eff["uid"] = uid
                eff["car_id"] = oc["car_id"]
                eff["garage_id"] = oc["garage_id"]
                return eff
        return None

    def get_active_target(self):
        job = self.save.get("active_job")
        if job:
            if job.get("stage", "pickup") == "pickup":
                return (f"PICKUP: {job['origin_name']}", job["origin_x"], job["origin_z"], "#10B981")
            return (f"DROP-OFF: {job['dest_name']}", job["dest_x"], job["dest_z"], "#E60012")
        return None

    def update_proximity(self, x: float, z: float):
        self.current_garage = None
        best_name = "Touristenfahrten"
        best_dist = 999999.0

        for g in self.garages:
            dist = math.hypot(x - g["x"], z - g["z"])
            if dist < best_dist:
                best_dist = dist
                best_name = g["name"]
            if dist <= g.get("radius", 65.0):
                if not self.current_garage or dist < self.current_garage[1]:
                    self.current_garage = (g, dist)

        # Pick the CLOSEST matching zone, giving active service venues (Restaurant, Hotel, Gas Station)
        # priority over passive Meeting Points / POIs and a generous 95m parking-lot radius!
        service_types = ("Restaurant", "Hotel", "Gas Station")
        best_service = None
        best_other = None
        for zn in self.zones:
            dist = math.hypot(x - zn["x"], z - zn["z"])
            if dist < best_dist:
                best_dist = dist
                best_name = zn["name"]
            is_svc = zn.get("type") in service_types
            eff_rad = max(float(zn.get("radius", 65.0)), 95.0) if is_svc else float(zn.get("radius", 65.0))
            if dist <= eff_rad:
                if is_svc:
                    if not best_service or dist < best_service[1]:
                        best_service = (zn, dist)
                else:
                    if not best_other or dist < best_other[1]:
                        best_other = (zn, dist)

        self.current_zone = best_service or best_other
        self.nearest_poi = (best_name, best_dist)

    def _handle_live_car_and_tyre_telemetry(self, tel: TelemetryState):
        if not tel.connected or not tel.car_model or tel.car_model == "Not Connected":
            return

        # 1. Detect in-game car switch
        if tel.car_model != self.last_shm_car:
            self.last_shm_car = tel.car_model
            self.last_coords = None  # Switching cars in garage shouldn't trigger teleport tow fee
            self._last_car_swap_ts = time.time()
            self.last_fuel = None    # Switching cars shouldn't bill fuel tank size differences
            self._parked_entry_fuel = None
            matched = match_catalog_car_from_shm(tel.car_model)
            job = self.save.get("active_job")

            if matched:
                self.touch_car_collection(matched["id"], notify_new=True)
                # Ignore if this is the customer/client car for an active Car Delivery or TF Client Car Lap
                if job and job.get("kind") in ("car_delivery", "tf_client_car") and job.get("delivery_car_id") == matched["id"]:
                    if self.save.get("active_rental"):
                        self.settle_active_rental("RENTAL SETTLED")
                    self.unpaid_rental_lock = False
                    if job.get("stage", "pickup") == "pickup":
                        ox, oz = float(job.get("origin_x", 0.0)), float(job.get("origin_z", 0.0))
                        cur_ok = math.hypot(tel.coords[0], tel.coords[2]) > 10.0 and math.hypot(tel.coords[0] - ox, tel.coords[2] - oz) <= 350.0
                        prev_c = getattr(self, "_last_valid_coords", None)
                        prev_ok = prev_c is not None and math.hypot(prev_c[0] - ox, prev_c[1] - oz) <= 350.0
                        if cur_ok or prev_ok:
                            job["swapped_at_origin"] = True
                            self.persist(immediate=True)
                    return

                owned_match = next((c for c in self.save["owned_cars"] if c["car_id"] == matched["id"]), None)
                if owned_match:
                    self.unpaid_rental_lock = False
                    if self.save.get("active_rental"):
                        self.settle_active_rental("RENTAL ENDED")
                    self.save["active_car_uid"] = owned_match["uid"]
                    self.persist(immediate=True)
                else:
                    # During Circuit Races or any non-Eifel circuit (Mount Panorama, Suzuka, etc.),
                    # NEVER start per-minute Free Roam rent — Works Team seats are free & Arrive & Drive settles on finish!
                    if tel.session_type == 2 or not self.is_on_eifel_map(tel):
                        if self.save.get("active_rental"):
                            self.settle_active_rental("FREE-ROAM RENTAL SETTLED")
                        self.unpaid_rental_lock = False
                        return
                    # Switching from one rental to another -> settle the previous rental first!
                    cur_r = self.save.get("active_rental")
                    if cur_r and cur_r.get("car_id") != matched["id"]:
                        self.settle_active_rental("RENTAL SETTLED")
                    # Unowned car entered in Eifel free-roam garage -> Auto-Rent (silently accrued, billed once at end!)
                    rate = matched["rent"]
                    if self.save["balance"] < rate:
                        self.unpaid_rental_lock = True
                        self.notify(
                            f"INSUFFICIENT FUNDS TO RENT {matched['name']} ({rate} EUR/min) — Switch back to an owned car!",
                            "error", True
                        )
                    else:
                        self.unpaid_rental_lock = False
                        now = time.time()
                        free_s = max(0.0, float(self.bal("test_drive_free_sec") or 600.0))
                        free_min = int(round(free_s / 60.0))
                        self.save["active_rental"] = {
                            "car_id": matched["id"],
                            "name": matched["name"],
                            "rent_per_min": rate,
                            "elapsed_sec": 0.0,
                            "free_sec": free_s,
                            "accrued_rent": 0.0,
                            "start_ts": now,
                            "last_billed_ts": now,
                            "equipped_tire": "sport",
                            "damage_pct": 0.0,
                            "trial_ended_notified": False,
                        }
                        if not self.save.get("owned_cars"):
                            self.notify(
                                f"FREE {free_min}-MIN TEST DRIVE: {matched['name']}! Open Dealership to buy your first car before rent ({rate} €/min) begins.",
                                "ok", True,
                            )
                        else:
                            self.notify(
                                f"FREE {free_min}-MIN TEST DRIVE: {matched['name']} ({rate} €/min after trial, billed at end).",
                                "ok", True,
                            )
                        self.persist(immediate=True)

    def _handle_garage_refuel_telemetry(self, tel: TelemetryState):
        """Snapshots pre-stop fuel when entering garage/pits and bills net liters added ONLY after leaving."""
        if not tel.connected:
            return
        if tel.speed_kmh < 5.0:
            if self._parked_entry_fuel is None:
                # Capture fuel level just before stopping/entering garage (if AC EVO auto-topped on entry)
                if self.last_fuel is not None and self.last_fuel > 0.0:
                    self._parked_entry_fuel = min(self.last_fuel, tel.fuel) if tel.fuel > 0.0 else self.last_fuel
                elif tel.fuel > 0.0:
                    self._parked_entry_fuel = tel.fuel
        elif tel.speed_kmh >= 12.0 and self._parked_entry_fuel is not None:
            delta_fuel = tel.fuel - self._parked_entry_fuel
            self._parked_entry_fuel = None
            if 0.5 <= delta_fuel <= 120.0:
                rate = float(self.bal("fuel_price_per_liter"))
                cost = round(delta_fuel * rate, 2)
                now_f = time.time()
                near_event_fuel = bool(
                    self.active_event is not None
                    or (now_f - float(getattr(self, "_last_event_end_ts", 0.0)) <= 30.0)
                    or self.pending_event_receipt is not None
                )
                self.save["balance"] = round(self.save["balance"] - cost, 2)
                self.record_tx(
                    -cost, "Fuel", "fuel",
                    items=[(f"Refuel {delta_fuel:.1f} L @ {rate:.2f} €/L", cost)],
                    show_receipt=not near_event_fuel,
                    title="FUEL RECEIPT",
                )
                if near_event_fuel:
                    per_f = self.pending_event_receipt
                    if per_f is not None:
                        per_f.setdefault("lines", []).append({"label": f"Fuel ({delta_fuel:.1f} L)", "amount": f"-{cost:,.0f} €", "pos": False})
                        per_f["net_total"] = round(float(per_f.get("net_total", 0.0)) - cost, 2)
                    else:
                        self._deferred_event_fuel = round(float(self._deferred_event_fuel or 0.0) + cost, 2)
                else:
                    self.notify(
                        f"REFUEL BILLED: +{delta_fuel:.1f} L added -> -{cost:.2f} EUR.",
                        "info", True
                    )
                self.persist(immediate=True)
        if tel.fuel > 0.0:
            self.last_fuel = tel.fuel

    def get_game_gps_target(self) -> dict | None:
        """Resolves AC EVO's active in-game GPS destination ([gameface] Navigate to poi) against all Garages, POIs & Time Attacks."""
        nt = getattr(self.paintshop_watcher, "nav_target", None)
        if not nt:
            return None

        def _norm(s: str) -> str:
            s = (s or "").replace("ß", "ss").replace("ẞ", "ss")
            s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
            s = s.replace("centre", "center")
            return re.sub(r"[^a-z0-9]+", " ", s).strip()

        def _compact(s: str) -> str:
            return _norm(s).replace(" ", "")

        raw_name = (nt.get("name") or "").strip()
        raw_id = (nt.get("poi_id") or "").strip()
        n_name = _norm(raw_name)
        c_name = _compact(raw_name)
        n_id = _norm(raw_id)

        all_locs = (
            [{"name": g["name"], "id": g["id"], "type": "Garage", "x": g["x"], "z": g["z"], "radius": g.get("radius", 70.0)} for g in self.garages]
            + [{"name": z["name"], "id": z["id"], "type": z.get("type", "POI"), "x": z["x"], "z": z["z"], "radius": z.get("radius", 65.0)} for z in self.zones]
            + [{"name": t["name"], "id": t["id"], "type": "Time Attack", "x": t["sx"], "z": t["sz"], "radius": 85.0} for t in TIME_TRIAL_ROUTES]
            + [{"name": sr["name"], "id": sr["id"], "type": "Sprint Race", "x": sr["sx"], "z": sr["sz"], "radius": 85.0} for sr in EIFEL_SPRINT_ROUTES]
        )
        matched = None
        # 1. Exact normalized or compact (punctuation/space-insensitive, handles RING°KARTBAHN vs RING'KARTBAHN & Bundesstraße)
        for loc in all_locs:
            ln = _norm(loc["name"])
            lc = _compact(loc["name"])
            lid = _norm(loc["id"])
            if (n_name and ln == n_name) or (c_name and lc == c_name) or (n_id and lid == n_id):
                matched = loc
                break
        # 2. Substring match (prefer longest matching location name so "Bundesstrasse Tankstelle" doesn't match "Bundesstrasse")
        if matched is None and n_name:
            best_sub = None
            best_len = -1
            for loc in all_locs:
                ln = _norm(loc["name"])
                if ln and (n_name in ln or ln in n_name):
                    # Avoid short generic word hijacking a longer compound name unless lengths are close
                    if len(ln) > best_len:
                        best_len = len(ln)
                        best_sub = loc
            matched = best_sub
        # 3. Fuzzy match (handles in-game typos like "Ring Speed Motosport" & "Kaiser Willhelm Turm")
        if matched is None and c_name and len(c_name) >= 5:
            best_ratio = 0.82
            for loc in all_locs:
                r = difflib.SequenceMatcher(None, c_name, _compact(loc["name"])).ratio()
                if r > best_ratio:
                    best_ratio = r
                    matched = loc

        if matched:
            return {
                "name": matched["name"],
                "type": matched["type"],
                "x": float(matched["x"]),
                "z": float(matched["z"]),
                "radius": float(matched.get("radius", 70.0)),
                "has_coords": True,
            }
        disp_name = raw_name or raw_id
        return {"name": disp_name, "type": "GPS", "x": 0.0, "z": 0.0, "radius": 70.0, "has_coords": False}

    @staticmethod
    def match_eifel_ta_stage(x: float, z: float) -> dict | None:
        """Matches world (x, z) coordinates to the closest official Eifel Time Attack start gate (<= 650 m)."""
        if math.hypot(x, z) < 10.0:
            return None
        best_tt = None
        best_d = 650.0
        for tt in TIME_TRIAL_ROUTES:
            d = math.hypot(x - float(tt["sx"]), z - float(tt["sz"]))
            if d < best_d:
                best_d = d
                best_tt = tt
        return best_tt

    @staticmethod
    def match_eifel_sprint_stage(x: float, z: float) -> dict | None:
        """Matches world (x, z) coordinates to the closest official Eifel Sprint Race start gate (<= 750 m)."""
        if math.hypot(x, z) < 10.0:
            return None
        best_sr = None
        best_d = 750.0
        for sr in EIFEL_SPRINT_ROUTES:
            d = math.hypot(x - float(sr["sx"]), z - float(sr["sz"]))
            if d < best_d:
                best_d = d
                best_sr = sr
        return best_sr

    def record_official_btg_lap(self, lap_sec: float, car_id: str, tel: TelemetryState = None, source: str = "official"):
        """Records an official Nordschleife BTG lap across all cars (Free Roam TF, Ring Taxi, or Ring Coach)."""
        now = time.time()
        if lap_sec < 280.0 or lap_sec > 1800.0:
            return
        if now - getattr(self, "_last_btg_record_ts", 0.0) < 30.0:
            return
        self._last_btg_record_ts = now
        lap_r = round(float(lap_sec), 2)
        cid = car_id or "unknown"
        recs = self.save.setdefault("tf_records", {})
        prev = recs.get(cid)
        is_pb = prev is None or lap_r < float(prev)
        if is_pb:
            recs[cid] = lap_r
        self.touch_car_collection(cid, btg_sec=lap_r)
        lap_str = f"{int(lap_r // 60)}:{lap_r % 60:05.2f}"

        # Lock official BTG time onto active Ring Taxi / Ring Coach job so it uses official timing instead of gate-to-parking!
        job = self.save.get("active_job")
        if job and job.get("kind") in ("tf_taxi", "tf_client_car") and job.get("stage") in ("ready", "dropoff"):
            job["official_btg_sec"] = lap_r
            job["stage"] = "dropoff"
            self.notify(f"OFFICIAL BTG CLOCKED: {lap_str} — Pull into Touristenfahrten Exit to finish!", "ok", True)
            self.persist(immediate=True)
            return

        # Complete free-roam BTG run (or record unprompted Nordschleife lap!)
        clean_btg = (float(tel.total_damage) * 100.0) < 5.0 if (tel and tel.connected) else True
        if clean_btg:
            self.save["stats"]["clean_ring_laps"] = int(self.save["stats"].get("clean_ring_laps", 0)) + 1
        self.save["tf_active_run"] = None
        self._btg_last_pos = None
        if is_pb:
            self.notify(f"NEW BTG RECORD ({source.upper()}): {lap_str}!" + (" (Clean DPN Lap +1)" if clean_btg else ""), "ok", True)
        else:
            self.notify(f"BTG LAP COMPLETE ({source.upper()}): {lap_str}" + (" (Clean DPN Lap +1)" if clean_btg else ""), "ok", True)
        self.refresh_sponsor_offers(notify_new=True)
        self.persist(immediate=True)

    def _handle_motorsport_events(self, tel: TelemetryState, dispatch_mgr):
        """Auto-detects AC EVO Time Attacks, Eifel Sprint Races, and Circuit/Daily Races from logs & SHM."""
        now = time.time()
        veh = self.get_active_vehicle_info()
        car_id = veh["car_id"] if veh else (tel.car_model or "unknown")
        car_name = veh["name"] if veh else (tel.car_model or "Active Car")

        # 1. Drain AC EVO log activity events (Time Attack & Sprint Race)
        ev_queue = getattr(self.paintshop_watcher, "activity_events", [])
        if ev_queue:
            batch = list(ev_queue)
            ev_queue.clear()
            for ev_type, payload in batch:
                if ev_type == "activity_debug":
                    self.add_log(f"TA DEBUG: {payload.get('reason', '')}")
                    continue
                if ev_type == "activity_start":
                    kind = payload.get("kind", "time_attack")
                    ev_id = str(payload.get("event_id") or "")
                    # Ignore duplicate activity_start for an already-running event so start_ts never resets mid-stage!
                    if (
                        self.active_event
                        and self.active_event.get("kind") == kind
                        and self.active_event.get("lights_out")
                        and (not ev_id or self.active_event.get("event_id") == ev_id)
                    ):
                        continue
                    near_lbl = self.nearest_poi[0] if self.nearest_poi else "Eifel Stage"
                    sx, sz = payload.get("start_xz") or (tel.coords[0], tel.coords[2])
                    matched_tt = self.match_eifel_ta_stage(sx, sz) if kind == "time_attack" else None
                    matched_sr = self.match_eifel_sprint_stage(sx, sz) if kind == "sprint" else None
                    tt_id = matched_tt["id"] if matched_tt else ""
                    sr_id = matched_sr["id"] if matched_sr else ""
                    if kind == "time_attack":
                        stage_name = matched_tt["name"] if matched_tt else f"Time Attack #{ev_id} ({near_lbl})"
                    else:
                        stage_name = matched_sr["name"] if matched_sr else f"Eifel Sprint ({near_lbl})"
                    self.active_event = {
                        "kind": kind,
                        "event_id": ev_id,
                        "tt_id": tt_id,
                        "sr_id": sr_id,
                        "name": stage_name,
                        "car_id": car_id,
                        "car_name": car_name,
                        "entered_ts": now,
                        "lights_out": False,
                        "start_ts": None,
                        "ta_driven_km": 0.0,
                        "ta_start_km": 0.0,
                        "microsectors": int(payload.get("microsectors", 0)),
                        "race_damage": 0.0,
                        "lb_entries": int(payload.get("lb_entries", 0)),
                        "lb_refs": dict(payload.get("lb_refs") or {}),
                    }
                    stage_ref = matched_tt or matched_sr
                    if stage_ref:
                        dm = self.config.get("world_distance_mult", 1.15)
                        self.active_event["ta_start_km"] = max(
                            0.5, round(ROAD_ROUTER.route_km(float(stage_ref["sx"]), float(stage_ref["sz"]), float(stage_ref["ex"]), float(stage_ref["ez"]), dm), 2)
                        )
                    wr_note = ""
                    if kind == "time_attack" and self.active_event["lb_refs"]:
                        wr_s = min(r["sec"] for r in self.active_event["lb_refs"].values())
                        wr_note = f" (Gold {format_mmss(wr_s * 1.11)} · WR {format_mmss(wr_s)})"
                    lbl_k = "TIME ATTACK" if kind == "time_attack" else "SPRINT RACE"
                    self.notify(f"{lbl_k} DETECTED: {stage_name}{wr_note}", "info", False)
                    if kind == "time_attack":
                        self.maybe_show_tutorial("time_attack_first")
                elif ev_type == "activity_restart":
                    if self.active_event and self.active_event.get("kind") in ("time_attack", "sprint"):
                        if (
                            not payload.get("explicit_restart")
                            and self.active_event.get("lights_out")
                            and float(self.active_event.get("ta_driven_km", 0.0)) >= 0.05
                            and tel.speed_kmh >= 20.0
                        ):
                            continue
                        self.active_event["lights_out"] = False
                        self.active_event["start_ts"] = None
                        self.active_event["entered_ts"] = now
                        self.active_event["ta_driven_km"] = 0.0
                        self.active_event["race_damage"] = 0.0
                        self.active_event["microsectors"] = 0
                        self.active_event["_prev_pos"] = None
                        tt_m = next((t for t in TIME_TRIAL_ROUTES if t["id"] == self.active_event.get("tt_id")), None)
                        if tt_m:
                            dm = self.config.get("world_distance_mult", 1.15)
                            self.active_event["ta_start_km"] = max(
                                0.5, round(ROAD_ROUTER.route_km(float(tt_m["sx"]), float(tt_m["sz"]), float(tt_m["ex"]), float(tt_m["ez"]), dm), 2)
                            )
                    else:
                        # Player hit Restart straight from the Results screen after previous finish cleared active_event
                        kind = payload.get("kind", "time_attack")
                        ev_id = str(payload.get("event_id") or "")
                        sx, sz = payload.get("start_xz") or (tel.coords[0], tel.coords[2])
                        matched_tt = self.match_eifel_ta_stage(sx, sz) if kind == "time_attack" else None
                        near_lbl = self.nearest_poi[0] if self.nearest_poi else "Eifel Stage"
                        stage_name = (matched_tt["name"] if matched_tt else f"Time Attack #{ev_id} ({near_lbl})") if kind == "time_attack" else f"Eifel Sprint ({near_lbl})"
                        self.active_event = {
                            "kind": kind,
                            "event_id": ev_id,
                            "tt_id": matched_tt["id"] if matched_tt else "",
                            "name": stage_name,
                            "car_id": car_id,
                            "car_name": car_name,
                            "entered_ts": now,
                            "lights_out": False,
                            "start_ts": None,
                            "ta_driven_km": 0.0,
                            "ta_start_km": 0.0,
                            "microsectors": 0,
                            "race_damage": 0.0,
                            "lb_entries": int(payload.get("lb_entries", 0)),
                            "lb_refs": dict(payload.get("lb_refs") or {}),
                        }
                        if matched_tt:
                            dm = self.config.get("world_distance_mult", 1.15)
                            self.active_event["ta_start_km"] = max(
                                0.5, round(ROAD_ROUTER.route_km(float(matched_tt["sx"]), float(matched_tt["sz"]), float(matched_tt["ex"]), float(matched_tt["ez"]), dm), 2)
                            )
                elif ev_type == "activity_go":
                    if self.active_event and self.active_event.get("kind") in ("time_attack", "sprint"):
                        if not self.active_event.get("lights_out"):
                            self.active_event["lights_out"] = True
                            self.active_event["start_ts"] = float(payload.get("ts", now))
                            self.active_event["ta_driven_km"] = 0.0
                            self.active_event["race_damage"] = 0.0
                            if tel.connected and tel.fuel > 0.0 and self._event_start_fuel is None:
                                self._event_start_fuel = float(tel.fuel)
                            if tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                                self.active_event["start_pos"] = (float(tel.coords[0]), float(tel.coords[2]))
                                self.active_event["_prev_pos"] = (float(tel.coords[0]), float(tel.coords[2]))
                            if self.active_event.get("tt_id") and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                                tt_m = next((t for t in TIME_TRIAL_ROUTES if t["id"] == self.active_event["tt_id"]), None)
                                if tt_m:
                                    dm = self.config.get("world_distance_mult", 1.15)
                                    self.active_event["ta_start_km"] = max(
                                        0.5, round(ROAD_ROUTER.route_km(tel.coords[0], tel.coords[2], float(tt_m["ex"]), float(tt_m["ez"]), dm), 2)
                                    )
                elif ev_type == "session_restart":
                    if self.active_event and self.active_event.get("kind") == "circuit_race":
                        self.active_event["lights_out"] = False
                        self.active_event["start_ts"] = None
                        self.active_event["ta_driven_km"] = 0.0
                        self.active_event["race_damage"] = 0.0
                elif ev_type == "session_go":
                    if self.active_event and self.active_event.get("kind") == "circuit_race":
                        self.active_event["lights_out"] = True
                        self.active_event["start_ts"] = float(payload.get("ts", now))
                        self.active_event["ta_driven_km"] = 0.0
                        self.active_event["race_damage"] = 0.0
                elif ev_type == "time_attack_finish":
                    ev_run = dict(self.active_event or {})
                    if not ev_run.get("tt_id"):
                        sx, sz = payload.get("start_xz") or (tel.coords[0], tel.coords[2])
                        m_tt = self.match_eifel_ta_stage(sx, sz)
                        if m_tt:
                            ev_run["tt_id"] = m_tt["id"]
                            ev_run["name"] = m_tt["name"]
                    ev_run.update({
                        "kind": "time_attack",
                        "event_id": str(payload.get("event_id") or ev_run.get("event_id") or "ta"),
                        "finish_sec": float(payload.get("finish_sec", 0.0)),
                        "was_pb": bool(payload.get("was_pb", False)),
                        "lb_entries": max(int(payload.get("lb_entries", 0)), int(ev_run.get("lb_entries", 0))),
                        "lb_refs": dict(payload.get("lb_refs") or ev_run.get("lb_refs") or {}),
                        "car_id": ev_run.get("car_id") or car_id,
                        "car_name": ev_run.get("car_name") or car_name,
                        "race_damage": float(ev_run.get("race_damage", 0.0)),
                    })
                    if not ev_run.get("name"):
                        ev_run["name"] = f"Time Attack #{ev_run['event_id']}"
                    dispatch_mgr.score_time_attack_run(ev_run)
                    self._last_event_end_ts = now
                    self.active_event = None
                elif ev_type == "sprint_finish":
                    ev_run = dict(self.active_event or payload)
                    if not ev_run.get("sr_id"):
                        sx_s, sz_s = payload.get("start_xz") or (tel.coords[0], tel.coords[2])
                        m_sr = self.match_eifel_sprint_stage(sx_s, sz_s)
                        if m_sr:
                            ev_run["sr_id"] = m_sr["id"]
                            ev_run["name"] = m_sr["name"]
                    self.pending_race_claim = {
                        "ts": now,
                        "kind": "sprint",
                        "sr_id": ev_run.get("sr_id") or "",
                        "name": ev_run.get("name") or "Eifel Sprint Race",
                        "car_id": ev_run.get("car_id") or car_id,
                        "car_name": ev_run.get("car_name") or car_name,
                        "race_damage": float(ev_run.get("race_damage", 0.0)),
                    }
                    self._last_event_end_ts = now
                    self.active_event = None
                    self.notify("SPRINT RACE COMPLETE — Claim your Top Half / Podium / Win prize!", "ok", False)
                elif ev_type == "btg_lap_complete":
                    lap_s = float(payload.get("lap_sec", 0.0))
                    if lap_s >= 280.0:
                        self.record_official_btg_lap(lap_s, car_id, tel, source="official")
                elif ev_type == "activity_exit":
                    if self.active_event and self.active_event.get("kind") in ("time_attack", "sprint"):
                        self._last_event_end_ts = now
                        self.active_event = None

        # Keep live leaderboard refs, microsectors, lights-out fallback & stage match synced onto active Time Attack / Sprint
        if self.active_event and self.active_event.get("kind") in ("time_attack", "sprint"):
            live_act = getattr(self.paintshop_watcher, "active_activity", None)
            if live_act:
                if live_act.get("lb_refs"):
                    merged_refs = dict(self.active_event.get("lb_refs") or {})
                    merged_refs.update(live_act["lb_refs"])
                    self.active_event["lb_refs"] = merged_refs
                if live_act.get("lb_entries", 0) > self.active_event.get("lb_entries", 0):
                    self.active_event["lb_entries"] = int(live_act["lb_entries"])
                if live_act.get("microsectors", 0) > self.active_event.get("microsectors", 0):
                    self.active_event["microsectors"] = int(live_act["microsectors"])
                if live_act.get("lights_out") and not self.active_event.get("lights_out"):
                    self.active_event["lights_out"] = True
                    self.active_event["start_ts"] = float(live_act.get("start_ts") or now)
                if self.active_event.get("kind") == "time_attack" and not self.active_event.get("tt_id") and live_act.get("start_xz"):
                    m_tt = self.match_eifel_ta_stage(*live_act["start_xz"])
                    if m_tt:
                        self.active_event["tt_id"] = m_tt["id"]
                        self.active_event["name"] = m_tt["name"]
                        dm = self.config.get("world_distance_mult", 1.15)
                        self.active_event["ta_start_km"] = max(
                            0.5, round(ROAD_ROUTER.route_km(float(m_tt["sx"]), float(m_tt["sz"]), float(m_tt["ex"]), float(m_tt["ez"]), dm), 2)
                        )
            # Telemetry teleport-back-to-start restart fallback (resets timer & distance even if AC EVO omits a restart log line)
            if tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                cur_xz = (float(tel.coords[0]), float(tel.coords[2]))
                prev_xz = self.active_event.get("_prev_pos")
                start_xz = self.active_event.get("start_pos")
                if not start_xz and self.active_event.get("tt_id"):
                    tt_m0 = next((t for t in TIME_TRIAL_ROUTES if t["id"] == self.active_event["tt_id"]), None)
                    if tt_m0:
                        start_xz = (float(tt_m0["sx"]), float(tt_m0["sz"]))
                if (
                    self.active_event.get("lights_out")
                    and prev_xz is not None
                    and start_xz is not None
                    and float(self.active_event.get("ta_driven_km", 0.0)) >= 0.25
                ):
                    jump_d = math.hypot(cur_xz[0] - prev_xz[0], cur_xz[1] - prev_xz[1])
                    d_to_start = math.hypot(cur_xz[0] - start_xz[0], cur_xz[1] - start_xz[1])
                    if jump_d > 200.0 and d_to_start <= 45.0 and tel.speed_kmh < 5.0:
                        self.active_event["lights_out"] = False
                        self.active_event["start_ts"] = None
                        self.active_event["entered_ts"] = now
                        self.active_event["ta_driven_km"] = 0.0
                        self.active_event["race_damage"] = 0.0
                        self.active_event["microsectors"] = 0
                        if live_act:
                            live_act["lights_out"] = False
                            live_act["start_ts"] = None
                self.active_event["_prev_pos"] = cur_xz

            # Fallback if a rolling-start TA/Sprint didn't emit red-light phases: arm timer once car accelerates >= 12 km/h
            if (
                not self.active_event.get("lights_out")
                and tel.connected and not tel.is_paused
                and tel.speed_kmh >= 12.0
                and (now - float(self.active_event.get("entered_ts", now)) >= 3.0)
            ):
                self.active_event["lights_out"] = True
                self.active_event["start_ts"] = now
                self.active_event["ta_driven_km"] = 0.0
                if math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                    self.active_event["start_pos"] = (float(tel.coords[0]), float(tel.coords[2]))

        # 1b. Official AC EVO SHM BTG Lap Capture (reads SPageFileGraphic iLastTime / completedLaps on Nordschleife!)
        if tel.connected and tel.session_type != 2 and self.active_event is None:
            l_cnt = int(getattr(tel, "completed_laps", 0))
            l_sec = float(getattr(tel, "last_lap_sec", 0.0))
            if l_sec >= 280.0 and l_sec <= 1800.0 and (
                (l_cnt > self._last_shm_btg_laps and l_cnt > 0)
                or (abs(l_sec - self._last_shm_btg_time) >= 0.05 and l_sec != self._last_shm_btg_time)
            ):
                if self._last_shm_btg_time > 0.0 or l_cnt > self._last_shm_btg_laps:
                    self.record_official_btg_lap(l_sec, car_id, tel, source="official")
                self._last_shm_btg_laps = max(self._last_shm_btg_laps, l_cnt)
                self._last_shm_btg_time = l_sec
            elif l_cnt < self._last_shm_btg_laps:
                self._last_shm_btg_laps = l_cnt
                self._last_shm_btg_time = l_sec

        # 2. Auto-detect Circuit / Daily Races via SHM session_type == 2 ("race")
        if tel.connected and tel.session_type == 2:
            if not self.active_event or self.active_event.get("kind") != "circuit_race":
                raw_t = re.sub(r"^(ks_|ac_|evo_)", "", (tel.track or "Circuit").strip(), flags=re.I)
                trk = re.sub(r"[_-]+", " ", raw_t).strip().title() or "Circuit"
                matched_c = match_catalog_car_from_shm(tel.car_model)
                rc_id = matched_c["id"] if matched_c else car_id
                rc_name = matched_c["name"] if matched_c else car_name
                req_lic = dispatch_mgr.infer_session_license(rc_id, tel.track or "")
                cur_lic = self.get_current_license()
                has_lic = LICENSE_ORDER.index(cur_lic) >= LICENSE_ORDER.index(req_lic)
                self.active_event = {
                    "kind": "circuit_race",
                    "event_id": f"race_{int(now)}",
                    "track": trk,
                    "name": f"{trk} Race",
                    "car_id": rc_id,
                    "car_name": rc_name,
                    "req_license": req_lic,
                    "unofficial": not has_lic,
                    "start_ts": now,
                    "race_damage": 0.0,
                }
                if has_lic:
                    self.notify(f"RACE DETECTED: {trk} ({rc_name}) — Finish to claim purse!", "info", False)
                else:
                    self.notify(
                        f"UNOFFICIAL RACE: {trk} ({rc_name}) — Requires {req_lic} for career payouts (Practice XP only).",
                        "amber", False
                    )
        elif self.active_event and self.active_event.get("kind") == "circuit_race":
            # Left a race session after >= 60s -> official claim OR unofficial practice log
            dur_s = now - float(self.active_event.get("start_ts", now))
            if dur_s >= 60.0:
                if self.active_event.get("unofficial"):
                    req_l = self.active_event.get("req_license") or "Higher License"
                    self.grant_xp(40)
                    hist = self.save.setdefault("event_history", [])
                    hist.insert(0, {
                        "ts": now,
                        "kind": "circuit_race",
                        "track": self.active_event.get("track") or self.active_event.get("name") or "Circuit",
                        "name": self.active_event.get("name") or "Circuit Race",
                        "car": self.active_event.get("car_name") or car_name,
                        "result": "UNOFFICIAL",
                        "detail": f"Need {req_l} · Practice XP only",
                        "payout": 0,
                        "xp": 40,
                    })
                    self.save["event_history"] = hist[:20]
                    self.notify(
                        f"UNOFFICIAL RACE COMPLETE — Requires {req_l} for prize money & podiums (+40 Practice XP).",
                        "amber", True
                    )
                    self.persist(immediate=True)
                else:
                    self.pending_race_claim = {
                        "ts": now,
                        "kind": "circuit_race",
                        "track": self.active_event.get("track") or self.active_event.get("name") or "Circuit",
                        "name": self.active_event.get("name") or "Circuit Race",
                        "car_id": self.active_event.get("car_id") or car_id,
                        "car_name": self.active_event.get("car_name") or car_name,
                        "race_damage": float(self.active_event.get("race_damage", 0.0)),
                        "duration_min": round(dur_s / 60.0, 1),
                    }
                    self.notify("RACE FINISHED — Claim your Top Half / Podium / Win purse!", "ok", False)
            self.active_event = None

        # Expire unclaimed race banner after 2 minutes
        if self.pending_race_claim and (now - float(self.pending_race_claim.get("ts", 0.0)) > 120.0):
            self.pending_race_claim = None

    def _handle_paintshop_invoices(self, tel: TelemetryState = None):
        uid = self.save.get("active_car_uid")
        active_oc = next((c for c in self.save["owned_cars"] if c["uid"] == uid), None)
        # Identify the actual car loaded in AC EVO so configuring an UNOWNED car (e.g. before pressing Buy) is NEVER billed!
        shm_car = (
            match_catalog_car_from_shm(tel.car_model)
            if (tel and tel.connected and tel.car_model and tel.car_model != "Not Connected")
            else None
        )
        if tel and tel.connected and shm_car is not None:
            owned_live = next((c for c in self.save["owned_cars"] if c["car_id"] == shm_car["id"]), None)
        else:
            owned_live = active_oc if not self.save.get("active_rental") else None

        invoices = self.paintshop_watcher.poll_events(owned_live)
        # Re-resolve owned target using the exact car model seen in AC EVO's Paintshop/Showroom log (falls back to SHM)
        log_car = match_catalog_car_from_shm(self.paintshop_watcher.last_car_seen) if self.paintshop_watcher.last_car_seen else None
        if log_car is not None:
            owned_live = next((c for c in self.save["owned_cars"] if c["car_id"] == log_car["id"]), None)
        # Keep owned car's live AC EVO preset, paint & custom parts count synced ONLY when:
        # - exact car matches log_car (prevents cross-car / cross-brand bleed like MX-5 ND -> MX-5 NA!)
        # - NOT currently previewing unsaved changes in Paintshop or browsing the car list
        pw_ref = self.paintshop_watcher
        exact_car_ok = bool(log_car is not None and owned_live is not None and log_car["id"] == owned_live["car_id"])
        if (
            owned_live and exact_car_ok
            and not self.save.get("active_rental")
            and not getattr(pw_ref, "in_paintshop", False)
            and not getattr(pw_ref, "in_car_select", False)
            and not getattr(pw_ref, "pending", None)
        ):
            changed_meta = False
            if pw_ref.last_preset_seen and owned_live.get("mech_preset") != pw_ref.last_preset_seen:
                owned_live["mech_preset"] = pw_ref.last_preset_seen
                changed_meta = True
            if pw_ref.last_paint_seen and owned_live.get("raw_paint_id") != pw_ref.last_paint_seen:
                owned_live["raw_paint_id"] = pw_ref.last_paint_seen
                owned_live["paint_color"] = clean_paint_name(pw_ref.last_paint_seen)
                changed_meta = True
            if pw_ref.last_custom_parts is not None and int(owned_live.get("custom_parts_count", 0)) != int(pw_ref.last_custom_parts):
                owned_live["custom_parts_count"] = int(pw_ref.last_custom_parts)
                changed_meta = True
            if changed_meta:
                self.persist()
        if not owned_live:
            # Ignore customization saves on unowned dealership / rental / client cars!
            return
        for inv in invoices:
            inv_car = match_catalog_car_from_shm(inv.get("car_model") or "") if inv.get("car_model") else None
            target_oc = (
                next((c for c in self.save["owned_cars"] if c["car_id"] == inv_car["id"]), None)
                if inv_car is not None
                else owned_live
            )
            if not target_oc:
                # Showroom/pre-purchase configuration of a car not yet owned -> never bill!
                continue
            # Newly purchased car saving its first in-game showroom/garage configuration -> FREE factory delivery setup!
            if not target_oc.get("initial_setup_done", True):
                target_oc["initial_setup_done"] = True
                target_oc["setup_grace_until"] = 0.0
                if inv.get("paint_id"):
                    target_oc["raw_paint_id"] = inv["paint_id"]
                    target_oc["paint_color"] = clean_paint_name(inv["paint_id"])
                if inv.get("preset_id"):
                    target_oc["mech_preset"] = inv["preset_id"]
                if "custom_parts" in inv and inv["custom_parts"] is not None:
                    target_oc["custom_parts_count"] = int(inv["custom_parts"])
                items_keyed = inv.get("items_keyed") or []
                if items_keyed:
                    _, _, new_inst = compute_paintshop_diff_items(items_keyed, target_oc.get("installed_part_costs"), 0)
                    target_oc["installed_part_costs"] = new_inst
                if inv.get("items"):
                    cur_mods = list(target_oc.get("mods") or [])
                    for lbl, _ in inv["items"]:
                        if lbl not in cur_mods:
                            cur_mods.append(str(lbl))
                    target_oc["mods"] = cur_mods[-16:]
                c_nm = CAR_BY_ID.get(target_oc["car_id"], {}).get("name", target_oc["car_id"])
                self.notify(f"NEW CAR CONFIGURED: {c_nm} factory setup saved (0 €).", "ok", False)
                self.persist(immediate=True)
                continue
            items_keyed = inv.get("items_keyed") or []
            rem_cnt = int(inv.get("removed_custom_count", 0) or 0)
            diff_items, total, new_inst = compute_paintshop_diff_items(items_keyed, target_oc.get("installed_part_costs"), rem_cnt)
            target_oc["installed_part_costs"] = new_inst
            if inv.get("paint_id"):
                target_oc["raw_paint_id"] = inv["paint_id"]
                target_oc["paint_color"] = clean_paint_name(inv["paint_id"])
            if inv.get("preset_id"):
                target_oc["mech_preset"] = inv["preset_id"]
            if "custom_parts" in inv and inv["custom_parts"] is not None:
                target_oc["custom_parts_count"] = int(inv["custom_parts"])
            if inv.get("items"):
                cur_mods = list(target_oc.get("mods") or [])
                for lbl, _ in inv["items"]:
                    if lbl not in cur_mods:
                        cur_mods.append(str(lbl))
                target_oc["mods"] = cur_mods[-16:]
            if abs(total) < 0.01:
                self.notify("PAINTSHOP: Saved (0 € price difference).", "info", False)
                self.persist(immediate=True)
                continue
            self.save["balance"] = round(self.save["balance"] - total, 2)
            target_oc["workshop_spend"] = round(max(0.0, target_oc.get("workshop_spend", 0.0) + total), 2)
            parts_txt = " + ".join(f"{lbl} ({cost:+,.0f}€)" for lbl, cost in diff_items)
            hist = target_oc.setdefault("workshop_history", [])
            hist.append(f"{time.strftime('%H:%M')} {parts_txt}")
            target_oc["workshop_history"] = hist[-10:]
            if total > 0:
                self.record_tx(-total, "Paintshop", "other", items=diff_items, title="PAINTSHOP RECEIPT")
                self.notify(f"PAINTSHOP INVOICE: {parts_txt} -> -{total:,.0f} EUR", "amber", True)
            else:
                self.record_tx(-total, "Paintshop Refund", "other", items=diff_items, show_receipt=True, title="PAINTSHOP REFUND")
                self.notify(f"PAINTSHOP REFUND: {parts_txt} -> +{abs(total):,.0f} EUR", "ok", True)
            self.persist(immediate=True)

    def _shift_timers_for_pause(self, dt: float):
        now = time.time()
        job = self.save.get("active_job")
        if job and job.get("pickup_ts"):
            job["pickup_ts"] += dt
        if self.active_event and self.active_event.get("start_ts") is not None:
            self.active_event["start_ts"] = float(self.active_event["start_ts"]) + dt
        btg = self.save.get("tf_active_run")
        if btg:
            btg["start_ts"] += dt
        rental = self.save.get("active_rental")
        if rental:
            rental["last_billed_ts"] += dt
        if now < self.energy_boost_until:
            self.energy_boost_until += dt

    def get_dispute_cooldown_sec(self) -> int:
        """Returns remaining seconds on the 1-per-hour Dispute Claim cooldown (0 if available)."""
        now = time.time()
        cd_sec = max(300.0, float(self.bal("dispute_cooldown_min") or 60.0) * 60.0)
        hist_ts = [float(t) for t in self.save.get("manual_dispute_ts", []) if now - float(t) < cd_sec]
        if not hist_ts:
            return 0
        latest = max(hist_ts)
        return max(0, int(math.ceil(cd_sec - (now - latest))))

    def claim_crash_not_at_fault(self) -> tuple[bool, str]:
        """Waives the most recent crash penalty/comfort loss and grants a free garage repair (once per hour)."""
        disp = self.last_crash_dispute
        if not disp:
            return False, "No recent crash penalty to dispute."
        now = time.time()
        cd_sec = max(300.0, float(self.bal("dispute_cooldown_min") or 60.0) * 60.0)
        hist_ts = [float(t) for t in self.save.get("manual_dispute_ts", []) if now - float(t) < cd_sec]
        if len(hist_ts) >= 1:
            rem_m = max(1, int(math.ceil((cd_sec - (now - max(hist_ts))) / 60.0)))
            self.last_crash_dispute = None
            msg = f"DISPUTE COOLDOWN: Only 1 claim dispute per hour allowed ({rem_m}m remaining)."
            self.notify(msg, "error", True)
            return False, msg
        hist_ts.append(now)
        self.save["manual_dispute_ts"] = hist_ts
        self.last_crash_dispute = None
        job = self.save.get("active_job")
        waived_pen = 0.0
        if job and disp.get("job_id") == job.get("id"):
            waived_pen = float(disp.get("penalty", 0.0))
            if waived_pen > 0:
                job["damage_penalty"] = max(0.0, round(job.get("damage_penalty", 0.0) - waived_pen, 2))
            c_loss = float(disp.get("comfort_loss", 0.0))
            if c_loss > 0:
                if job.get("urgency") == "daredevil":
                    job["adrenaline"] = min(100.0, round(job.get("adrenaline", 25.0) + c_loss, 1))
                else:
                    job["comfort"] = min(100.0, round(job.get("comfort", 100.0) + c_loss, 1))
            if job.get("kind") == "tf_taxi" or job.get("kind") == "tf_client_car":
                rd_loss = float(disp.get("ring_dmg_delta", 0.0))
                if rd_loss > 0:
                    job["ring_dmg_pct"] = max(0.0, round(float(job.get("ring_dmg_pct", 0.0)) - rd_loss, 1))
                    job["car_condition"] = min(100.0, round(100.0 - job["ring_dmg_pct"], 1))
            cc_loss = float(disp.get("car_cond_loss", 0.0))
            if cc_loss > 0:
                job["car_condition"] = min(100.0, round(job.get("car_condition", 100.0) + cc_loss, 1))
        self.save["free_repair_credit"] = True
        self.persist(immediate=True)
        if waived_pen > 0:
            msg = f"CLAIM DISPUTED: -{waived_pen:.0f} EUR job penalty waived & free repair authorized!"
        else:
            msg = "CLAIM DISPUTED: Free repair authorized at next garage!"
        self.notify(msg, "ok", True)
        return True, msg

    def maybe_show_tutorial(self, key: str):
        """Queues a one-time contextual tutorial tip card if tutorials are enabled and not yet seen."""
        if not self.config.get("show_tutorials", True):
            return
        if key not in TUTORIAL_TIPS:
            return
        seen = self.save.setdefault("seen_tutorials", [])
        if key in seen:
            return
        if self.pending_tutorial is not None:
            return
        tip = TUTORIAL_TIPS[key]
        self.pending_tutorial = {"key": key, "title": tip["title"], "body": tip["body"], "ts": time.time()}

    def dismiss_tutorial(self, key: str = "", disable_all: bool = False):
        seen = self.save.setdefault("seen_tutorials", [])
        k = key or (self.pending_tutorial or {}).get("key", "")
        if k and k not in seen:
            seen.append(k)
        self.pending_tutorial = None
        if disable_all:
            self.config["show_tutorials"] = False
            save_json(CONFIG_FILE, self.config)
            self.notify("Tutorial tips disabled (re-enable anytime in Settings).", "info", False)
        self.persist(immediate=True)

    @staticmethod
    def _calc_german_stvo_fine(speed_kmh: float, limit_kmh: int) -> tuple[int, int, int, int]:
        """German StVO speeding fine table: -3 km/h (or -3% >100) tolerance -> EUR fine."""
        measured = int(round(speed_kmh))
        tol = 3 if measured <= 100 else int(math.ceil(measured * 0.03))
        counted = max(0, measured - tol)
        over = counted - int(limit_kmh)
        if over <= 0:
            return measured, counted, 0, 0
        if over <= 10:
            return measured, counted, over, 30
        if over <= 15:
            return measured, counted, over, 50
        if over <= 20:
            return measured, counted, over, 70
        if over <= 25:
            return measured, counted, over, 115
        if over <= 30:
            return measured, counted, over, 180
        if over <= 40:
            return measured, counted, over, 260
        if over <= 50:
            return measured, counted, over, 400
        if over <= 60:
            return measured, counted, over, 560
        return measured, counted, over, 700

    def poll_speed_cameras_fast(self, tel: TelemetryState):
        """15 Hz proximity radar & StVO fine check for the 2 random Speed Cameras active this session."""
        if (
            not tel.connected
            or tel.is_paused
            or tel.session_type == 2
            or not self.is_on_eifel_map(tel)
            or self.is_map_open()
            or self.is_in_garage_ui(tel)
            or tel.speed_kmh < 1.0
            or math.hypot(tel.coords[0], tel.coords[2]) <= 10.0
        ):
            self.radar_alert = None
            return
        # Never trigger cameras on Nordschleife TF lap / active Time Attack
        if self.save.get("tf_active_run") or (self.active_event and self.active_event.get("kind") == "time_attack"):
            self.radar_alert = None
            return
        cx, cz = tel.coords[0], tel.coords[2]
        now = time.time()
        detect_m = float(self.bal("radar_detect_m"))
        trigger_m = float(self.bal("radar_trigger_m"))
        cooldown_s = float(self.bal("camera_cooldown_sec"))
        nearest_cam = None
        nearest_d = detect_m
        nearest_rel_deg = 0
        for cam in self.session_cameras:
            cid = cam["id"]
            # Never trigger speed cameras inside the Touristenfahrten gate / ticket shop parking & queue area
            if math.hypot(float(cam["x"]) - BTG_GATE_XZ[0], float(cam["z"]) - BTG_GATE_XZ[1]) <= 140.0:
                self._cam_approached.pop(cid, None)
                continue
            dx = float(cam["x"]) - cx
            dz = float(cam["z"]) - cz
            d = math.hypot(dx, dz)
            if d > detect_m:
                self._cam_approached.pop(cid, None)
                continue
            rel_deg = 0
            fwd = 1.0
            if self._move_heading is not None and d > 1.0:
                hx, hz = self._move_heading
                ux, uz = dx / d, dz / d
                fwd = ux * hx + uz * hz
                # Camera just passed behind us after approaching closely -> trigger green clear circle if not fined!
                if fwd < 0.35:
                    if cid in self._cam_approached and d <= 90.0:
                        self._cam_approached.pop(cid, None)
                        last_hit = float(self._cam_cooldowns.get(cid, 0.0))
                        if now - last_hit >= cooldown_s:
                            self._cam_cooldowns[cid] = now
                            self.radar_result = {"caught": False, "limit": int(cam["limit"]), "ts": now}
                    continue
                cross = hx * uz - hz * ux
                rel_deg = int(round(math.degrees(math.atan2(cross, fwd))))
            # Only mark camera as approached while still outside trigger_m so spawning/exiting a driveway
            # straight into trigger_m can never blindside the player with a red flash and no radar warning!
            if trigger_m < d <= min(140.0, detect_m * 0.8):
                self._cam_approached[cid] = now
            if d < nearest_d:
                nearest_d = d
                nearest_cam = cam
                nearest_rel_deg = rel_deg
        if nearest_cam is None:
            self.radar_alert = None
            return

        lim = int(nearest_cam["limit"])
        is_over = tel.speed_kmh > (lim + 3.5)
        self.radar_alert = {
            "id": nearest_cam["id"],
            "name": nearest_cam["name"],
            "limit": lim,
            "dist_m": max(5, int(round(nearest_d))),
            "rel_deg": nearest_rel_deg,
            "speeding": is_over,
            "ts": now,
        }
        self.maybe_show_tutorial("speed_camera_first")

        # Camera trigger when passing within trigger_m: ONLY if the player actually approached through the radar zone!
        if nearest_d <= trigger_m:
            cid = nearest_cam["id"]
            if cid not in self._cam_approached:
                return
            last_hit = float(self._cam_cooldowns.get(cid, 0.0))
            if now - last_hit >= cooldown_s:
                self._cam_cooldowns[cid] = now
                self._cam_approached.pop(cid, None)
                if is_over:
                    measured, counted, over, fine = self._calc_german_stvo_fine(tel.speed_kmh, lim)
                    if fine > 0:
                        self.save["balance"] = round(self.save["balance"] - fine, 2)
                        self.record_tx(
                            -fine, "Speeding fine", "fines",
                            items=[
                                (f"{nearest_cam['name']} ({lim} km/h limit)", 0.0),
                                (f"Recorded {counted} km/h (+{over} over)", fine),
                            ],
                            show_receipt=True,
                            title="SPEED CAMERA RECEIPT",
                        )
                        self.save["stats"]["speed_fines"] = int(self.save["stats"].get("speed_fines", 0)) + 1
                        self.radar_result = {"caught": True, "limit": lim, "ts": now}
                        self.radar_alert = None
                        self.add_log(
                            f"BLITZER! {counted} km/h in {lim} zone (+{over} km/h) at {nearest_cam['name']} -> -{fine} € fine!"
                        )
                        self.persist(immediate=True)
                    else:
                        self.radar_result = {"caught": False, "limit": lim, "ts": now}
                        self.radar_alert = None
                else:
                    self.radar_result = {"caught": False, "limit": lim, "ts": now}
                    self.radar_alert = None

    def check_landmark_discovery(self, x: float, z: float):
        """Auto-discovers all 71 official Eifel Garages & POIs as you drive past them, awarding cash, XP & category bonuses."""
        if math.hypot(x, z) <= 10.0:
            return
        visited = self.save.setdefault("visited_pois", [])
        visited_set = set(visited)
        all_locs = [(g["id"], g["name"], "Garage", float(g["x"]), float(g["z"]), float(g.get("radius", 70.0))) for g in self.garages]
        all_locs += [(zn["id"], zn["name"], zn.get("type", "POI"), float(zn["x"]), float(zn["z"]), float(zn.get("radius", 65.0))) for zn in self.zones]
        total_cnt = len(all_locs)
        found_names = []
        for lid, lname, ltype, lx, lz, lrad in all_locs:
            if lid in visited_set:
                continue
            if math.hypot(x - lx, z - lz) <= max(115.0, lrad + 20.0):
                visited.append(lid)
                visited_set.add(lid)
                found_names.append(lname)
                self.grant_xp(12)
        new_found = len(found_names) > 0
        if new_found:
            self.maybe_show_tutorial("discovery_first")
            # Check full category completion bonuses
            done_regs = self.save.setdefault("completed_regions", [])
            cat_rules = [
                ("Garage", "All 7 Eifel Garages", 1000, 80),
                ("Restaurant", "All Eifel Restaurants", 800, 65),
                ("Hotel", "All Eifel Hotels", 800, 65),
                ("Gas Station", "All Eifel Fuel Stations", 600, 50),
                ("Meeting Point", "All Eifel Meeting Points", 1000, 80),
                ("POI", "All Eifel Viewpoints & POIs", 1500, 120),
            ]
            for ctype, clabel, cbonus, cxp in cat_rules:
                if ctype in done_regs:
                    continue
                cat_ids = [lid for lid, _, lt, _, _, _ in all_locs if lt == ctype]
                if cat_ids and all(cid in visited_set for cid in cat_ids):
                    done_regs.append(ctype)
                    net_b, _ = self.credit_earnings(cbonus, reason="Discovery bonus")
                    self.grant_xp(cxp)
                    self.notify(f"DISCOVERY COMPLETE: {clabel}! +{net_b:,.0f} EUR & +{cxp} XP bonus!", "ok", True)
            self.persist(immediate=True)

    def check_achievements(self):
        """Evaluates all 22 career achievements & awards cash + XP on new unlocks."""
        unlocked = self.save.setdefault("achievements", {})
        st = self.save.get("stats", {})
        jobs_tot = int(st.get("jobs_completed", 0)) + int(st.get("cars_delivered", 0))
        km_tot = float(st.get("km_driven", 0.0))
        pois_cnt = len(self.save.get("visited_pois", []))
        total_pois = len(self.garages) + len(self.zones)
        btg_vals = [float(v) for v in self.save.get("tf_records", {}).values() if isinstance(v, (int, float)) and v > 0]
        sp_act = self.get_active_sponsor_spec()
        owned_cars = self.save.get("owned_cars", [])
        has_supercar = any(float(CAR_BY_ID.get(c["car_id"], {}).get("price", 0)) >= 200000 for c in owned_cars)
        checks = {
            "ach_first_job": jobs_tot >= 1,
            "ach_jobs_10": jobs_tot >= 10,
            "ach_jobs_25": jobs_tot >= 25,
            "ach_five_star_5": int(st.get("five_star_jobs", 0)) >= 5,
            "ach_km_50": km_tot >= 50.0,
            "ach_km_250": km_tot >= 250.0,
            "ach_km_1000": km_tot >= 1000.0,
            "ach_poi_10": pois_cnt >= 10,
            "ach_poi_35": pois_cnt >= 35,
            "ach_poi_all": total_pois > 0 and pois_cnt >= total_pois,
            "ach_ta_first": int(st.get("ta_medals", 0)) >= 1,
            "ach_ta_gold": int(st.get("ta_golds", 0)) >= 1,
            "ach_ta_plat": int(st.get("ta_platinums", 0)) >= 1,
            "ach_btg_first": len(btg_vals) >= 1,
            "ach_btg_sub8": any(v < 480.0 for v in btg_vals),
            "ach_race_first": int(st.get("daily_races", 0)) >= 1,
            "ach_podium_first": int(self.save.get("podiums", 0)) >= 1,
            "ach_win_first": int(self.save.get("wins", 0)) >= 1,
            "ach_works_seat": bool(sp_act and sp_act.get("archetype") in ("works", "factory")),
            "ach_car_first": len(owned_cars) >= 1,
            "ach_supercar": has_supercar,
            "ach_garages_3": len(self.save.get("owned_garages", [])) >= 3,
        }
        now = time.time()
        changed = False
        for ach in ACHIEVEMENTS_CATALOG:
            aid = ach["id"]
            if aid in unlocked:
                continue
            if checks.get(aid, False):
                unlocked[aid] = now
                changed = True
                net_r, _ = self.credit_earnings(ach["reward"], reason="Achievement")
                self.grant_xp(ach["xp"])
                self.notify(
                    f"ACHIEVEMENT UNLOCKED: {ach['name']} — +{net_r:,.0f} EUR & +{ach['xp']} XP!",
                    "ok", True
                )
        if changed:
            self.persist(immediate=True)

    def get_achievements_list(self) -> list[dict]:
        unlocked = self.save.get("achievements", {})
        return [
            {
                "id": a["id"],
                "cat": a["cat"],
                "name": a["name"],
                "desc": a["desc"],
                "reward": a["reward"],
                "xp": a["xp"],
                "unlocked": a["id"] in unlocked,
            }
            for a in ACHIEVEMENTS_CATALOG
        ]

    def sync_map_open_from_telemetry(self, tel: TelemetryState):
        """Clears map_open reliably when returning from World Map (transition back to live driving OR gas/movement)."""
        if not tel or not tel.connected:
            return
        prev_gs = getattr(self, "_prev_g_status_map", None)
        cur_gs = int(getattr(tel, "graphics_status", 0))
        self._prev_g_status_map = cur_gs
        if not self.paintshop_watcher.map_open:
            return
        # Transition from pause/map (status != 2) back to live (status == 2) clears map_open even if parked
        if prev_gs is not None and prev_gs != 2 and cur_gs == 2:
            self.paintshop_watcher.map_open = False
            return
        # Instant clear when actively driving or pressing gas (handles multiplayer where status stays 2 on map)
        if not tel.is_paused and cur_gs == 2 and (tel.speed_kmh >= 2.0 or getattr(tel, "gas", 0.0) > 0.12):
            self.paintshop_watcher.map_open = False

    def poll_speed_signs_fast(self, tel: TelemetryState):
        """High-frequency (15 Hz) heading-aware physical sign proximity check.
        Filters signs by travel direction (sign front face normal opposes player travel vector) so opposite-lane
        and back-to-back 275-50 / 282 posts NEVER trigger backwards when leaving a 50 zone."""
        self.sync_map_open_from_telemetry(tel)
        if not tel.connected or math.hypot(tel.coords[0], tel.coords[2]) <= 10.0:
            return
        cx, cz = tel.coords[0], tel.coords[2]

        # Maintain live unit movement heading vector (hx, hz) & segment from previous position
        prev_pt = self._prev_sign_coords
        seg_valid = False
        if self._prev_sign_coords is not None:
            dx = cx - self._prev_sign_coords[0]
            dz = cz - self._prev_sign_coords[1]
            step = math.hypot(dx, dz)
            if 0.4 <= step <= 120.0:
                self._move_heading = (dx / step, dz / step)
                self._prev_sign_coords = (cx, cz)
                seg_valid = True
            elif step > 120.0:
                self._move_heading = None
                self._prev_sign_coords = (cx, cz)
        else:
            self._prev_sign_coords = (cx, cz)

        def _dist_to_path(tx: float, tz: float) -> float:
            if not seg_valid or prev_pt is None:
                return math.hypot(cx - tx, cz - tz)
            x1, z1 = prev_pt
            vx, vz = cx - x1, cz - z1
            l2 = vx * vx + vz * vz
            if l2 < 1e-6:
                return math.hypot(cx - tx, cz - tz)
            t = max(0.0, min(1.0, ((tx - x1) * vx + (tz - z1) * vz) / l2))
            return math.hypot(tx - (x1 + t * vx), tz - (z1 + t * vz))

        # Town limits (50/70) come strictly from editable town_zones polygons.
        # Physical sign proximity applies 60/70/80 junction overrides (plus limit==0 end-of-limit signs).
        best_sign = None
        best_sd = 22.0
        for sg in self.speed_signs:
            lim_sg = int(sg.get("limit", 0))
            if lim_sg not in (0, 60, 70, 80):
                continue
            d = _dist_to_path(sg["x"], sg["z"])
            if d >= best_sd:
                continue
            if self._move_heading is not None and "yaw" in sg:
                ny = math.radians(float(sg["yaw"]))
                dot = self._move_heading[0] * math.sin(ny) + self._move_heading[1] * math.cos(ny)
                if dot > -0.50:
                    continue
            best_sd = d
            best_sign = sg

        if best_sign is not None:
            skey = f"{best_sign['x']},{best_sign['z']},{best_sign['limit']}"
            if skey != self._last_sign_hit_key:
                self._last_sign_hit_key = skey
                prev = self.current_speed_limit
                if best_sign["limit"] == 0:
                    self._active_sign_limit = None
                    self._sign_driven_m = 0.0
                else:
                    nl = int(best_sign["limit"])
                    self._active_sign_limit = nl
                    self._sign_driven_m = 0.0
                    if prev == 0 or nl < prev:
                        self.speed_limit_grace_until = max(self.speed_limit_grace_until, time.time() + 2.5)
        elif self._last_sign_hit_key:
            self._last_sign_hit_key = ""

        # Also run high-frequency Speed Camera Radar check (2 random Blitzer active this session)
        self.poll_speed_cameras_fast(tel)

        # Keep off-road check and red speeding sign state responsive at 15 Hz (not lagging behind 1 Hz tick!)
        now_f = time.time()
        if self._is_off_paved_telemetry(tel):
            self._off_paved_hold_until = now_f + 1.5
            self.current_speed_limit = 0
            self.speed_limit_source = "Unpaved / Off-Road"
            self.is_speeding = False
        elif now_f < float(getattr(self, "_off_paved_hold_until", 0.0)):
            self.current_speed_limit = 0
            self.speed_limit_source = "Unpaved / Off-Road"
            self.is_speeding = False
        elif int(self.current_speed_limit) > 0:
            job_f = self.save.get("active_job")
            in_strict_f = bool(job_f and job_f.get("kind") == "taxi" and job_f.get("urgency") == "chauffeur" and job_f.get("stage") == "dropoff")
            base_tol_f = float(self.bal("speeding_tolerance_kmh"))
            tol_f = max(3.0, float(self.current_speed_limit) * 0.10) if in_strict_f else base_tol_f
            self.is_speeding = bool(
                now_f >= float(self.speed_limit_grace_until)
                and tel.speed_kmh > (float(self.current_speed_limit) + tol_f)
            )
        else:
            self.is_speeding = False

    def _is_off_paved_telemetry(self, tel: TelemetryState) -> bool:
        """Detects driving off paved roads via live AC EVO SHM tyre_dirty & tyres_out."""
        dirty_vals = getattr(tel, "tyre_dirty", None) or [0.0, 0.0, 0.0, 0.0]
        tyres_out = int(getattr(tel, "tyres_out", 0) or 0)
        avg_d = sum(float(d) for d in dirty_vals) / 4.0
        n_dirty = sum(1 for d in dirty_vals if float(d) >= 0.03)
        return bool(tyres_out >= 2 or n_dirty >= 3 or avg_d >= 0.04)

    def update_speed_limit(self, tel: TelemetryState, dt: float, in_circuit_race: bool):
        """Tracks real-time Eifel speed limit via per-road-segment lookup on eifel_road_graph.json (v2),
        with legacy fallback to town_zones and heading-filtered physical signs for v1 graphs."""
        now = time.time()
        job = self.save.get("active_job")
        no_limit_event = (
            in_circuit_race
            or (not self.is_on_eifel_map(tel))
            or (self.active_event is not None)
            or bool(self.save.get("tf_active_run"))
            or bool(job and job.get("kind") in ("tf_taxi", "tf_client_car") and job.get("stage") == "dropoff")
            or bool(job and job.get("is_track_delivery") and job.get("stage") == "dropoff")
        )
        if no_limit_event:
            self.current_speed_limit = 0
            self.speed_limit_source = "Event / Unlimited"
            self.is_speeding = False
            self._active_sign_limit = None
            return

        if not tel.connected or math.hypot(tel.coords[0], tel.coords[2]) <= 10.0:
            self.is_speeding = False
            return

        cx, cz = tel.coords[0], tel.coords[2]
        prev_limit = self.current_speed_limit

        # Also run sign/gate heading tracker & speed camera check on 1 Hz tick (covers unit tests & slow speeds)
        self.poll_speed_signs_fast(tel)

        grace_sec = float(self.bal("speed_limit_grace_sec"))

        # Option A: Live AC EVO SHM dirt/off-road detection (zero broken OSM road spline hiding!)
        off_paved_reason = ""
        if self._is_off_paved_telemetry(tel) or now < float(getattr(self, "_off_paved_hold_until", 0.0)):
            if self._is_off_paved_telemetry(tel):
                self._off_paved_hold_until = now + 1.5
            off_paved_reason = "Unpaved / Off-Road"

        if off_paved_reason:
            new_limit = 0
            self.speed_limit_source = off_paved_reason
        else:
            # Editable Speed Zones (polygons/circles, incl. limit=0 Circuit/Unpaved exclusion zones) + 60/70/80 Signs
            hold_m = max(100.0, float(self.bal("speed_sign_hold_m") or 650.0))
            if self._active_sign_limit is not None and tel.speed_kmh > 1.0:
                self._sign_driven_m += (tel.speed_kmh / 3.6) * dt
                if self._sign_driven_m >= hold_m:
                    self._active_sign_limit = None
                    self._sign_driven_m = 0.0

            # Check ALL matching zones so no-speed exclusion zones (limit <= 0) ALWAYS override earlier city zones!
            zone_hits = []
            for t in self.town_zones:
                poly = t.get("polygon")
                hit = (
                    _point_in_polygon(cx, cz, poly)
                    if isinstance(poly, list) and len(poly) >= 3
                    else math.hypot(cx - float(t.get("x", 0.0)), cz - float(t.get("z", 0.0))) <= float(t.get("r", 0.0))
                )
                if hit:
                    zone_hits.append((int(t.get("limit", 50)), str(t.get("name", "Zone"))))
            in_town = ""
            in_town_lim = 50
            if zone_hits:
                zero_hits = [h for h in zone_hits if h[0] <= 0]
                if zero_hits:
                    in_town_lim, in_town = zero_hits[0]
                else:
                    zone_hits.sort(key=lambda h: h[0])
                    in_town_lim, in_town = zone_hits[0]
            if in_town != self._last_town_name:
                prev_town = self._last_town_name
                prev_town_lim = getattr(self, "_last_town_limit", 50)
                self._last_town_name = in_town
                self._last_town_limit = in_town_lim if in_town else 50
                if not in_town and prev_town:
                    if self._active_sign_limit is not None and self._active_sign_limit <= prev_town_lim:
                        self._active_sign_limit = None
                        self._sign_driven_m = 0.0
                elif in_town:
                    self._active_sign_limit = None
                    self._sign_driven_m = 0.0

            if in_town and in_town_lim <= 0:
                new_limit = 0
                self.speed_limit_source = f"{in_town} (No Limit)"
            elif in_town:
                if self._active_sign_limit is not None and self._active_sign_limit < in_town_lim:
                    new_limit = self._active_sign_limit
                    self.speed_limit_source = f"Sign {new_limit}"
                else:
                    new_limit = in_town_lim
                    self.speed_limit_source = in_town
            elif self._active_sign_limit is not None:
                new_limit = self._active_sign_limit
                self.speed_limit_source = f"Sign {new_limit}"
            else:
                new_limit = self.default_country_limit
                self.speed_limit_source = "Country Road"

        # Flash speed sign GREEN when limit rises and YELLOW when limit drops (+ braking grace on drop)
        if new_limit != prev_limit:
            self.speed_limit_changed_ts = now
            if prev_limit > 0 and new_limit > prev_limit:
                self.speed_limit_change_dir = "up"
            else:
                self.speed_limit_change_dir = "down"
            if prev_limit > 0 and new_limit > 0 and new_limit < prev_limit:
                self.speed_limit_grace_until = max(self.speed_limit_grace_until, now + grace_sec)

        self.current_speed_limit = new_limit
        in_strict_taxi = bool(job and job.get("kind") == "taxi" and job.get("urgency") == "chauffeur" and job.get("stage") == "dropoff")
        base_tol = float(self.bal("speeding_tolerance_kmh"))
        tol = max(3.0, new_limit * 0.10) if in_strict_taxi else base_tol
        self.is_speeding = bool(
            new_limit > 0
            and now >= self.speed_limit_grace_until
            and tel.speed_kmh > (new_limit + tol)
        )

    def tick_economy_and_survival(self, tel: TelemetryState, dt: float, dispatch_mgr):
        now = time.time()
        on_eifel = self.is_on_eifel_map(tel)

        # Start every new AC EVO session (Eifel Free Roam or Circuit) with full Nutrition & Energy bars (100%)
        if tel.connected:
            sess_key = f"{(tel.track or 'eifel').strip().lower()}:{int(tel.session_type)}"
            if sess_key != self._last_session_key:
                self._last_session_key = sess_key
                self.save["hunger"] = 0.0
                self.save["fatigue"] = 0.0
                self._hng_warn_tier = 0
                self._ftg_warn_tier = 0
                self.pending_food_restore = 0.0
                self.pending_energy_restore = 0.0
                self.active_recovery = None
                self.persist()
        elif self._last_session_key:
            self._last_session_key = ""

        in_circuit_race = (
            (self.save.get("active_daily_race") is not None)
            or (tel.connected and (tel.session_type == 2 or not on_eifel))
        )

        if not in_circuit_race:
            if tel.connected and math.hypot(tel.coords[0], tel.coords[2]) > 10.0 and not self.is_in_garage_ui(tel):
                self._last_valid_coords = (float(tel.coords[0]), float(tel.coords[2]))
            # Track entering the origin garage during pickup (even if already in target car or mid-loading)
            act_j_g = self.save.get("active_job")
            if (
                act_j_g
                and act_j_g.get("stage", "pickup") == "pickup"
                and act_j_g.get("kind") in ("car_delivery", "tf_client_car")
                and self.is_in_garage_ui(tel)
            ):
                ox_g, oz_g = float(act_j_g.get("origin_x", 0.0)), float(act_j_g.get("origin_z", 0.0))
                prev_c = getattr(self, "_last_valid_coords", None)
                if prev_c is not None and math.hypot(prev_c[0] - ox_g, prev_c[1] - oz_g) <= 350.0:
                    act_j_g["entered_origin_garage"] = True
            self.update_proximity(tel.coords[0], tel.coords[2])
            if tel.connected and not tel.is_paused:
                self.check_landmark_discovery(tel.coords[0], tel.coords[2])
                self.maybe_show_tutorial("welcome_eifel")
                # Auto-clear in-game GPS HUD once arrived at the GPS destination
                if math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
                    gt = self.get_game_gps_target()
                    if gt and gt.get("has_coords"):
                        arr_r = max(85.0, float(gt.get("radius", 70.0)) + 15.0)
                        if math.hypot(tel.coords[0] - gt["x"], tel.coords[2] - gt["z"]) <= arr_r:
                            self.paintshop_watcher.nav_target = None
        self.update_speed_limit(tel, dt, in_circuit_race)

        # Periodically check Achievements & License-Ready tutorial every 5s
        if now - self._last_ach_check_ts >= 5.0:
            self._last_ach_check_ts = now
            self.check_achievements()
            if any((not l["owned"]) and l["merit_met"] for l in self.get_license_status_list()):
                self.maybe_show_tutorial("license_first")

        self._handle_live_car_and_tyre_telemetry(tel)
        self._handle_garage_refuel_telemetry(tel)
        self._handle_paintshop_invoices(tel)
        # Re-check AFTER poll_events() so stale/closing log lines can NEVER leave map_open stuck!
        self.sync_map_open_from_telemetry(tel)
        self._handle_motorsport_events(tel, dispatch_mgr)

        # Reset dismissed park popup, fuel notice & home garage rest flags once player drives away
        if tel.connected and tel.speed_kmh >= 8.0:
            self.dismissed_park_zone = ""
            self._fuel_notice_zone = ""
            self._home_rest_garage = ""
            self._home_rest_started_g = ""

        # Gradual FREE Nutrition & Energy recovery while stationary (< 5 km/h) at an Owned Garage
        home_recovering = False
        if tel.connected and not in_circuit_race and tel.speed_kmh < 5.0 and self.current_garage:
            cg = self.current_garage[0]
            if cg["id"] in self.save["owned_garages"] and self._home_rest_garage != cg["id"]:
                if self.save["hunger"] > 0.05 or self.save["fatigue"] > 0.05:
                    home_recovering = True
                    if self._home_rest_started_g != cg["id"]:
                        self._home_rest_started_g = cg["id"]
                        self._home_start_hunger = max(0.0, float(self.save["hunger"]))
                        self._home_start_fatigue = max(0.0, float(self.save["fatigue"]))
                        self.notify(
                            f"OWNED GARAGE ({cg['name']}): Eating & resting for FREE — stay parked while Nutrition & Energy recover...",
                            "info", False
                        )
                    self.save["hunger"] = max(0.0, round(self.save["hunger"] - 10.0 * dt, 2))
                    self.save["fatigue"] = max(0.0, round(self.save["fatigue"] - 12.0 * dt, 2))
                    if (100.0 - self.save["hunger"]) > 25.0:
                        self._hng_warn_tier = 0
                    if (100.0 - self.save["fatigue"]) > 25.0:
                        self._ftg_warn_tier = 0
                    if self.save["hunger"] <= 0.05 and self.save["fatigue"] <= 0.05:
                        self.save["hunger"] = 0.0
                        self.save["fatigue"] = 0.0
                        self._home_rest_garage = cg["id"]
                        self.active_recovery = None
                        self.notify(
                            f"OWNED GARAGE ({cg['name']}): Fully fed & rested for FREE — Nutrition 100%, Energy 100%!",
                            "ok", True
                        )
                        self.persist(immediate=True)
                    else:
                        tot_need = max(1.0, self._home_start_hunger + self._home_start_fatigue)
                        rem_need = float(self.save["hunger"]) + float(self.save["fatigue"])
                        prog = max(0.0, min(100.0, round((1.0 - rem_need / tot_need) * 100.0, 1)))
                        rem_s = int(math.ceil(max(self.save["hunger"] / 10.0, self.save["fatigue"] / 12.0)))
                        self.active_recovery = {
                            "kind": "garage",
                            "title": "OWNED GARAGE",
                            "subject": "Free Meal & Rest",
                            "venue": cg["name"],
                            "progress_pct": prog,
                            "rem_sec": max(1, rem_s),
                            "food_pct": round(max(0.0, 100.0 - self.save["hunger"]), 1),
                            "energy_pct": round(max(0.0, 100.0 - self.save["fatigue"]), 1),
                            "filling_food": self.save["hunger"] > 0.05,
                            "filling_energy": self.save["fatigue"] > 0.05,
                        }
                        self.persist()

        # Gradual Paid Restaurant / Tankstelle / Hotel recovery while stationary (< 5 km/h)
        paid_recovering = False
        if self.pending_food_restore > 0.05 or self.pending_energy_restore > 0.05:
            stationary_ok = (not tel.connected) or (tel.speed_kmh < 5.0)
            if stationary_ok:
                paid_recovering = True
                if self.pending_food_restore > 0.05:
                    step_f = min(self.pending_food_restore, 9.0 * dt)
                    self.save["hunger"] = max(0.0, round(self.save["hunger"] - step_f, 2))
                    self.pending_food_restore = max(0.0, round(self.pending_food_restore - step_f, 2))
                    if self.save["hunger"] <= 0.05:
                        self.save["hunger"] = 0.0
                        self.pending_food_restore = 0.0
                if self.pending_energy_restore > 0.05:
                    step_e = min(self.pending_energy_restore, 11.0 * dt)
                    self.save["fatigue"] = max(0.0, round(self.save["fatigue"] - step_e, 2))
                    self.pending_energy_restore = max(0.0, round(self.pending_energy_restore - step_e, 2))
                    if self.save["fatigue"] <= 0.05:
                        self.save["fatigue"] = 0.0
                        self.pending_energy_restore = 0.0
                if (100.0 - self.save["hunger"]) > 25.0:
                    self._hng_warn_tier = 0
                if (100.0 - self.save["fatigue"]) > 25.0:
                    self._ftg_warn_tier = 0
                if self.pending_food_restore <= 0.05 and self.pending_energy_restore <= 0.05:
                    self.pending_food_restore = 0.0
                    self.pending_energy_restore = 0.0
                    self._pending_food_total = 0.0
                    self._pending_energy_total = 0.0
                    lbl = self._pending_label or "Rest & meal"
                    self._pending_zone_id = ""
                    self._pending_label = ""
                    self._pending_venue = ""
                    self.active_recovery = None
                    f_now = round(100.0 - self.save["hunger"])
                    e_now = round(100.0 - self.save["fatigue"])
                    self.notify(f"{lbl} complete — Nutrition {f_now}%, Energy {e_now}%!", "ok", False)
                    self.persist(immediate=True)
                else:
                    eff_f = min(self.pending_food_restore, float(self.save["hunger"]))
                    eff_e = min(self.pending_energy_restore, float(self.save["fatigue"]))
                    tot_p = max(1.0, self._pending_food_total + self._pending_energy_total)
                    rem_p = self.pending_food_restore + self.pending_energy_restore
                    prog = max(0.0, min(100.0, round((1.0 - rem_p / tot_p) * 100.0, 1)))
                    rem_s = int(math.ceil(max(eff_f / 9.0, eff_e / 11.0)))
                    is_sleep = self.pending_energy_restore > 0.05
                    self.active_recovery = {
                        "kind": "sleep" if is_sleep else "meal",
                        "title": "RESTING" if is_sleep else "DINING",
                        "subject": self._pending_label or ("Hotel Stay" if is_sleep else "Meal"),
                        "venue": self._pending_venue or (self.current_zone[0]["name"] if self.current_zone else "Eifel Pit"),
                        "progress_pct": prog,
                        "rem_sec": max(1, rem_s),
                        "food_pct": round(max(0.0, 100.0 - self.save["hunger"]), 1),
                        "energy_pct": round(max(0.0, 100.0 - self.save["fatigue"]), 1),
                        "filling_food": self.pending_food_restore > 0.05,
                        "filling_energy": self.pending_energy_restore > 0.05,
                    }
                    self.persist()
            elif tel.connected and tel.speed_kmh >= 12.0:
                # Cancel remaining recovery if player drives away from the venue
                cur_zid = self.current_zone[0]["id"] if self.current_zone else ""
                if not self._pending_zone_id or cur_zid != self._pending_zone_id:
                    left = self.pending_food_restore + self.pending_energy_restore
                    self.pending_food_restore = 0.0
                    self.pending_energy_restore = 0.0
                    self._pending_food_total = 0.0
                    self._pending_energy_total = 0.0
                    self._pending_zone_id = ""
                    self._pending_label = ""
                    self._pending_venue = ""
                    self.active_recovery = None
                    if left >= 8.0:
                        self.notify("Drove off before finishing meal/rest — recovery cancelled.", "amber", False)
        if not home_recovering and not paid_recovering and self.active_recovery is not None:
            self.active_recovery = None

        # Helpful auto-refuel cost notice when parked at a Gas Station with missing fuel
        if tel.connected and tel.speed_kmh < 5.0 and self.current_zone and self.current_zone[0]["type"] == "Gas Station":
            zid = self.current_zone[0]["id"]
            missing_l = max(0.0, tel.max_fuel - tel.fuel)
            if self._fuel_notice_zone != zid and missing_l >= 2.0:
                self._fuel_notice_zone = zid
                est_cost = round(missing_l * 1.85)
                self.notify(
                    f"FUEL STATION: {tel.fuel:.1f}/{tel.max_fuel:.0f} L — Refuel in AC EVO (~{missing_l:.0f} L ≈ {est_cost} EUR, auto-billed at 1.85 €/L).",
                    "info", False
                )

        # Freeze timers & survival drain while AC EVO is paused (but keep loading/unloading & shift offer timers ticking!)
        if tel.connected and tel.is_paused:
            self._shift_timers_for_pause(dt)
            if hasattr(dispatch_mgr, "tick_background_timers"):
                dispatch_mgr.tick_background_timers(tel)
            self.last_speed = tel.speed_kmh
            return

        if not tel.connected:
            self._connected_since = 0.0
            self.last_coords = None
            self._last_pkt_id = -1
        elif self._connected_since == 0.0:
            self._connected_since = now

        # Track Garage UI, loading-screen zero coords, non-live status, server/session switches & packet resets
        if self.is_in_garage_ui(tel):
            self._last_garage_ui_ts = now
        if tel.connected:
            if tel.graphics_status != 2:
                self._last_non_live_ts = now
            if math.hypot(tel.coords[0], tel.coords[2]) <= 10.0:
                self._last_zero_coord_ts = now
            cur_sname = (getattr(tel, "session_name", "") or "").strip()
            if cur_sname != self._last_session_name:
                self._last_session_name = cur_sname
                self.last_coords = None
                self._connected_since = now
            if self._last_pkt_id >= 0 and tel.packet_id >= 0 and tel.packet_id < self._last_pkt_id - 5:
                # Shared memory packet counter reset (server switch / session reload)
                self.last_coords = None
                self._connected_since = now
            if tel.packet_id >= 0:
                self._last_pkt_id = tel.packet_id

        # Auto-Detect Teleport / Fast Travel / Car Reset -> Automatic ADAC Tow Billing
        # Exempts garage entry/exit/setup changes (e.g. Adenau Garage) and server switches / loading screens!
        tow_grace_ok = (
            (now - self._connected_since >= 4.0)
            and (now - self._last_car_swap_ts >= 4.0)
            and (now - self._last_garage_ui_ts >= 12.0)
            and (now - self._last_zero_coord_ts >= 10.0)
            and (now - self._last_non_live_ts >= 3.0)
        )
        if tel.connected and not in_circuit_race and tow_grace_ok:
            cx, cz = tel.coords[0], tel.coords[2]
            if math.hypot(cx, cz) > 10.0:
                if self.last_coords is not None:
                    lx, lz = self.last_coords
                    jump_m = math.hypot(cx - lx, cz - lz)
                    max_spd = max(tel.speed_kmh, self.last_speed)
                    threshold = 180.0 if max_spd < 15.0 else max(250.0, (max_spd / 3.6) * dt * 2.5 + 180.0)
                    same_garage_entry = any(
                        math.hypot(cx - g["x"], cz - g["z"]) <= 450.0
                        and math.hypot(lx - g["x"], lz - g["z"]) <= 450.0
                        for g in self.garages
                    )
                    if jump_m > threshold and not same_garage_entry:
                        in_event_tp = bool(
                            self.active_event is not None
                            or now < getattr(self.paintshop_watcher, "activity_teleport_grace_until", 0.0)
                        )
                        if self.save.get("tf_active_run"):
                            self.abort_btg_lap("Teleport / left track")
                        if in_event_tp:
                            self.last_coords = (cx, cz)
                        else:
                            act_uid = self.save.get("active_car_uid")
                            act_oc_t = next((c for c in self.save.get("owned_cars", []) if c["uid"] == act_uid), None) if not self.save.get("active_rental") else None
                            c_ins = self.get_car_insurance(act_oc_t)
                            if c_ins["free_tow"]:
                                self.notify(
                                    f"ROADSIDE TOW / TELEPORT ({jump_m / 1000.0:.1f} km): 0 EUR (Included with Full Cover).",
                                    "ok", True
                                )
                            else:
                                tow_fee = float(self.bal("tow_fee"))
                                self.save["balance"] = round(self.save["balance"] - tow_fee, 2)
                                self.record_tx(-tow_fee, "Roadside tow", "other")
                                self.notify(
                                    f"ROADSIDE TOW / TELEPORT ({jump_m / 1000.0:.1f} km): -{tow_fee:.0f} EUR auto-billed (Not covered by Liability).",
                                    "amber", True
                                )
                                self.persist(immediate=True)
                self.last_coords = (cx, cz)

        # Unified Nordschleife BTG Tracker (Free Roam TF):
        # Strictly starts when crossing Bilstein Bridge (BTG_BRIDGE_XZ, SW of TF heading toward Hatzenbach)
        # and finishes cleanly when crossing Audi Gantry (BTG_GANTRY_XZ, NE of TF coming off Döttinger Höhe) — NEVER at the TF gate!
        if tel.connected and not in_circuit_race:
            cx_t, cz_t = tel.coords[0], tel.coords[2]
            br_cfg = getattr(self, "btg_bridge", None) or {"x": BTG_BRIDGE_XZ[0], "z": BTG_BRIDGE_XZ[1], "r": 32.0}
            ga_cfg = getattr(self, "btg_gantry", None) or {"x": BTG_GANTRY_XZ[0], "z": BTG_GANTRY_XZ[1], "r": 35.0}
            btg = self.save.get("tf_active_run")
            if btg:
                veh_now_btg = self.get_active_vehicle_info()
                cur_cid_btg = veh_now_btg["car_id"] if veh_now_btg else ""
                if (
                    btg.get("car_id") not in ("", "unknown")
                    and cur_cid_btg
                    and cur_cid_btg != btg.get("car_id")
                ):
                    self.abort_btg_lap("Car switched")
                    btg = None
                elif math.hypot(cx_t, cz_t) > 10.0 and (now - float(btg["start_ts"]) >= 3.0):
                    prev_btg = getattr(self, "_btg_last_pos", None)
                    btg_jump_thr = max(220.0, (tel.speed_kmh / 3.6) * max(dt, 0.05) * 4.0 + 120.0)
                    if prev_btg is not None and math.hypot(cx_t - prev_btg[0], cz_t - prev_btg[1]) > btg_jump_thr and not in_circuit_race:
                        self.abort_btg_lap("Teleport / left track")
                        btg = None
                if btg is not None:
                    self._btg_last_pos = (cx_t, cz_t) if math.hypot(cx_t, cz_t) > 10.0 else None
                if btg and (now - float(btg["start_ts"]) >= 15.0):
                    d_tf_now = math.hypot(cx_t - BTG_GATE_XZ[0], cz_t - BTG_GATE_XZ[1])
                    if d_tf_now <= 65.0 and tel.speed_kmh < 10.0:
                        if not getattr(self, "_btg_tf_park_since", 0.0):
                            self._btg_tf_park_since = now
                        elif (now - self._btg_tf_park_since) >= 4.0:
                            self.abort_btg_lap("Returned to TF parking")
                            btg = None
                    else:
                        self._btg_tf_park_since = 0.0
            if (
                btg
                and (now - btg["start_ts"] >= 280.0)
                and float(btg.get("lap_driven_km", 0.0)) >= 14.0
                and btg_at_gantry(cx_t, cz_t, radius=float(ga_cfg.get("r", 35.0)), center_xz=(float(ga_cfg["x"]), float(ga_cfg["z"])))
            ):
                elapsed = round(now - btg["start_ts"], 2)
                self.record_official_btg_lap(elapsed, btg["car_id"], tel, source="btg")
            elif (
                not btg
                and not self.save.get("active_job")
                and (now - self._tf_last_auto_lap_ts >= 120.0)
                and btg_crossed_bridge(cx_t, cz_t, tel.speed_kmh, radius=float(br_cfg.get("r", 32.0)), center_xz=(float(br_cfg["x"]), float(br_cfg["z"])))
            ):
                self._tf_last_auto_lap_ts = now
                self._was_at_tf_gate = False
                veh = self.get_active_vehicle_info()
                self.charge_tf_lap_and_start(veh["car_id"] if veh else "unknown")

        if tel.connected and not in_circuit_race and not tow_grace_ok and math.hypot(tel.coords[0], tel.coords[2]) > 10.0:
            # Refresh baseline coords while in grace period (garage setup / server switch) so exit never triggers a jump!
            if not self.is_in_garage_ui(tel) and tel.graphics_status == 2:
                self.last_coords = (tel.coords[0], tel.coords[2])

        # Odometer, Component Wear & Distance-Based Insurance Countdown
        if tel.connected and tel.speed_kmh > 1.0:
            km_step = (tel.speed_kmh / 3600.0) * dt
            self.save["stats"]["km_driven"] = round(self.save["stats"].get("km_driven", 0.0) + km_step, 3)
            self.save["stats"]["drive_sec"] = round(float(self.save["stats"].get("drive_sec", 0.0)) + dt, 2)
            self.session_km = round(getattr(self, "session_km", 0.0) + km_step, 3)
            cur_matched = match_catalog_car_from_shm(tel.car_model)
            if cur_matched:
                self.touch_car_collection(cur_matched["id"], km_add=km_step)

            # Track real distance driven along active contracts (both 20.8 km Ring laps & Eifel drop-offs) & BTG runs
            act_j = self.save.get("active_job")
            if act_j and act_j.get("stage") == "dropoff":
                if act_j.get("kind") in ("tf_taxi", "tf_client_car"):
                    act_j["lap_driven_km"] = round(act_j.get("lap_driven_km", 0.0) + km_step, 3)
                else:
                    act_j["dropoff_driven_km"] = round(act_j.get("dropoff_driven_km", 0.0) + km_step, 3)
            if self.active_event and self.active_event.get("kind") in ("time_attack", "sprint") and self.active_event.get("lights_out"):
                self.active_event["ta_driven_km"] = round(float(self.active_event.get("ta_driven_km", 0.0)) + km_step, 3)

            act_btg = self.save.get("tf_active_run")
            if act_btg:
                act_btg["lap_driven_km"] = round(act_btg.get("lap_driven_km", 0.0) + km_step, 3)

            act_j_cur = self.save.get("active_job")
            in_client_car = bool(act_j_cur and act_j_cur.get("kind") in ("car_delivery", "tf_client_car") and act_j_cur.get("stage") != "pickup")
            if not self.save.get("active_rental") and not in_client_car:
                uid = self.save.get("active_car_uid")
                for oc in self.save["owned_cars"]:
                    if oc["uid"] == uid:
                        oc["odometer_km"] = round(oc.get("odometer_km", 0.0) + km_step, 3)
                        wear_mult = 2.0 if in_circuit_race else 1.0
                        wear_step = (km_step / self.SERVICE_INTERVAL_KM) * 100.0 * wear_mult
                        oc["wear_pct"] = min(100.0, round(oc.get("wear_pct", 0.0) + wear_step, 3))
                        oil_health = round(100.0 - oc["wear_pct"], 1)
                        if oil_health <= 20.0 and self._oil_warn_uid != uid:
                            self._oil_warn_uid = uid
                            car_nm = CAR_BY_ID.get(oc["car_id"], {}).get("name", oc["car_id"])
                            if oil_health <= 0.1:
                                self.notify(f"SERVICE OVERDUE: {car_nm} Oil & Brakes at 0% — service at Garage for High-Pay/VIP/Ring jobs!", "error", True)
                            else:
                                self.notify(f"SERVICE DUE SOON: {car_nm} Oil & Brakes at {oil_health:.0f}% — visit Garage soon.", "amber", False)
                        elif oil_health > 25.0 and self._oil_warn_uid == uid:
                            self._oil_warn_uid = ""
                        c_ins = self.get_car_insurance(oc)
                        if c_ins["active"]:
                            raw_ins = oc["insurance"]
                            new_rem = max(0.0, round(float(raw_ins.get("remaining_km", 0.0)) - km_step, 3))
                            raw_ins["remaining_km"] = new_rem
                            if 0.0 < new_rem <= 30.0 and not c_ins["track_exempt"] and self._ins_low_warn_uid != uid:
                                self._ins_low_warn_uid = uid
                                car_nm_low = CAR_BY_ID.get(oc["car_id"], {}).get("name", oc["car_id"])
                                self.notify(
                                    f"INSURANCE LOW: {car_nm_low} has {new_rem:.0f} km of {c_ins['short_label']} left — renew in Finances!",
                                    "amber", False
                                )
                            elif new_rem > 30.0 and self._ins_low_warn_uid == uid:
                                self._ins_low_warn_uid = ""
                            if new_rem <= 0.0:
                                car_nm = CAR_BY_ID.get(oc["car_id"], {}).get("name", oc["car_id"])
                                tier_k = c_ins["tier"]
                                clean_term = int(raw_ins.get("claims_this_term", 0)) == 0
                                sf_bonus_note = ""
                                if clean_term:
                                    cur_sf = max(-2, min(10, int(self.save.get("sf_class", 1))))
                                    if cur_sf < 10:
                                        self.save["sf_class"] = cur_sf + 1
                                        sf_bonus_note = f" · Clean Term +1 → {self.get_sf_info()['sf_label']}!"
                                raw_ins["tier"] = "expired"
                                raw_ins["remaining_km"] = 0.0
                                raw_ins["claims_this_term"] = 0
                                self.notify(
                                    f"INSURANCE EXPIRED: {car_nm} {c_ins['short_label']} ended{sf_bonus_note} — renew in Finances to accept road jobs!",
                                    "amber", True
                                )
            self.persist()

        # Notify once when driving an owned road-legal car whose insurance has expired
        if tel.connected and not self.save.get("active_rental"):
            act_uid_ins = self.save.get("active_car_uid")
            act_oc_ins = next((c for c in self.save.get("owned_cars", []) if c["uid"] == act_uid_ins), None)
            if act_oc_ins:
                ci_now = self.get_car_insurance(act_oc_ins)
                if not ci_now["track_exempt"] and not ci_now["road_valid"]:
                    if self._uninsured_notified_uid != act_uid_ins:
                        self._uninsured_notified_uid = act_uid_ins
                        cn_i = CAR_BY_ID.get(act_oc_ins["car_id"], {}).get("name", act_oc_ins["car_id"])
                        self.notify(f"NO INSURANCE: {cn_i} has expired road cover — renew in Finances!", "amber", True)
                elif self._uninsured_notified_uid == act_uid_ins:
                    self._uninsured_notified_uid = ""
        self._ins_low_warn_uid = ""

        # Sensitive Non-Recovering Comfort Check (Relaxed & Regular Taxi Only)
        prev_speed = self.last_speed
        dispatch_mgr.tick_comfort_and_arrivals(tel, dt, in_circuit_race)
        self.last_speed = tel.speed_kmh

        # Nutrition (100 - hunger) & Energy (100 - fatigue) ONLY deplete while actively driving in Eifel!
        # Low nutrition penalty: <=15% drains Energy 2x faster; 0% drains Energy 3x faster & blocks new jobs!
        recovering_now = home_recovering or paid_recovering
        driving = tel.connected and tel.speed_kmh > 3.0 and not tel.is_paused and not in_circuit_race
        if driving and not recovering_now:
            self.save["hunger"] = min(100.0, self.save["hunger"] + (float(self.bal("hunger_drain_per_min")) / 60.0) * dt)
            food_now = max(0.0, 100.0 - self.save["hunger"])
            hunger_ftg_mult = 3.0 if food_now <= 0.0 else (2.0 if food_now <= 15.0 else 1.0)
            fatigue_rate = (float(self.bal("fatigue_drain_per_min")) / 60.0) * (0.65 if now < self.energy_boost_until else 1.0) * hunger_ftg_mult
            self.save["fatigue"] = min(100.0, self.save["fatigue"] + fatigue_rate * dt)

        food_pct = max(0.0, 100.0 - self.save["hunger"])
        if food_pct > 25.0:
            self._hng_warn_tier = 0
        elif food_pct <= 0.0 and self._hng_warn_tier < 3:
            self._hng_warn_tier = 3
            self.notify("STARVING (0% NUTRITION): New jobs locked & Energy drains 3x faster! Eat at a Restaurant, Fuel Station, or Owned Garage.", "error", True)
        elif food_pct <= 15.0 and self._hng_warn_tier < 2:
            self._hng_warn_tier = 2
            self.notify(f"NUTRITION CRITICAL ({food_pct:.0f}%): Energy drains 2x faster & -20% job pay! Eat soon.", "error", True)
        elif food_pct < 25.0 and self._hng_warn_tier < 1:
            self._hng_warn_tier = 1
            self.notify(f"NUTRITION LOW ({food_pct:.0f}%): Stop at an Eifel Restaurant or Gas Station soon!", "amber", False)

        energy_pct = max(0.0, 100.0 - self.save["fatigue"])
        if energy_pct > 25.0:
            self._ftg_warn_tier = 0
        elif energy_pct <= 10.0 and self._ftg_warn_tier < 2:
            self._ftg_warn_tier = 2
            self.notify(f"ENERGY CRITICAL ({energy_pct:.0f}%): Micro-sleep tow (-600 EUR) at 0%! Sleep at a Hotel or Owned Garage.", "error", True)
        elif energy_pct < 20.0 and self._ftg_warn_tier < 1:
            self._ftg_warn_tier = 1
            self.notify(f"ENERGY LOW ({energy_pct:.0f}%): Rest at a Hotel or Owned Garage soon!", "amber", False)

        if self.save["fatigue"] >= 100.0:
            sleep_tow = float(self.bal("emergency_sleep_tow_fee"))
            self.sleep_blackout_ts = now
            self.save["balance"] -= sleep_tow
            self.record_tx(-sleep_tow, "Emergency tow", "other")
            self.save["fatigue"] = 50.0
            self._ftg_warn_tier = 0
            self.notify(f"EMERGENCY: 0% Energy Micro-Sleep! Towed (-{sleep_tow:.0f} EUR). Energy restored to 50%.", "error", True)

        # (Bank & Car Finance loans now repay automatically at 25% of every job/race/TT earning + manual early paydown)

        # Silent Per-Minute Rental Meter (tracked live in HUD, settled ONCE when you return/switch cars — zero minute spam!)
        rental = self.save.get("active_rental")
        if rental:
            if in_circuit_race:
                rental["last_billed_ts"] = float(rental.get("last_billed_ts", now)) + dt
            else:
                el_s = round(float(rental.get("elapsed_sec", 0.0)) + dt, 2)
                rental["elapsed_sec"] = el_s
                free_s = float(rental.get("free_sec", float(self.bal("test_drive_free_sec") or 600.0)))
                billable_s = max(0.0, el_s - free_s)
                if billable_s > 0.0 and not rental.get("trial_ended_notified") and free_s > 0.0:
                    rental["trial_ended_notified"] = True
                    r_rate = float(rental.get("rent_per_min", 0))
                    buy_hint = " Open Dealership to buy your first car!" if not self.save.get("owned_cars") else ""
                    self.notify(f"FREE TEST DRIVE ENDED ({rental['name']}) — Rent now {r_rate:.0f} €/min.{buy_hint}", "amber", True)
                acc_cost = round((billable_s / 60.0) * float(rental.get("rent_per_min", 0)), 2)
                rental["accrued_rent"] = acc_cost
                if self.save["balance"] < acc_cost:
                    if not self.unpaid_rental_lock:
                        self.unpaid_rental_lock = True
                        self.notify(
                            f"RENTAL LIMIT REACHED ({acc_cost:,.0f} € accrued) — Switch back to an owned car to settle!",
                            "error", False,
                        )
                else:
                    self.unpaid_rental_lock = False

        # Damage Detection, Smart No-Fault Heuristic & Garage Repair Billing
        if tel.connected:
            cur_dmg = tel.total_damage
            cur_pct = min(100.0, round(cur_dmg * 100.0, 1))
            job = self.save.get("active_job")
            driving_client_car = bool(job and job.get("kind") in ("car_delivery", "tf_client_car") and job.get("stage") != "pickup")
            in_active_dropoff = bool(job and job.get("stage") == "dropoff")
            active_oc = None
            if not rental and not driving_client_car:
                uid = self.save.get("active_car_uid")
                active_oc = next((c for c in self.save["owned_cars"] if c["uid"] == uid), None)

            if self.last_damage is None:
                # Always sync clean 0% damage state on connect/garage return so stale DMG badges clear immediately
                if active_oc and cur_pct < 0.5 and float(active_oc.get("damage_pct", 0.0)) > 0.0:
                    active_oc["damage_pct"] = 0.0
                    self.persist()
                elif rental and cur_pct < 0.5 and float(rental.get("damage_pct", 0.0)) > 0.0:
                    rental["damage_pct"] = 0.0
                    self.persist()
            if self.last_damage is not None:
                delta_dmg = cur_dmg - self.last_damage

                # 1. Damage INCREASED (>= 1% bodywork hit)
                if delta_dmg >= 0.01:
                    front_delta = max(0.0, tel.damage[0] - self.last_damage_vec[0])
                    rear_delta = max(0.0, tel.damage[1] - self.last_damage_vec[1])
                    left_delta = max(0.0, tel.damage[2] - self.last_damage_vec[2])
                    right_delta = max(0.0, tel.damage[3] - self.last_damage_vec[3])
                    center_delta = max(0.0, tel.damage[4] - self.last_damage_vec[4]) if len(tel.damage) > 4 else 0.0
                    side_delta = max(left_delta, right_delta)
                    # Physics-verified No-Fault Heuristic:
                    # 0) Never award Not-At-Fault when backing up (gear == 0 / reverse in AC EVO SHM!)
                    # 1) Stationary/slow roll hit (<8 km/h before impact, NOT reversing)
                    # 2) Speed INCREASED across impact (+3 km/h — a static wall can never push you faster!)
                    # 3) Clean rear-end hit while not reversing
                    # 4) Sudden side-impact (T-bone / oncoming glance) with strong lateral delta-V while holding lane
                    reversing = bool(tel.gear <= 0 and (prev_speed > 0.8 or tel.speed_kmh > 0.8 or tel.gas > 0.15))
                    was_stationary = (prev_speed < 8.0) and not reversing
                    tiny_curb_accel = (tel.gas > 0.85 and delta_dmg < 0.03 and front_delta < 0.01 and rear_delta < 0.01)
                    pushed_faster = (tel.speed_kmh > prev_speed + 3.0 and delta_dmg >= 0.015 and not tiny_curb_accel and not reversing)
                    rear_hit = (
                        rear_delta > 0.02
                        and rear_delta > front_delta * 1.5
                        and not reversing
                        and tel.gear > 0
                        and (tel.speed_kmh >= prev_speed - 6.0 or prev_speed < 8.0)
                    )
                    lat_g = abs(float(tel.acc_g[0])) if tel.acc_g else 0.0
                    side_hit = (
                        side_delta > 0.025
                        and side_delta > front_delta * 1.4
                        and lat_g >= 1.3
                        and not reversing
                        and tel.speed_kmh >= prev_speed * 0.55
                    )
                    oncoming_glance = (
                        front_delta > 0.04
                        and side_delta > 0.025
                        and lat_g >= 1.6
                        and not reversing
                        and (prev_speed - tel.speed_kmh) < 25.0
                    )
                    chassis_only_jump = (center_delta > 0.02 and front_delta < 0.005 and rear_delta < 0.005 and side_delta < 0.005)
                    clear_headon_wall = (front_delta > 0.05 and rear_delta < 0.005 and side_delta < 0.01 and (prev_speed - tel.speed_kmh) > 30.0)
                    not_at_fault = (was_stationary or pushed_faster or rear_hit or side_hit or oncoming_glance) and not chassis_only_jump and not reversing

                    if active_oc:
                        active_oc["crashes"] = active_oc.get("crashes", 0) + 1
                        active_oc["damage_pct"] = cur_pct
                    elif rental:
                        rental["damage_pct"] = cur_pct

                    dr = self.save.get("active_daily_race")
                    if self.active_event is not None:
                        self.active_event["race_damage"] = round(self.active_event.get("race_damage", 0.0) + delta_dmg, 3)
                    if dr:
                        dr["race_damage"] = round(dr.get("race_damage", 0.0) + delta_dmg, 3)
                        self.notify(f"RACE CONTACT: Bodywork damage now {cur_pct:.0f}%.", "amber", True)
                    elif self.active_event is not None:
                        self.notify(f"EVENT CONTACT: Bodywork damage now {cur_pct:.0f}%.", "amber", False)
                    elif not_at_fault:
                        self.save["free_repair_credit"] = True
                        self.last_crash_dispute = None
                        self.notify(
                            f"NOT AT FAULT ({cur_pct:.0f}% dmg): No penalty! Free repair authorized at next garage.",
                            "ok", True
                        )
                    else:
                        deduct = 0.0
                        c_loss = 0.0
                        cc_loss = 0.0
                        ring_dmg_delta = 0.0
                        dmg_pct_step = round(delta_dmg * 100.0, 1)
                        if driving_client_car:
                            raw_ded = round(delta_dmg * 450.0, 2)
                            vk_cov = self.has_any_vollkasko()
                            deduct = round(raw_ded * 0.50, 2) if vk_cov else raw_ded
                            job["damage_penalty"] = round(job.get("damage_penalty", 0.0) + deduct, 2)
                            old_cc = float(job.get("car_condition", 100.0))
                            new_cc = max(0.0, round(100.0 - cur_pct, 1))
                            cc_loss = max(0.0, round(old_cc - new_cc, 1))
                            job["car_condition"] = new_cc
                            if job.get("kind") == "tf_client_car":
                                ring_dmg_delta = dmg_pct_step
                                job["ring_dmg_pct"] = min(100.0, round(float(job.get("ring_dmg_pct", 0.0)) + dmg_pct_step, 1))
                                if job.get("urgency") == "daredevil" and in_active_dropoff:
                                    thrill = min(35.0, max(18.0, round(delta_dmg * 120.0 + 18.0, 1)))
                                    job["adrenaline"] = min(100.0, round(job.get("adrenaline", 25.0) + thrill, 1))
                                    job["adrenaline_surging"] = True
                                    c_loss = 0.0
                            vk_txt = " (-50% Full Cover excess)" if vk_cov else ""
                            self.notify(f"CLIENT CAR DAMAGED ({cur_pct:.0f}%): -{deduct:.0f} EUR penalty{vk_txt}! Repair at garage.", "error", True)
                            self.trigger_flash("car", "error")
                        else:
                            self.notify(f"CAR DAMAGED ({cur_pct:.0f}%): Drive to an Official Garage to repair!", "error", True)
                            if in_active_dropoff and job and job.get("kind") not in ("car_delivery", "tf_client_car"):
                                is_ring_taxi = (job.get("kind") == "tf_taxi")
                                deduct = round(delta_dmg * (350.0 if is_ring_taxi else 180.0), 2)
                                job["damage_penalty"] = round(job.get("damage_penalty", 0.0) + deduct, 2)
                                job["clean_drive_sec"] = 0.0
                                if is_ring_taxi:
                                    ring_dmg_delta = dmg_pct_step
                                    job["ring_dmg_pct"] = min(100.0, round(float(job.get("ring_dmg_pct", 0.0)) + dmg_pct_step, 1))
                                    job["car_condition"] = max(0.0, round(100.0 - job["ring_dmg_pct"], 1))
                                if job.get("kind") in ("taxi", "tf_taxi") and job.get("urgency") == "daredevil":
                                    thrill = min(35.0, max(20.0, round(delta_dmg * 140.0 + 20.0, 1)))
                                    job["adrenaline"] = min(100.0, round(job.get("adrenaline", 25.0) + thrill, 1))
                                    job["adrenaline_surging"] = True
                                    c_loss = 0.0
                                    self.trigger_flash("thrill", "ok")
                                    self.notify(f"DAREDEVIL LOVED THAT! Adrenaline +{thrill:.0f}% (watch the car!).", "ok", False)
                                elif job.get("kind") == "taxi":
                                    if job.get("urgency") == "chauffeur":
                                        c_loss = 38.0
                                        job["comfort"] = max(0.0, round(job.get("comfort", 100.0) - c_loss, 1))
                                    elif job.get("urgency") != "hurry":
                                        c_loss = 30.0
                                        job["comfort"] = max(0.0, round(job.get("comfort", 100.0) - c_loss, 1))
                                    self.trigger_flash("car", "error")
                                elif job.get("kind") == "freight":
                                    # ALL freight tiers take cargo damage on car accidents (fragile takes more)
                                    if job.get("urgency") == "fragile":
                                        c_loss = min(45.0, round(delta_dmg * 140.0 + 18.0, 1))
                                    else:
                                        c_loss = min(40.0, round(delta_dmg * 110.0 + 12.0, 1))
                                    job["comfort"] = max(0.0, round(job.get("comfort", 100.0) - c_loss, 1))
                                    self.trigger_flash("cargo", "error")
                                else:
                                    self.trigger_flash("car", "error")
                            else:
                                self.trigger_flash("car", "error")
                        # Anti-abuse gate: only offer manual MP rammer dispute if crash isn't a clear solo head-on wall or chassis jump (<2 claims/hr)
                        recent_claims = [float(t) for t in self.save.get("manual_dispute_ts", []) if now - float(t) < 3600.0]
                        if not clear_headon_wall and not chassis_only_jump and len(recent_claims) < 2:
                            self.last_crash_dispute = {
                                "ts": now,
                                "job_id": job["id"] if (driving_client_car or in_active_dropoff) and job else "",
                                "penalty": deduct,
                                "comfort_loss": c_loss,
                                "car_cond_loss": cc_loss,
                                "ring_dmg_delta": ring_dmg_delta,
                                "dmg_pct": cur_pct,
                            }
                        else:
                            self.last_crash_dispute = None
                        self.record_sponsor_event("crash", crash_pct=round(delta_dmg * 100.0, 1))
                    self.persist(immediate=True)

                # 2. Damage DECREASED (Repaired in garage)
                elif delta_dmg <= -0.01:
                    repaired_amt = abs(delta_dmg)
                    if active_oc:
                        active_oc["damage_pct"] = cur_pct
                    elif rental:
                        rental["damage_pct"] = cur_pct

                    if self.save.get("free_repair_credit"):
                        self.save["free_repair_credit"] = False
                        self.notify("NOT-AT-FAULT REPAIR COMPLETED: 0 EUR charged (Liability covered)!", "ok", True)
                    elif not driving_client_car:
                        at_owned_garage = bool(self.current_garage and self.current_garage[0]["id"] in self.save["owned_garages"])
                        rep_cid = active_oc["car_id"] if active_oc else (rental["car_id"] if rental else "")
                        car_nm = CAR_BY_ID.get(rep_cid, {}).get("name", "Car")
                        ev_rep = self.evaluate_damage_zones(self.last_damage_vec, rep_cid, at_owned_garage, active_oc)
                        rep_lines = (
                            [{"label": f"{z['name']} ({z['pct']:.0f}%)", "amount": f"{z['cost']:,.0f} €" if z["cost"] > 0 else "incl."} for z in ev_rep["zones"]]
                            if ev_rep else []
                        )
                        rep_items = (
                            [(f"{z['name']} ({z['pct']:.0f}%)", z["cost"]) for z in ev_rep["zones"] if z["cost"] > 0]
                            if ev_rep else [(f"{car_nm} repair", 0.0)]
                        )
                        raw_repair = self.calc_repair_cost(rep_cid, repaired_amt, at_owned_garage)
                        sp = self.get_active_sponsor_spec()
                        sp_disc = float(sp["perks"].get("repair_disc", 0.0)) if sp else 0.0
                        sp_saved = round(raw_repair * sp_disc, 2)
                        after_sp = round(max(0.0, raw_repair - sp_saved), 2)
                        c_ins = self.get_car_insurance(active_oc)
                        # Prevent double-charging when AC EVO resets car damage to 0% inside or right after a Race/TA/Sprint!
                        near_event_reset = bool(
                            self.active_event is not None
                            or (now - float(getattr(self, "_last_event_end_ts", 0.0)) <= 25.0)
                            or self.pending_event_receipt is not None
                        )
                        if near_event_reset and after_sp > 0.5:
                            per = self.pending_event_receipt
                            self.save["balance"] = round(self.save["balance"] - after_sp, 2)
                            self.record_tx(-after_sp, "Event repair", "repairs", items=rep_items if sum(a for _, a in rep_items) > 0 else [(f"{car_nm} event repair", after_sp)], show_receipt=False, title="REPAIR RECEIPT")
                            if per is not None:
                                per.setdefault("lines", []).append({"label": f"Repair ({car_nm})", "amount": f"-{after_sp:,.0f} €", "pos": False})
                                per["net_total"] = round(float(per.get("net_total", 0.0)) - after_sp, 2)
                                per["repair_included"] = True
                            else:
                                self._deferred_event_repair = round(float(self._deferred_event_repair or 0.0) + after_sp, 2)
                            self.persist(immediate=True)
                        elif after_sp <= 0.5:
                            self.notify(f"GARAGE REPAIR: 0 EUR (100% covered by {sp['name']})!", "ok", True)
                        elif c_ins["active"] and c_ins["tier"] == "vollkasko":
                            deduct = self.VOLLKASKO_DEDUCTIBLE
                            if after_sp > deduct:
                                self.pending_repair_choice = {
                                    "ts": now,
                                    "uid": active_oc["uid"] if active_oc else "",
                                    "car_name": car_nm,
                                    "cash_cost": after_sp,
                                    "deductible": deduct,
                                    "sp_saved": sp_saved,
                                    "sp_name": sp["name"] if sp else "",
                                    "lines": rep_lines,
                                    "items": rep_items,
                                    "tags": ev_rep["tags"] if ev_rep else [],
                                }
                                self.notify(
                                    f"GARAGE REPAIR ({after_sp:,.0f} EUR): Choose Full Cover (-{deduct:.0f} EUR · -2 Rating) or Pay Cash to keep Driver Rating!",
                                    "info", False
                                )
                            else:
                                self.save["balance"] -= after_sp
                                self.record_tx(-after_sp, "Garage repair", "repairs", items=rep_items if sum(a for _, a in rep_items) > 0 else [(f"{car_nm} repair", after_sp)], title="REPAIR RECEIPT")
                                self.notify(
                                    f"GARAGE REPAIR: -{after_sp:,.0f} EUR (Under {deduct:.0f} EUR deductible — Driver Rating protected!).",
                                    "info", True
                                )
                        else:
                            self.save["balance"] -= after_sp
                            self.record_tx(-after_sp, "Garage repair", "repairs", items=rep_items if sum(a for _, a in rep_items) > 0 else [(f"{car_nm} repair", after_sp)], title="REPAIR RECEIPT")
                            sp_note = f" ({sp['name']} -{sp_saved:,.0f}€)" if sp_saved > 0 else f" ({c_ins['short_label']} · {cur_pct:.0f}%)"
                            self.notify(f"GARAGE REPAIR: -{after_sp:,.0f} EUR billed{sp_note}.", "amber", True)
                    self.persist(immediate=True)
            else:
                if active_oc:
                    active_oc["damage_pct"] = cur_pct
                elif rental:
                    rental["damage_pct"] = cur_pct

            # Only sync client car condition once actually picked up (and only if not waived by free_repair_credit!)
            if driving_client_car and not self.save.get("free_repair_credit"):
                job["car_condition"] = max(0.0, round(100.0 - cur_pct, 1))
            self.last_damage = cur_dmg
            self.last_damage_vec = list(tel.damage)

        if isinstance(self.save.get("manual_dispute_ts"), list) and len(self.save["manual_dispute_ts"]) > 12:
            self.save["manual_dispute_ts"] = [float(t) for t in self.save["manual_dispute_ts"] if now - float(t) < 86400.0][-12:]
        if self._parked_entry_fuel is None and self._event_start_fuel is not None and tel.connected and tel.fuel > 0.0 and self.active_event is None and (now - float(getattr(self, "_last_event_end_ts", 0.0)) <= 20.0):
            # Capture auto-refuel performed by AC EVO when returning from Race/TA to Free Roam
            ev_fuel_add = float(tel.fuel) - float(self._event_start_fuel)
            if 0.5 <= ev_fuel_add <= 120.0:
                rate_ev = float(self.bal("fuel_price_per_liter"))
                fc_ev = round(ev_fuel_add * rate_ev, 2)
                self._event_start_fuel = None
                self.save["balance"] = round(self.save["balance"] - fc_ev, 2)
                self.record_tx(-fc_ev, "Event fuel", "fuel", items=[(f"Event refuel {ev_fuel_add:.1f} L @ {rate_ev:.2f} €/L", fc_ev)], show_receipt=False, title="FUEL RECEIPT")
                per_ev = self.pending_event_receipt
                if per_ev is not None:
                    per_ev.setdefault("lines", []).append({"label": f"Fuel ({ev_fuel_add:.1f} L)", "amount": f"-{fc_ev:,.0f} €", "pos": False})
                    per_ev["net_total"] = round(float(per_ev.get("net_total", 0.0)) - fc_ev, 2)
                else:
                    self._deferred_event_fuel = round(float(self._deferred_event_fuel or 0.0) + fc_ev, 2)
                self.persist(immediate=True)
        # Keep existing flush logic
        self.flush_if_dirty()

    def refresh_used_cars(self):
        """Generates 8 realistic German second-hand (mobile.de style) listings with mileage-based depreciation."""
        road_cars = [c for c in CAR_CATALOG if c["legal"] and c["price"] <= 700000]
        everyday = [c for c in road_cars if c["price"] <= 85000]
        sports = [c for c in road_cars if 85000 < c["price"] <= 240000]
        exotics = [c for c in road_cars if 240000 < c["price"] <= 700000]

        picks = []
        picks += random.sample(everyday, min(4, len(everyday)))
        picks += random.sample(sports, min(3, len(sports)))
        picks += random.sample(exotics, min(1, len(exotics)))

        deals = []
        for idx, c in enumerate(picks):
            p = c["price"]
            if p <= 85000:
                mileage = random.randint(24000, 138000)
                # Realistic German market depreciation: ~18% to 38% scaled by km
                discount = round(min(0.40, max(0.16, 0.14 + (mileage / 140000.0) * 0.24 + random.uniform(-0.03, 0.03))), 2)
            elif p <= 240000:
                mileage = random.randint(12000, 74000)
                # Premium sports/GT cars depreciate ~14% to 30%
                discount = round(min(0.32, max(0.12, 0.11 + (mileage / 85000.0) * 0.18 + random.uniform(-0.02, 0.02))), 2)
            else:
                mileage = random.randint(4500, 26000)
                # Collector / supercar low-mileage listings: ~7% to 15%
                discount = round(min(0.16, max(0.06, 0.06 + (mileage / 35000.0) * 0.09 + random.uniform(-0.01, 0.02))), 2)

            v_name, t_name = pick_random_variant_trim(c["id"])
            used_price = int(round((p * (1.0 - discount)) / 100.0) * 100)
            deals.append({
                "uid": f"used_{idx}",
                "car_id": c["id"],
                "name": c["name"],
                "variant_name": v_name,
                "trim_name": t_name,
                "tire": "eco",
                "used_price": used_price,
                "discount_pct": int(round(discount * 100)),
                "mileage_km": mileage,
                "cargo": c["cargo"],
                "seats": c["seats"]
            })
        self.used_cars = deals
