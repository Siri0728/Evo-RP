# Changelog

All notable changes to **EVO-RP** are documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased] — v0.5 (`v0.5-dev`)

### Added
- **Per-Road-Segment Speed Limit Engine (Milestone 0.5A):** Replaced leaky circular `town_zones` with per-edge speed limits and surface tags (`paved`, `unpaved`, `track`) stored directly in `eifel_road_graph.json`, calibrated with an affine `(AC EVO x, z) <-> (lat, lon)` Eifel transform and seeded from OpenStreetMap Overpass data + existing verified signs/gates.
- **Local Admin Control Panel (Milestone 0.5A):** Added `admin.py` and `admin_panel.html` — a zero-dependency local web app with Leaflet + OpenStreetMap (and optional satellite layer) featuring color-coded road edges, Speed Paint Brush, 2-click Dijkstra Stretch Paint, toggleable/editable/draggable markers for Garages, POIs, Restaurants, Hotels, Fuel Stations, Meeting Points, Speed Signs, and Speed Cameras, plus a Parameters tab (`balance.json`) with one-click Save.
- **Externalized Tuning & Cameras:** Added optional `balance.json` economy tuning overrides and `cameras` persistence inside `eifel_speed_limits.json`.

### Changed
- `economy.py` `update_speed_limit()` now snaps the car directly onto `eifel_road_graph.json` via `ROAD_ROUTER.snap_to_edge(x, z)`, automatically hiding the speed sign when off-road (`> 22 m`), on `unpaved`/`track` edges, or on Nordschleife/circuits.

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
