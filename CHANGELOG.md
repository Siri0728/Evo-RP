# Changelog

All notable changes to **EVO-RP** are documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased] — v0.5 (`v0.5-dev`)

### Added
- **`acevo.gg` + Rajdhani Redesign (Milestone 0.5B):** Switched global font to locally bundled **Rajdhani** (`fonts/*.woff2`, inlined as base64 data URIs for 100% offline WebView2 use), aligned colors and surfaces to `acevo.gg/daily-races` (`#080709` / `#17161B` / `#27252D` / `#E52421` / `#76F505` / `#FFD900`), normalized typography into a strict 3-tier scale (`--fs-title`, `--fs-body`, `--fs-sub`), and added semi-transparent HUD card styling.
- **Text Scale Setting (Milestone 0.5B):** Added `85% / 100% / 115% / 130%` scaling in Settings across the Phone, Driving HUD, and Popups.
- **Show Taskbar Icon Toggle (Milestone 0.5B):** Optional Windows Taskbar icon toggle in Settings (System Tray remains the default; minimizes cleanly when enabled so the taskbar indicator stays visible).
- **UI Animations & Press States (Milestone 0.5B):** Added smooth screen transitions, HUD/popup slide-ins, sliding Profile Drawer, modal pop-ins, and tactile button/tile press states.
- **Auto-Muting Mission Warnings (Milestone 0.5B):** Repetitive yellow mission warnings (comfort, fragile cargo, moved-too-early) auto-mute after 3 occurrences with a **Reset Warnings** button in Settings.
- **Phone Incoming Dispatch Banner (Milestone 0.5B):** New Taxi/Shift dispatch offers now appear on **both** the HUD and a slide-down banner on any Phone screen (with Accept/Decline/Open buttons and a pulsing `NEW` badge on Dispatch).
- **Per-Road-Segment Speed Limit Engine (Milestone 0.5A):** Replaced leaky circular `town_zones` with per-edge speed limits and surface tags (`paved`, `unpaved`, `track`) stored directly in `eifel_road_graph.json`, calibrated with an affine `(AC EVO x, z) <-> (lat, lon)` Eifel transform and seeded from OpenStreetMap Overpass data + existing verified signs/gates.
- **Local Admin Control Panel (Milestone 0.5A):** Added `admin.py` and `admin_panel.html` — a zero-dependency local web app with Leaflet + OpenStreetMap (and optional satellite layer) featuring color-coded road edges, Speed Paint Brush, 2-click Dijkstra Stretch Paint, toggleable/editable/draggable markers for Garages, POIs, Restaurants, Hotels, Fuel Stations, Meeting Points, Speed Signs, and Speed Cameras, plus a Parameters tab (`balance.json`) with one-click Save.
- **Externalized Tuning & Cameras:** Added optional `balance.json` economy tuning overrides and `cameras` persistence inside `eifel_speed_limits.json`.

### Changed
- **Speed Camera Radar (Milestone 0.5B):** Trigger distance tuned to `100 m` (`100 / 80 / 60 / 40 / 20 m` LEDs, trigger at `22 m`), fixed `.blink-dim` so **only** active/colored LEDs blink (inactive dots stay static), added a live directional arrow above the speed badge, and added a brief full-screen Win32 red flash when caught speeding.
- **HUD Layout & Deduplication (Milestone 0.5B):** Moved `#hud-row-stats` (Money / Level / Stars) above `#hud-mission-card`; suppressed duplicate `#hud-tx-chip` and `#under-banner` while an itemized Payment Receipt or Fine popup is visible.
- `economy.py` `update_speed_limit()` now snaps the car directly onto `eifel_road_graph.json` via `ROAD_ROUTER.snap_to_edge(x, z)`, automatically hiding the speed sign when off-road (`> 22 m`), on `unpaved`/`track` edges, or on Nordschleife/circuits.

### Fixed
- **Clipped Tall Notifications (Milestone 0.5B):** Raised `fit_popup_size` height cap from `200 px` to `620 px` (and `fit_compact_size` to `760 px`), enabled button wrapping, and scaled DOM measurements by `UI_SCALE`.
- **Car Delivery World Map GPS Hint (Milestone 0.5B):** Keeps showing `PICKUP` while en route to the pickup garage (or while still inside the wrong car within 350 m) instead of prematurely switching to `DESTINATION`.

## [0.4.0] — 2026-12-18

### Added
- Standalone Windows PyInstaller build (`EVO-RP-v0.4.0-win64.zip`) with Corsa Red rev-counter app icon (`evo_rp.ico`) and Windows System Tray icon (`tray.py`).
- Speed camera anti-radar HUD with animated 5-LED indicator, green/red pass-result circle, and Acknowledge Fine popup.
- Auto-popping Money / Level / Stars HUD row with eased balance roll animation on change.
- Itemized payment receipt popup with Acknowledge button on expenses (`pending_payment_ack`).
- Free initial customization (`0 €`) on newly purchased cars.
- Updated in-game `TUTORIAL_TIPS` covering new v0.4 systems.
- Configured GitHub updater repository to `Siri0728/EVO-RP`.

### Changed
- Regular passenger speeding comfort drop threshold set to `limit + 25 km/h`; adjustment grace reduced from `10s` to `5s`.
- Locked HUD button height to `26px` to match adjacent header controls; removed redundant active-car dot in Fleet; unified scroll behavior on the Sponsors tab.
- Polished UI copy and non-breaking tokens (`EVO‑RP`).
