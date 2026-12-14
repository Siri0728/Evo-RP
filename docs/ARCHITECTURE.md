# EVO-RP — Code Architecture & Developer Documentation

This document explains how **EVO-RP** is structured internally so any developer can understand, debug, modify, or extend it.

---

## 1. High-Level Architecture

EVO-RP is a **Python + PyWebView (Edge WebView2)** desktop overlay that runs completely out-of-process alongside `AssettoCorsaEVO.exe`.

```mermaid
flowchart LR
    SHM["AC EVO Shared Memory<br/>(Physics / Graphics / Static)"] -->|15 Hz ctypes read| TEL["telemetry.py<br/>ACEvoTelemetryReader"]
    LOG["Saved Games/ACE/Logs<br/>(log-*.txt)"] -->|1 Hz file tail| WLD["eifel_world.py<br/>ACEvoPaintshopWatcher"]
    WEB["acevo.gg / GitHub API<br/>(optional HTTPS)"] -->|Background threads| DISP["dispatch.py / updater.py"]

    TEL --> ECO["economy.py<br/>CareerEconomy"]
    WLD --> ECO
    CAT["catalog_data.py + JSONs<br/>(Cars, POIs, Speeds, Road Graph)"] --> ECO
    ECO <--> DISP["dispatch.py<br/>DispatchManager"]

    ECO --> BR["bridge.py<br/>OverlayBridge (JS API + Win32)"]
    DISP --> BR
    BR <-->|JSON state + RPC calls| UI["ui.html + styles.css + app.js<br/>(5 WebView2 Overlay Windows)"]
```

---

## 2. Module-by-Module Reference

| File | Responsibility |
| :--- | :--- |
| **`eifel_career_overlay.pyw`** | Entry point. Loads HTML/CSS/JS, creates the 5 PyWebView windows, starts the 15 Hz telemetry/input background loop (`start_background_workers`), and handles global hotkeys & auto-close. |
| **`paths.py`** | Single source of truth for `APP_VERSION`, `GITHUB_REPO`, `APP_DIR`, `BUNDLE_DIR` (PyInstaller `_MEIPASS`), `DATA_DIR` (`%LOCALAPPDATA%\EVO-RP` or `portable.flag`), one-time save migration, and Win32 Known-Folder lookup for `Saved Games`. |
| **`telemetry.py`** | Read-only Win32 `OpenFileMappingW` / `MapViewOfFile` reader for `acevo_pmf_physics`, `acevo_pmf_graphics`, and `acevo_pmf_static`. Computes 4-wheel nose heading (`heading_xz`), pause detection, fuel, 5-zone damage, and in-game clock. |
| **`eifel_world.py`** | Contains `EifelRoadRouter` (Dijkstra shortest-path router with spatial grid + edge projection over `eifel_road_graph.json`), Nordschleife BTG bridge/gantry geometry helpers, Eifel vs. circuit detection, and `ACEvoPaintshopWatcher` (non-blocking AC EVO log tailer). |
| **`catalog_data.py`** | Master game databases: 80+ cars (prices, seats, cargo, legality, race class), 5 racing licenses, dynamic sponsors, 11 Eifel Time Attacks, Eifel Sprint routes, 20 level milestones, 22 achievements, tutorial tips, and speed camera spots. |
| **`economy.py`** | Core career state machine (`CareerEconomy`): save/config JSON persistence & migration, balance/transactions, 2-tier per-car insurance & Driver Rating, cash-vs-claim repair choices, not-at-fault crash analyzer, loans, fuel/paintshop billing, landmark discovery, heading-aware speed limit engine, speed camera radar, motorsport auto-detection, and driving-only Nutrition/Energy survival ticks. |
| **`dispatch.py`** | Job & motorsport orchestration (`DispatchManager`): Hybrid Shift loop (Taxi / Cargo / Ring Taxi + streak bonuses + decline wait timer), Special Contracts generator (Car Delivery / Pit-to-Pit / Ring Coach), wall-clock background loading/unloading bars, live comfort/cargo/adrenaline scoring, `acevo.gg` Daily Racing scraper & cache, and Time Attack / Sprint / Race payout calculators. |
| **`bridge.py`** | `OverlayBridge`: exposes all `pywebview.api.*` methods called by JavaScript, serializes the unified `get_state()` snapshot, manages Win32 `WS_EX_LAYERED` / `WS_EX_TOOLWINDOW` / `WS_EX_TRANSPARENT` chroma-key window styles, universal keyboard/wheel/gamepad input capture, and Steam/Desktop shortcut helpers. |
| **`updater.py`** | Zero-dependency GitHub Releases checker and safe self-updater (`UpdateManager`). Downloads the Windows release ZIP, verifies `EVO-RP.exe`, and runs a detached PowerShell swap script that preserves user saves. |
| **`ui.html` / `styles.css` / `app.js`** | Single HTML/CSS/JS bundle rendered in 5 different modes (`window.HUD_MODE = 'phone' | 'pills' | 'popup' | 'sign' | 'alert'`). Uses `setHtmlCached()` diffing so DOM nodes are only updated when content changes. |

### Static Data JSON Assets
- **`eifel_locations.json`** — Official Eifel garages, restaurants, hotels, gas stations, meeting points, and POIs with exact world `(x, z)` coordinates.
- **`eifel_road_graph.json`** — Extracted 600 km Eifel road network (`nodes` & weighted `edges`) used by `EifelRoadRouter`.
- **`eifel_speed_limits.json`** — Physical sign coordinates, yaw front-face normals, village entry/exit gates, and town zone polygons.
- **`eifel_car_variants.json`** — Real AC EVO 0.10 car variant & trim tables + `ks_id` mappings.

---

## 3. AC EVO 0.10 Shared Memory Offsets (`telemetry.py` & `economy.py`)

Default offsets stored in `DEFAULT_CONFIG["offsets"]` (verified against AC EVO 0.10):

- **`Local\acevo_pmf_physics`**:
  - `0`: `packetId` (`int32`)
  - `4`: `gas` (`float32`, 0.0–1.0)
  - `12`: `fuel` (`float32`, liters)
  - `16`: `gear` (`int32`)
  - `28`: `speedKmh` (`float32`)
  - `44`: `accG[3]` (`3x float32`, lateral / vertical / longitudinal G)
  - `208`: `carDamage[5]` (`5x float32`, front / rear / left / right / center)
- **`Local\acevo_pmf_graphics`**:
  - `0`: `packetId` (`int32`)
  - `4`: `status` (`int32`, `2` = live driving, `3` = paused)
  - `8`: `session` (`int32`, `2` = race)
  - `132`: `completedLaps` (`int32`)
  - `140`: `iCurrentTime` (`int32`, ms)
  - `144`: `iLastTime` (`int32`, ms)
  - `148`: `iBestTime` (`int32`, ms)
  - `152`: `sessionTimeLeft` (`float32`)
  - `160`: `tyreCompound` (text string)
  - `184`: `carCoordinates[3]` (`3x float32`, world X / Y / Z; also reads 4 wheel contact points for nose heading)
  - `1628`: `Clock` (`float32`, in-game time of day in seconds)
- **`Local\acevo_pmf_static`**:
  - `68`: `carModel` (null-terminated ASCII/UTF-8 or UTF-16LE)
  - `134`: `track` (null-terminated ASCII/UTF-8 or UTF-16LE)
  - `260`: `maxFuel` (`float32`, liters)

---

## 4. Multi-Window Overlay Design (`bridge.py` & `eifel_career_overlay.pyw`)

To achieve crisp click-through HUD elements while keeping interactive popups and the phone responsive (and completely hidden from `Alt+Tab`), EVO-RP spawns **5 frameless PyWebView windows** from the same HTML/CSS/JS source:

1. **`phone_win` (`HUD_MODE='phone'`)** — Interactive 9:16 smartphone interface (`WS_EX_TOOLWINDOW`, no click-through). Toggled by `TAB`.
2. **`pills_win` (`HUD_MODE='pills'`)** — Always-on-top click-through (`WS_EX_TRANSPARENT | WS_EX_LAYERED`) driving HUD stack (Mission card, Vitals < 25%, Balance delta chip, Micro-badges, Recovery card, Free-roam GPS, Under-HUD banners) using `#010203` chroma-key transparency (`HUD_ALPHA = 208`).
3. **`popup_win` (`HUD_MODE='popup'`)** — Dedicated non-click-through window shown strictly when an interactive action popup appears (Shift offer Accept/Decline, Not-At-Fault dispute, Full Cover Cash-vs-Claim repair, Restaurant/Hotel park prompt).
4. **`sign_win` (`HUD_MODE='sign'`)** — 184×184 click-through chroma-key window for the German Speed Limit Sign. Physically hidden via `SW_HIDE` whenever not driving in Eifel.
5. **`alert_win` (`HUD_MODE='alert'`)** — 320×220 click-through chroma-key window centered near the top of the screen for damage/comfort flash icons and the 5-LED Speed Camera Anti-Radar. Physically hidden via `SW_HIDE` when idle.

---

## 5. How to Extend EVO-RP

### Adding a New Car
1. Add an entry to `CAR_CATALOG` in `catalog_data.py` with `id`, `name`, `price`, `rent_min`, `cargo`, `seats`, `legal`, and `race_class`.
2. Optionally add its real in-game `ks_id`, variants, and trims to `eifel_car_variants.json`.

### Adding a New Speed Sign or Fixing a Speed Zone
1. Edit `eifel_speed_limits.json` (`signs`, `town_gates`, or `town_zones`).
2. `poll_speed_signs_fast()` in `economy.py` matches sign front-face normals (`yaw`) against the car's live travel heading vector so opposite-lane signs never trigger backwards.

### Adding a New Phone App or Tab
1. Add the tile and `<div id="app-myfeature" class="app-screen">` container in `ui.html`.
2. Add its color variable `#phone-shell[data-app="myfeature"] { --app-hdr-bg: ... }` in `styles.css`.
3. Expose data in `OverlayBridge.get_state()` and action endpoints as methods on `OverlayBridge` in `bridge.py`.
4. Render the tab inside `renderActiveApp(s)` in `app.js`.

### Publishing a New Release
1. Bump `APP_VERSION` in `paths.py` (and set `GITHUB_REPO = "youruser/EVO-RP"`).
2. Commit and push a Git tag matching the version: `git tag v3.1.0 && git push origin v3.1.0`.
3. `.github/workflows/release.yml` automatically compiles `EVO-RP.exe` on Windows, packages `EVO-RP-v3.1.0-win64.zip`, and publishes the GitHub Release — existing users immediately see the update inside **Settings → Updates**!
