import ctypes
from ctypes import wintypes
import math
import struct
import time

kernel32 = ctypes.windll.kernel32
FILE_MAP_READ = 0x0004
kernel32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.OpenFileMappingW.restype = wintypes.HANDLE
kernel32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
kernel32.MapViewOfFile.restype = ctypes.c_void_p
kernel32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
kernel32.UnmapViewOfFile.restype = wintypes.BOOL
kernel32.GetLastError.restype = wintypes.DWORD


class TelemetryState:
    def __init__(self):
        self.connected = False
        self.is_paused = False
        self.status_msg = "Waiting for AC EVO shared memory..."
        self.packet_id = -1
        self.session_type = 0
        self.graphics_status = 0
        self.flag_type = 0
        self.car_model = "Not Connected"
        self.track = "eifel_freeroam"
        self.session_name = ""
        self.speed_kmh = 0.0
        self.gas = 0.0
        self.gear = 1
        self.acc_g = [0.0, 0.0, 0.0]
        self.fuel = 45.0
        self.max_fuel = 60.0
        self.damage = [0.0, 0.0, 0.0, 0.0, 0.0]
        self.total_damage = 0.0
        self.coords = [0.0, 0.0, 0.0]
        self.heading_xz = None  # Unit (hx, hz) car nose direction in world XZ space
        self.tyre_compound = "street"
        self.completed_laps = 0
        self.current_lap_sec = 0.0
        self.last_lap_sec = 0.0
        self.best_lap_sec = 0.0
        self.clock_sec = -1.0  # In-game time of day in seconds (0..86400), -1 if unavailable
        self.raw_preview = {}


class Win32ShmView:
    def __init__(self, primary_name: str, read_bytes: int = 4096):
        bare = primary_name.replace("Local\\", "").replace("Global\\", "")
        self.candidates = list(dict.fromkeys([primary_name, f"Local\\{bare}", bare, f"Global\\{bare}"]))
        self.read_bytes = read_bytes
        self.h_map = None
        self.ptr = None
        self.active_name = ""
        self.last_error = 0

    def open(self) -> bool:
        if self.ptr:
            return True
        for cand in self.candidates:
            h_map = kernel32.OpenFileMappingW(FILE_MAP_READ, False, cand)
            if not h_map:
                self.last_error = kernel32.GetLastError()
                continue
            ptr = kernel32.MapViewOfFile(h_map, FILE_MAP_READ, 0, 0, self.read_bytes)
            if not ptr:
                self.last_error = kernel32.GetLastError()
                kernel32.CloseHandle(h_map)
                continue
            self.h_map = h_map
            self.ptr = ptr
            self.active_name = cand
            self.last_error = 0
            return True
        return False

    def read(self) -> bytes:
        if not self.ptr and not self.open():
            return b""
        try:
            return ctypes.string_at(self.ptr, self.read_bytes)
        except Exception:
            self.close()
            return b""

    def close(self):
        if self.ptr:
            try:
                kernel32.UnmapViewOfFile(self.ptr)
            except Exception:
                pass
            self.ptr = None
        if self.h_map:
            try:
                kernel32.CloseHandle(self.h_map)
            except Exception:
                pass
            self.h_map = None


class ACEvoTelemetryReader:
    def __init__(self, config: dict):
        self.config = config
        self.state = TelemetryState()
        self.v_phys = Win32ShmView(config["shm_physics"], 4096)
        self.v_gfx = Win32ShmView(config["shm_graphics"], 4096)
        self.v_stat = Win32ShmView(config["shm_static"], 4096)
        self._last_pkt = -1
        self._stale_polls = 0
        self._prev_g_snap = None
        self._prev_p_snap = None
        self._prev_move_xz = None
        self._heading_sign = 1.0
        self._clk_scan_prev = None   # (monotonic_ts, {offset: float_val})
        self._clk_scan_hits = {}     # {offset: consecutive_match_count}
        self._clk_last_scan_ts = 0.0

    def close(self):
        self.v_phys.close()
        self.v_gfx.close()
        self.v_stat.close()

    def _read_text(self, buf: bytes, offset: int, max_chars: int = 33) -> str:
        """Reads null-terminated ASCII/UTF-8 (AC EVO 0.10) or UTF-16LE strings."""
        if offset < 0 or offset >= len(buf):
            return ""
        # Detect UTF-16LE (printable char followed by null byte) vs ASCII/UTF-8
        if offset + 3 < len(buf) and 32 <= buf[offset] < 127 and buf[offset + 1] == 0:
            end = min(len(buf), offset + max_chars * 2)
            try:
                return buf[offset:end].decode("utf-16-le", errors="ignore").split("\x00")[0].strip()
            except Exception:
                return ""
        end = min(len(buf), offset + max_chars)
        try:
            raw = buf[offset:end].split(b"\x00")[0]
            return raw.decode("utf-8", errors="ignore").strip()
        except Exception:
            return ""

    def auto_scan_offsets(self) -> tuple[bool, str]:
        """Scans live AC EVO shared memory for world-scale 3D coordinates & G-forces while moving."""
        g_buf = self.v_gfx.read()
        p_buf = self.v_phys.read()
        if not g_buf or not p_buf:
            return False, "Connect to AC EVO and drive in Free Roam before scanning."

        if self._prev_g_snap is None or self._prev_p_snap is None:
            self._prev_g_snap = g_buf[:2048]
            self._prev_p_snap = p_buf[:2048]
            return False, "Snapshot 1 captured! Drive 20+ meters and click Auto-Scan again."

        best_coord_off = None
        best_coord_src = "physics"
        best_mag = -1.0
        for src_name, prev_b, cur_b, limit in (
            ("physics", self._prev_p_snap, p_buf, 1200),
            ("graphics", self._prev_g_snap, g_buf, 1600),
        ):
            for off in range(16, limit, 4):
                x1, y1, z1 = struct.unpack_from("<3f", prev_b, off)
                x2, y2, z2 = struct.unpack_from("<3f", cur_b, off)
                if any(math.isnan(v) or math.isinf(v) for v in (x1, y1, z1, x2, y2, z2)):
                    continue
                if -20000 <= x2 <= 20000 and -500 <= y2 <= 1800 and -20000 <= z2 <= 20000:
                    delta_xz = math.hypot(x2 - x1, z2 - z1)
                    if 3.0 <= delta_xz <= 800.0 and abs(y2 - y1) < 120.0:
                        mag = math.hypot(x2, z2)
                        if mag > best_mag:
                            best_mag = mag
                            best_coord_off = off
                            best_coord_src = src_name

        found_g_off = None
        for off in range(16, 1024, 4):
            gx1, gy1, gz1 = struct.unpack_from("<3f", self._prev_p_snap, off)
            gx2, gy2, gz2 = struct.unpack_from("<3f", p_buf, off)
            if any(math.isnan(v) or math.isinf(v) for v in (gx1, gy1, gx2, gy2, gz2)):
                continue
            if -5.0 <= gx2 <= 5.0 and -2.5 <= gy2 <= 2.5 and -5.0 <= gz2 <= 5.0:
                if abs(gx2 - gx1) > 0.03 or abs(gz2 - gz1) > 0.03:
                    found_g_off = off
                    break

        self._prev_g_snap = None
        self._prev_p_snap = None
        self._prev_move_xz = None
        self._heading_sign = 1.0
        self._clk_scan_prev = None   # (monotonic_ts, {offset: float_val})
        self._clk_scan_hits = {}     # {offset: consecutive_match_count}
        self._clk_last_scan_ts = 0.0
        msg_parts = []
        if best_coord_off is not None:
            if best_coord_src == "physics":
                self.config["offsets"]["physics_tyre_contact_point"] = best_coord_off
                msg_parts.append(f"PhysCoords -> {best_coord_off}")
            else:
                self.config["offsets"]["graphics_car_coordinates"] = best_coord_off
                msg_parts.append(f"GfxCoords -> {best_coord_off}")
        if found_g_off is not None:
            self.config["offsets"]["physics_acc_g"] = found_g_off
            msg_parts.append(f"AccG -> {found_g_off}")

        if msg_parts:
            return True, "Auto-Scan locked: " + " | ".join(msg_parts)
        return False, "No moving coordinates detected. Drive 20+ meters between clicks."

    def poll(self) -> TelemetryState:
        off = self.config["offsets"]
        p_buf = self.v_phys.read()
        g_buf = self.v_gfx.read()

        if not p_buf or not g_buf:
            self.state.connected = False
            self.state.is_paused = False
            self.state.status_msg = (
                f"SHM Not Found (phys err={self.v_phys.last_error}, gfx err={self.v_gfx.last_error}). "
                f"Enter an active driving session in AC EVO (Free Roam or track)."
            )
            return self.state

        try:
            pkt_id = struct.unpack_from("<i", p_buf, off["physics_packet_id"])[0]
            gas = struct.unpack_from("<f", p_buf, 4)[0] if len(p_buf) >= 20 else 0.0
            gear = struct.unpack_from("<i", p_buf, 16)[0] if len(p_buf) >= 20 else 1
            fuel = struct.unpack_from("<f", p_buf, off["physics_fuel"])[0]
            speed = struct.unpack_from("<f", p_buf, off["physics_speed_kmh"])[0]
            acc_g = list(struct.unpack_from("<3f", p_buf, off.get("physics_acc_g", 44)))
            dmg = list(struct.unpack_from("<5f", p_buf, off["physics_car_damage"]))
            g_status = struct.unpack_from("<i", g_buf, off.get("graphics_status", 4))[0]
            g_sess = struct.unpack_from("<i", g_buf, off.get("graphics_session", 8))[0] if len(g_buf) >= 12 else 0
            flg = 0

            # World coordinates & instantaneous car nose heading from exact 4-wheel tyreContactPoint[4][3] (@420)
            tcp_off = off.get("physics_tyre_contact_point", 420)
            heading_xz = self.state.heading_xz
            if tcp_off >= 0 and tcp_off + 48 <= len(p_buf):
                pts = [struct.unpack_from("<3f", p_buf, tcp_off + i * 12) for i in range(4)]
                if all(not math.isnan(v) and not math.isinf(v) and -50000 <= v <= 50000 for pt in pts for v in pt):
                    coords = [sum(pt[ax] for pt in pts) / 4.0 for ax in range(3)]
                    # Front axle midpoint (FL+FR) minus Rear axle midpoint (RL+RR) gives exact heading even while parked!
                    fx = (pts[0][0] + pts[1][0]) * 0.5
                    fz = (pts[0][2] + pts[1][2]) * 0.5
                    rx = (pts[2][0] + pts[3][0]) * 0.5
                    rz = (pts[2][2] + pts[3][2]) * 0.5
                    hx, hz = fx - rx, fz - rz
                    hlen = math.hypot(hx, hz)
                    if hlen > 0.4:
                        hx /= hlen
                        hz /= hlen
                        # Auto-calibrate sign against forward velocity so wheel-index ordering can never flip 180 deg
                        if self._prev_move_xz is not None and abs(speed) > 12.0 and gear >= 2:
                            mx = coords[0] - self._prev_move_xz[0]
                            mz = coords[2] - self._prev_move_xz[1]
                            mlen = math.hypot(mx, mz)
                            if 0.4 <= mlen <= 80.0:
                                dot_fwd = (hx * mx + hz * mz) / mlen
                                if dot_fwd < -0.5:
                                    self._heading_sign = -1.0
                                elif dot_fwd > 0.5:
                                    self._heading_sign = 1.0
                        heading_xz = (hx * self._heading_sign, hz * self._heading_sign)
                    if self._prev_move_xz is None or math.hypot(coords[0] - self._prev_move_xz[0], coords[2] - self._prev_move_xz[1]) >= 0.6:
                        self._prev_move_xz = (coords[0], coords[2])
                else:
                    coords = list(struct.unpack_from("<3f", g_buf, off.get("graphics_car_coordinates", 132)))
            else:
                coords = list(struct.unpack_from("<3f", g_buf, off.get("graphics_car_coordinates", 132)))

            tyre = self._read_text(g_buf, off.get("graphics_tyre_compound", 256), 33)
            gfx_car = self._read_text(g_buf, off.get("graphics_car_model", 3086), 48)

            # Official AC EVO lap timer fields from SPageFileGraphic (completedLaps@132, iCurrentTime@140, iLastTime@144, iBestTime@148)
            comp_laps = 0
            cur_lap_s = 0.0
            last_lap_s = 0.0
            best_lap_s = 0.0
            clock_s = -1.0
            if len(g_buf) >= 152:
                cl_raw = struct.unpack_from("<i", g_buf, off.get("graphics_completed_laps", 132))[0]
                ict_raw = struct.unpack_from("<i", g_buf, off.get("graphics_i_current_time", 140))[0]
                ilt_raw = struct.unpack_from("<i", g_buf, off.get("graphics_i_last_time", 144))[0]
                ibt_raw = struct.unpack_from("<i", g_buf, off.get("graphics_i_best_time", 148))[0]
                if 0 <= cl_raw <= 1000:
                    comp_laps = cl_raw
                if 500 <= ict_raw <= 3600000:
                    cur_lap_s = round(ict_raw / 1000.0, 3)
                if 5000 <= ilt_raw <= 3600000:
                    last_lap_s = round(ilt_raw / 1000.0, 3)
                if 5000 <= ibt_raw <= 3600000:
                    best_lap_s = round(ibt_raw / 1000.0, 3)
            clk_off = off.get("graphics_clock", 1628)
            if clk_off >= 0 and clk_off + 4 <= len(g_buf):
                c_raw = struct.unpack_from("<f", g_buf, clk_off)[0]
                if not math.isnan(c_raw) and not math.isinf(c_raw) and 60.0 <= c_raw < 86400.0:
                    clock_s = round(c_raw, 1)
            # AC EVO shifts SPageFileGraphic offsets across patches; auto-scan live buffer
            # for a float32 time-of-day (seconds in [60, 86400)) advancing monotonically.
            if clock_s < 0.0 and g_status == 2 and len(g_buf) >= 256:
                now_m = time.monotonic()
                if now_m - self._clk_last_scan_ts >= 0.9:
                    self._clk_last_scan_ts = now_m
                    skip_offs = {
                        off.get("graphics_car_coordinates", 132),
                        off.get("graphics_completed_laps", 132),
                        off.get("graphics_i_current_time", 140),
                        off.get("graphics_i_last_time", 144),
                        off.get("graphics_i_best_time", 148),
                    }
                    scan_end = min(len(g_buf) - 4, 3000)
                    cur_cands = {}
                    for o in range(160, scan_end, 4):
                        if o in skip_offs:
                            continue
                        v = struct.unpack_from("<f", g_buf, o)[0]
                        if not math.isnan(v) and not math.isinf(v) and 60.0 <= v < 86400.0:
                            cur_cands[o] = v
                    if self._clk_scan_prev is not None:
                        prev_t, prev_c = self._clk_scan_prev
                        dt_s = now_m - prev_t
                        if 0.4 <= dt_s <= 10.0:
                            new_hits = {}
                            best_o = -1
                            best_err = 1e9
                            for o, v in cur_cands.items():
                                pv = prev_c.get(o)
                                if pv is None:
                                    continue
                                dv = v - pv
                                if dv < -43200.0:
                                    dv += 86400.0
                                # Accept 0.5x to 60x in-game time multiplier
                                if 0.5 * dt_s <= dv <= 60.0 * dt_s:
                                    h = self._clk_scan_hits.get(o, 0) + 1
                                    new_hits[o] = h
                                    if h >= 3:
                                        # Prefer closest to 1x real-time
                                        err = abs(dv / dt_s - 1.0)
                                        if err < best_err:
                                            best_err = err
                                            best_o = o
                            self._clk_scan_hits = new_hits
                            if best_o >= 0:
                                off["graphics_clock"] = best_o
                                clock_s = round(cur_cands[best_o], 1)
                                self._clk_scan_prev = None
                                self._clk_scan_hits = {}
                            else:
                                self._clk_scan_prev = (now_m, cur_cands)
                        else:
                            self._clk_scan_prev = (now_m, cur_cands)
                            self._clk_scan_hits = {}
                    else:
                        self._clk_scan_prev = (now_m, cur_cands)

            if pkt_id == self._last_pkt:
                self._stale_polls += 1
            else:
                self._stale_polls = 0
                self._last_pkt = pkt_id

            paused = (g_status in (0, 1, 3)) or (self._stale_polls >= 5)

            car_model = gfx_car or self.state.car_model
            track = self.state.track
            max_fuel = self.state.max_fuel
            sess_name_raw = ""
            sess = 2 if g_sess == 2 else 0
            s_buf = self.v_stat.read()
            if s_buf:
                if not gfx_car:
                    cm = self._read_text(s_buf, off.get("static_car_model", 68), 33)
                    if cm:
                        car_model = cm
                tr = self._read_text(s_buf, off.get("static_track", 136), 33)
                sess_name_raw = self._read_text(s_buf, off.get("static_session_name", 36), 33)
                sess_name = sess_name_raw.lower()
                if "race" in sess_name:
                    sess = 2
                mf_off = off.get("static_max_fuel", 324)
                mf = struct.unpack_from("<f", s_buf, mf_off)[0] if mf_off + 4 <= len(s_buf) else 0.0
                if tr:
                    track = tr
                if 1.0 <= mf <= 500.0:
                    max_fuel = mf

            speed = speed if (not math.isnan(speed) and -50 <= speed <= 600) else 0.0
            fuel = fuel if (not math.isnan(fuel) and 0 <= fuel <= 500) else 0.0
            acc_g = [g if (not math.isnan(g) and -15.0 <= g <= 15.0) else 0.0 for g in acc_g]
            # AC EVO 0.10 reports carDamage[5] on a 0..100 scale ([front, rear, left, right, max/center])
            dmg_clean = [d if (not math.isnan(d) and 0.0 <= d <= 100.0) else 0.0 for d in dmg]
            if any(d > 1.0 for d in dmg_clean):
                dmg = [round(d / 100.0, 4) for d in dmg_clean]
            else:
                dmg = dmg_clean
            coords = [c if (not math.isnan(c) and -50000 <= c <= 50000) else 0.0 for c in coords]

            self.state.connected = True
            self.state.is_paused = paused
            self.state.status_msg = "PAUSED" if paused else "CONNECTED"
            self.state.packet_id = pkt_id
            self.state.graphics_status = g_status
            self.state.session_type = sess
            self.state.flag_type = flg
            self.state.car_model = car_model
            self.state.track = track
            self.state.session_name = sess_name_raw
            self.state.speed_kmh = abs(speed)
            self.state.gas = max(0.0, min(1.0, gas)) if (not math.isnan(gas) and -0.1 <= gas <= 1.1) else 0.0
            self.state.gear = gear if (0 <= gear <= 10) else 1
            self.state.acc_g = acc_g
            self.state.fuel = fuel
            self.state.max_fuel = max_fuel
            self.state.damage = dmg
            # Sum the 4 directional zones (index 4 mirrors max/center in AC EVO 0.10)
            self.state.total_damage = round(sum(dmg[:4]), 4)
            self.state.coords = coords
            self.state.heading_xz = heading_xz
            self.state.tyre_compound = tyre or "street"
            self.state.completed_laps = comp_laps
            self.state.current_lap_sec = cur_lap_s
            self.state.last_lap_sec = last_lap_s
            self.state.best_lap_sec = best_lap_s
            self.state.clock_sec = clock_s
            self.state.raw_preview = {
                "shm_source": self.v_phys.active_name,
                "pkt_id": pkt_id,
                "status": g_status,
                "paused": paused,
                "acc_g_xyz": [round(x, 2) for x in acc_g],
                "damage_5": [round(x, 3) for x in dmg],
                "coords_xyz": [round(x, 2) for x in coords],
                "tyre": self.state.tyre_compound,
                "car_model": car_model,
                "track": track
            }
        except Exception as exc:
            self.state.connected = False
            self.state.is_paused = False
            self.state.status_msg = f"SHM Parse Error: {exc}"
            self.close()

        return self.state
