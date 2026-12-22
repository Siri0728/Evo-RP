# Changelog

All notable changes to **EVO-RP** are documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.5.0] — 2026-12-22

**EVO-RP v0.5.0 is out!**
Everything has been rebuilt to look and feel like it belongs right inside Assetto Corsa EVO. New colors, cleaner menus, smooth slide animations, sharper HUD cards, and a brand-new icon — it feels right at home from the moment you open it.

### Big New Features
- **Full AC EVO-Style Redesign:** The phone, HUD, mission cards, popups, and receipts all match the look of Assetto Corsa EVO now, with `85%–130%` text scaling and a new app icon.
- **5 Languages:** Play in **English, German, French, Spanish, or Italian**.
- **KM / MI Toggle:** Switch between kilometers and miles everywhere, including speed limits and distances.
- **Live G-Force Meter:** A clean circular G-force meter for taxi and fragile-cargo jobs, with a clear target ring and sliders in Settings to move it.
- **Dreaming & 3 Save Slots:** Start paused in **Dreaming** mode, pick from **3 career save slots** with automatic 30-day backups, and use **4 monthly flashback tokens** ("It Was All a Dream") to undo a bad session.
- **Separate `Finances` & `Car Club` Apps:** **Finances** now has a full session summary, recent transaction history, insurance, and loans. **Car Club** holds sponsors and licenses.
- **Live Customization & Showroom Card:** See the price of the car and customization changes in real time (with **Buy Cash** and **Finance 25% Down** confirmation popups right on screen).

### Gameplay & Jobs
- **100 Passengers & 100 Cargo Items:** Way more variety for taxi and delivery jobs and estimated pay right on the active mission card.
- **Shift Offers & Job Log:** Starting a shift shows your first job with Accept / Decline / Stop Shift instead of throwing you straight in. Plus a **Job Log** showing your recent runs.
- **Per-Zone Damage & Garage Menus:** See exactly which parts of your car are damaged, itemized menus at Hotels, Restaurants, and Fuel Stations, and oil service restricted to garages.
- **Realism Rules:** Can't take jobs at `0%` oil or `0%` nutrition (low nutrition drains energy faster), `NO INS` warning and low-km counter for uninsured road cars, **Dispute Claim** limited to once per hour, and a slow black fade when energy hits `0%`.
- **Free 10-Min Test Drive:** Try any unowned car for 10 minutes free before rent kicks in.

### Speed Limits, Events & Timing Fixes
- **Speed Limits Rebuilt Across the Map:** Fixed inaccurate speed zones across Eifel with proper village areas, better junction sign handling, automatic hiding on circuits and off-road/unpaved roads, and a cleaner single-flash alert when the limit changes.
- **Time Attack Timing Fixed:** No more random timer resets mid-stage, fairer targets, consistent medal results, and proper event receipts at the end (including fuel and deferred repair costs).
- **Touristenfahrten (BTG) Timing Fixed:** Accurate Bridge-to-Gantry start/finish detection, a live delta timer against your personal best, and a manual **Abort Lap** button.
- **Cleaner Menus & Driving HUD:** HUD clears out during pause, map, and leaderboard menus (leaving just your destination on the map and target car when swapping cars for deliveries). Dialog popups wait until you're back in free roam.
- **More Reliable Controls & Launch:** Fixed `TAB` and `M` responsiveness, Alt-Tab hiding, Steam auto-launch, updater checks, copy-to-clipboard, and clean app shutdown.

### Other Nice Touches
- **Race & Time Attack History:** Expandable car-by-car best times inside each event.
- **In-Game Clock Support:** Shows live game time when available (falls back to PC time).
- **Taskbar Icon Option:** Optional Windows taskbar icon toggle in Settings alongside the system tray.
- **Auto-Muting Tips:** Repetitive job warnings quiet down after 3 times (can be reset anytime in Settings).

---

### Developer Notes (`v0.5.0` vs `v0.4.0`)

#### UI/UX Redesign (`acevo.gg` Style)
- Rebuilt `ui.html`, `styles.css`, and `app.js` around `acevo.gg` dark surfaces (`#080709` / `#17161B` / `#27252D`), Corsa Red (`#E52421`), unified green (`#22C55E` / `#4ADE80`), square non-rounded action buttons/tags, zero decorative colored borders, and locally bundled offline **Rajdhani** (`fonts/*.woff2`, base64-inlined).
- Added 3-tier CSS type scale (`--fs-title`, `--fs-body`, `--fs-sub`) with `85% / 100% / 115% / 130%` scaling via `--ui-scale` `calc()` (replaced clipping CSS `zoom`).
- Rounded Phone window (`DWMWCP_ROUND` + borderless DWM color fix), smooth vertical slide + alpha fade (ease-out enter, pure ease-in exit), pinned `.app-hdr` / `.pinned-bar` headers, unified single-container scrolling (`.screen-scroll`), scrollable 3-column app grid (`Log` & `Settings` sorted last), and dedicated `SWITCH` profile button before `HUD` to avoid accidental clicks while dragging.
- Replaced browser `alert()`/`confirm()`/`prompt()` dialogs with styled in-phone modals (`#awake-menu-modal`, `#buy-confirm-modal`, `#phone-dialog-modal`).
- Updated app icon (`evo_rp.ico` generated from `evo-rp icon.png` via `build.py`) and taskbar icon (`AppUserModelID`, `WM_SETICON`, WinForms `Icon`) with optional taskbar toggle in Settings.

#### Localization, Units & Progression
- Added `i18n.js` supporting **EN / DE / FR / ES / IT** UI translations (preserving locations, car names/variants, sponsors, and people names) and **`km` ↔ `mi` / `km/h` ↔ `mph`** unit conversion.
- Added **Dreaming** startup state, 3-slot save system with 30-day rolling backups in `%LOCALAPPDATA%\EVO-RP\backups\`, legacy `career_save.json` auto-migration into Slot 1, and 4 monthly **"It Was All a Dream"** flashback tokens (reset on the 1st of each month).
- Added `drive_sec` tracking (`Time Driven` in Profile & save cards).
- Expanded `eifel_rp_data.json` to **100 unique people names** and **100 contextual cargo items**.
- Added progression gates (`Urgent` at Level 3 + 4.0★, `Taxi Shift` at Level 2 + 10 cargo deliveries), **Job Log** (`mission_history`, up to 25 entries), shift-start offers with Accept/Decline/Stop Shift, highlighted job tag pills, and estimated payout on active mission cards.
- Split **`Finances`** (Summary `.prof-grid` + `.prof-cost-strip`, itemized `tx_history` receipt rows, Insurance, Loans) and **`Car Club`** (Sponsors, Licenses).

#### Economy, Customization & Garage
- **Live Paintshop / Showroom Card (`bridge.py`, `eifel_world.py`, `economy.py`):**
  - Displays for every car inside AC EVO's customization screen (`in_paintshop` and `not in_car_select`), including default-setup pricing + `BUY CASH` / `FINANCE (25% DOWN)` (with in-card confirmation receipt matching the phone's `#buy-confirm-modal` breakdown) for unowned cars, and an `OWNED` badge for owned cars.
  - Shows `#hud-row-stats` cash balance above the card while customizing, supports `Hide` / `Show Summary` (`_preview_hidden`, `__paintshop_chip__`), and keeps `is_paintshop_card` visible while telemetry is paused inside the customization UI.
  - Entry-baseline tracking (`_entry_paint`, `_entry_preset`, `_entry_custom_parts`, `pending_part_stack`, `removed_custom_count`) ensures browsed/removed parts are never billed.
  - Added `compute_paintshop_diff_items()` + per-car `installed_part_costs`: all categories except `exterior_paint` (always full cost) bill/refund net price differences.
  - Scoped live metadata sync to exact car matches outside Paintshop/Car-Select and cleared state on `car_changed` / `_exit_paintshop(mark_cooldown=True)` to prevent cross-car paint/part bleed, car-list lingering, and Main Menu popups.
- **Economy & Garage Rules:**
  - Free 10-minute test drive on unowned rentals; buying a rented car settles rent and switches active vehicle cleanly.
  - Garage-only `service_car()`, unaffordable button disabling/grey-out (`button:disabled, button.buy-unavail`), `0%` Oil/Nutrition job locks with energy-drain penalty, `NO INS` & `<=30 km` insurance HUD micro-badges, `1/hr` **Dispute Claim** cooldown, and itemized venue menus at Hotels/Restaurants/Gas Stations.
  - Per-zone/part damage evaluation (`evaluate_damage_zones()`), unified `EVENT RECEIPT` folding event fuel (`_event_start_fuel`, `_deferred_event_fuel`) and deferred repairs after a `2.5s` Free Roam settle delay.
  - Improved `match_catalog_car_from_shm()` with token-overlap normalization (`evoluzione`→`evo`, `competizione`→`comp`) and strict model-number matching (fixes `Alfa Romeo 75 Evoluzione` swaps without false positives).

#### Speed Limits, BTG, Time Attack & HUD Overlays
- **Eifel Speed Limits Overhaul:** Replaced leaky circular `town_zones` with editable **village polygons** (`town_zones[].polygon`) anchored to AC EVO's 25 town entrance/exit gates + heading-filtered short-range `60/70/80` sign overrides (`speed_sign_hold_m`). Added Track Hide polygons (`limit <= 0` always overrides city zones), `90`/`130` presets, automatic hiding on unpaved/off-road/circuit surfaces, and single-flash limit change animation.
- **Touristenfahrten (BTG):** Calibrated `BTG_BRIDGE_XZ` / `BTG_GANTRY_XZ` coordinates against the Eifel track centerline (`32m` / `35m` trigger radii), draggable `B`/`G` pins in Admin Panel, live PB delta timer (replacing hardcoded `10:00`), auto-abort grace & dynamic speed-jump check, and manual **Abort Lap** button.
- **Time Attack & Races:** Eliminated mid-stage timer resets (single `activity_go` with `restart=False`, `TeleportCarCommand` ignored mid-run, tightened restart keywords, `TA DEBUG:` phase logging), fixed medal monotonicity, locked `lb_refs` targets, added expandable car-by-car best-time accordions, and deferred all dialog popups during active events until Free Roam.
- **Native G-Force Meter & Independent Center Layers:** Added Win32 transparent 1G circular G-force meter (`gforce_hud.py`) with white→green Daredevil target ring, split Feedback Circles into dedicated `_circles_win` layer, added independent `gforce_offset_*` / `circles_offset_*` sliders, exact physical-pixel centering (`_center_layer_phys`, `phys_xy=True`), sleeker radar bar, and slow black micro-sleep overlay at `0%` energy.
- **Menu/Map Cleanliness:** Hidden HUD on map/pause/leaderboards (keeping only map destination GPS and car-select delivery target chip with variant/livery); lowered World Map pickup tooltip below clock/weather; auto-muted repetitive warnings after 3 hits; moved `#hud-tx-chip` into `#under-banner` and unified speed camera fines into itemized receipts.

#### Fixes From `v0.4.0`
- Fixed false `200 €` tow penalties on server switches, session resets, and garage setup changes.
- Fixed reversing (`gear <= 0`) erroneously granting Not-At-Fault; added side-impact and oncoming-glance detection.
- Fixed HUD button resizing on refresh, Garage `DMG` badge sticking after repair, and Car Delivery GPS prematurely switching from `PICKUP` to `DESTINATION`.
- Fixed clipped tall notifications (`fit_popup_size` / `fit_compact_size`), off-screen DPI-scaled windows (`125%–200%`), `pywebview` `SetWindowPos` collision, stuck Phone drag, and popup black-box rendering.
- Fixed GitHub Releases updater 404 when no stable release exists and switched `copy_steam_opt()` to direct Win32 clipboard API.
- Fixed `TAB` / `M` hotkey & Alt-Tab focus/topmost reliability, and fixed `close_app()` exit hang (armed `0.65s` `os._exit(0)` failsafe before daemonized `destroy()` teardown + `UnregisterClassW`).
- Fixed Windows Steam launch (`C:\Windows\System32\wscript.exe` full path, `parentExePath` `Dim` declaration, restoring `sh.CurrentDirectory` to the game folder, `WaitOnReturn=True`, diagnostic log at `%LOCALAPPDATA%\EVO-RP\steam_launch.log`).
- Fixed v0.4 clock readout by validating live `SPageFileGraphic` time-of-day ticks with clean local PC time fallback (`clock_is_game`).

#### Admin Panel & Build
- Expanded `admin_panel.html` into full-viewport `Map`, `Parameters & Data`, and `Stats` tabs with 48 tunable parameters (`balance.json`), Sponsors (`eifel_sponsors.json`), Progression (`eifel_progression.json`), expandable Cars/Variants/Trims, POIs, Names/Cargo, keyless OSM Dark layer, polygon speed-zone editor, point-to-point Track Brush, draggable BTG `B`/`G` markers, windowless `admin_panel.pyw` launcher, and ~2s real-time hot-reload (`hot_reload_if_changed()`).
- Hidden Admin Control Panel entry in compiled `.exe` builds (`is_dev` check + early return in `open_admin_panel()`).
- Updated standalone packaging (`EVO-RP.exe` / `EVO-RP-v0.5.0-win64.zip`) with personal saves/caches excluded.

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
