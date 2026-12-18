# Changelog

All notable changes to **EVO-RP** are documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased] — v0.5 (`v0.5-dev`)

### Added
- **Milestone 0.5D — Dispatch Realism, Unlocks & Mission Log:**
  - Loaded `people_names` and `cargo_items` from `eifel_rp_data.json` so all `taxi` and `tf_taxi` missions display realistic passenger names (first name + initial), and `freight` missions pick contextual, venue-matched cargo (incl. food & fragile liquids/glassware).
  - Added **Mission Log** sub-section at the bottom of Dispatch showing the last completed/cancelled mission and today's job history (`mission_history`, up to 25 entries).
  - Added progression gates: **Urgent** jobs unlock at **Level 3 + 4.0★** rating (with ~15% tighter timers); **Taxi Shift** unlocks at **Level 2 + 10 Cargo Deliveries**.
- **Milestone 0.5D — Receipts, Venue Menus, Damage Evaluation & Live Paintshop:**
  - Added compact itemized **Arrival Venue Menus** with prices and Buy buttons at Hotels (Power Nap `45€` / Room `120€` / Suite `280€`), Restaurants (Espresso `6€` / Snack `12€` / Hot Meal `35€`), and Fuel Stations (live pump estimate + Energy Drink `8€` / Snack `12€`).
  - Added **Garage Damage Evaluation** (`evaluate_damage_zones()`) listing damaged zones (`Front / Rear / Left / Right / Center`), per-zone repair cost, and eligibility tags (`Owned Garage -25%`, `Not-At-Fault`, `Sponsor`, `Full Cover`) when parked at a garage and inside repair settlement popups.
  - Added **Live Paintshop Price Preview** popup listing pending modifications and running total while customizing in AC EVO before clicking Save (shows `FREE (Initial Setup)` on newly bought cars).
  - Added category-specific itemized receipt titles (`FUEL`, `RENTAL`, `REPAIR`, `PAINTSHOP`, `INSURANCE`, `FOOD`, `CAFE`, `HOTEL`) and notification deduplication (identical banners suppressed for 1.5s; speed camera & receipt popups no longer emit overlapping text banners).
- **In-Game Clock Auto-Scanner:** `telemetry.py` now auto-scans live `SPageFileGraphic` memory for the active AC EVO time-of-day float32 when the legacy offset `1628` is empty, locks onto it across 3 monotonic ticks, and exposes `clock_is_game` with a clear tooltip on the Phone clock (`In-Game Clock` vs `Local PC Time`).
- **Admin Panel Expandable Variants & Trims:** Each car row in the Cars & Customization tab now expands inline to show individual variants and trims with computed prices, rent/min, specs, and inline editing/add/delete controls.
- **"Dreaming" 3-Slot Save System & Flashback (Milestone 0.5C):** App now starts in **DREAMING** state (all RP HUD/economy/rentals/penalties paused & hidden). Clicking **WAKE UP** lets you pick from 3 save slots (cash, cars, garages, hours driven) with Load / Rename / Copy / Reset / Delete (all backed up for **30 days** in `%LOCALAPPDATA%\EVO-RP\backups\`). Status bar shows `DREAMING` or `AWAKE - SLOT 1` (or custom name). Added **"It Was All a Dream"** session Flashback (4 activations per real calendar month, reverting to wake-up snapshot). Legacy `career_save.json` auto-migrates safely into Slot 1.
- **Full-Width Admin Panel & Data Editors:** Redesigned `admin_panel.html` with `acevo.gg` + offline Rajdhani fonts (`/fonts/*.woff2`), separated `Map`, `Parameters & Data`, and `Stats` into full-viewport top-level tabs, and added editable tables for **Economy & Rules** (16 parameters), **POIs & Locations**, **Cars & Customization** (`eifel_cars_override.json` + `eifel_car_variants.json`), **People Names**, and **Packages & Cargo** (`eifel_rp_data.json`).
- **Slow Black Micro-Sleep Overlay:** Full-screen Win32 transparent black overlay slowly fades in and out when driving energy hits `0%`.
- **Time Driven Stat:** Added `drive_sec` tracking (`Time Driven` shown next to `Total Distance` in Driver Profile and on each save slot card).
- **Phone Window Polish:** Slightly rounded corners (`DWMWCP_ROUND` on Win11 + `12px` shell radius), short fade-from-bottom slide animation on show/hide, and proper `evo_rp.ico` taskbar icon (`AppUserModelID` + `WM_SETICON` + WinForms `Icon`).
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
- **Speed Zones & Admin Polygon Editor:** Reverted default speed-limit detection back to the calibrated **town zones + heading-filtered physical signs + default country limit** (`use_road_graph_speed_limits: 0` in `balance.json`, still toggleable to `1` for OSM road-edge mode). Added ray-casting **polygon** support inside `eifel_speed_limits.json` (`town_zones[].polygon`) and a full interactive **Zone (`5`)** polygon editor in `admin_panel.html` (draw new polygons, convert existing circles to 8-point polygons, drag/add/right-click-delete corners, edit name & limit, save to `eifel_speed_limits.json`).
- **Phone Drag Bar & `SWITCH` Button:** Added a dedicated `SWITCH` button before `HUD` to open the profile/slot switcher modal; made `#lbl-shm` non-clickable (`pointer-events: none`) and enlarged the `.status-bar` drag strip (`44 px`) so dragging the phone no longer clicks the status text or Dispatch tile.
- **HUD Deduplication, Popup Fit & Single-Line Buttons:** Hidden the HUD shift Accept/Decline popup whenever the Phone is visible (the Phone already displays the offer inline or in `#phone-offer-banner`). Fixed black bottom/right margins on action popup cards by measuring intrinsic `max-content` width/height, removing the hardcoded `360 px` floor and extra `+10 px` padding, and matching `#popup-hud` background to the active card. Shortened button labels and enforced single-line `white-space: nowrap` styling across small/action buttons.
- **Mission Order, Highlighted Tags & 2-Line Cargo:** Prioritized taxi/ring-taxi contracts first on the board (matching Taxi Shift first). Added highlighted tag pill boxes (`Small/Medium/Large Cargo`, `Fragile`, `Urgent`, `Strict`, `Daredevil`, `VIP`, etc.) across shift offers, `#phone-offer-banner`, HUD/Phone mission cards, and special contracts. Split shift/cargo offers cleanly onto two lines (item name on line 1, route + distance on line 2).
- **Unified Speed Camera Receipts:** Removed the separate Acknowledge Fine card (`pending_fine`) and routed speed camera fines through the unified itemized `SPEED CAMERA RECEIPT` popup (keeping the full-screen red flash and radar indicator).
- **Comfort & Daredevil Tuning (Milestone 0.5D):** Added `comfort_drop_mult` (`1.6`, editable in `balance.json` and Admin Panel) so passenger comfort drops noticeably faster on jerky driving/speeding. Boosted **Daredevil** adrenaline gain on high G-forces, added a drift/powerslide excitement bonus, and made Daredevil passengers get thrilled (`+20..+35%` adrenaline) on crashes instead of losing adrenaline.
- **Settings & Dreaming UI:** Moved **Career Save & Dreaming** to the top of Settings and clarified that the **4 Dream Tokens** automatically reset on the **1st of every month**. Replaced native browser `confirm()`/`prompt()`/`alert()` dialogs with styled in-phone modals (`#awake-menu-modal` with Return to Dreaming, Change Save Slot, and Use Dream Token; reusable `#phone-dialog-modal`).
- **Phone Slide Animation & Borderless Polish:** Upgraded Phone show/hide transition to a crisp `72 px` vertical slide-up/down + fade positioned off-bottom before showing (no flash). Removed all remaining decorative colored `border-left` / `border-top` stripes and `.notch-accent` bar across Phone, HUD, and Admin Panel (keeping borders only on small action buttons/inputs and subtle 1px row dividers).
- **Speed Camera Radar (Milestone 0.5B):** Trigger distance tuned to `100 m` (`100 / 80 / 60 / 40 / 20 m` LEDs, trigger at `22 m`), fixed `.blink-dim` so **only** active/colored LEDs blink (inactive dots stay static), added a live directional arrow above the speed badge, and added a brief full-screen Win32 red flash when caught speeding.
- **HUD Layout & Deduplication (Milestone 0.5B):** Moved `#hud-row-stats` (Money / Level / Stars) above `#hud-mission-card`; suppressed duplicate `#hud-tx-chip` and `#under-banner` while an itemized Payment Receipt or Fine popup is visible.
- `economy.py` `update_speed_limit()` now snaps the car directly onto `eifel_road_graph.json` via `ROAD_ROUTER.snap_to_edge(x, z)`, automatically hiding the speed sign when off-road (`> 22 m`), on `unpaved`/`track` edges, or on Nordschleife/circuits.

### Fixed
- **TAB Hotkey, HUD Shift Offers & Home Banner:**
  - Drained `_process_pending_commands()` directly inside `telemetry_worker()` (wrapped in `try/except` and protected by `_cmd_lock`) and stopped mixing WinForms `self._window.hide()` with raw Win32 `ShowWindow`, so `TAB` reliably toggles and slides the Phone even when all windows are hidden or in Dreaming mode.
  - Because `TAB` now reliably updates `_phone_visible`, pending Cargo/Taxi/Ring shift offers immediately appear on the HUD when the Phone is hidden and stay hidden on HUD while the Phone is open.
  - Removed `#phone-offer-banner` on the Home screen so new job offers appear only inside the Dispatch app (`#shift-banner`) and on the HUD when the Phone is hidden.
- **Hybrid Town Polygons + Short-Range 60/70/80 Sign Overrides:** Generated 14 editable village polygons in `eifel_speed_limits.json` anchored to AC EVO's 25 town entrance/exit gates (Adenau & Breidscheid, Nürburg, Meuspath, Quiddelbach, Wiesemscheid, Barweiler, Wirft, Honerath, Wimbach, Welcherath, Drees, Kottenborn, Müllenbach, Herschbroich). Restricted physical sign proximity triggers to short-range `60/70/80` km/h junction overrides (380 m auto-expiry + `end-of-limit` clear), leaving all town limits strictly controlled by the editable polygons.
- **HUD Button, Clock, Pinned Headers, DMG Badge & Phone Slide:**
  - Fixed `#btn-pills-toggle` (`HUD`) resizing on refresh by keeping `.top-hud-btn` in `app.js`.
  - Removed the bogus `SPageFileGraphic` float auto-scanner that latched onto the session elapsed timer (`00:01–00:02`) and sanitized saved `graphics_clock` offsets back to `1628` (cleanly falling back to local PC `HH:MM`).
  - Pinned `.app-hdr` title bars and `.pinned-bar` filter/subtab bars (`position: sticky`) across Dispatch, Dealership, Garage, Club & Finance, Pit Stop, Race, Time Attack, and Eifel GPS so only list content scrolls.
  - Fixed Garage `DMG` badge staying lit after repairing by syncing `0%` damage on initial connect/garage return and separating `DMG` (`damage_pct >= 1`) from `OIL` (`wear_pct >= 65`).
  - Removed duplicate tier text (`Small Cargo`) from the Dispatch `ON DUTY` line (kept only in the highlighted tag box) and added pickup distance (`Pickup X.X km · ...`) to shift/offer route lines.
  - Fixed silent 64-bit `SetWindowPos` failure in `bridge.py` by declaring explicit Win32 `argtypes` (`SetWindowPos`, `GetWindowRect`, `SetLayeredWindowAttributes`, `ShowWindow`) and animating via exact physical `GetWindowRect` coordinates (`110 px`, 12 steps) so the Phone visibly slides up and down.
- **Speed Limits Clean Reset & Admin Map Signs/Gates:** Fixed `poll_speed_signs_fast` skipping signs/gates when `eifel_road_graph.json` v2 was loaded; reset `town_zones` (`[]`) in `eifel_speed_limits.json` and road-edge limits (`100` paved / `0` unpaved & track) in `eifel_road_graph.json` for a clean rebuild from scratch; enabled all **104 AC EVO Speed Signs** and **25 Town Entrance/Exit Gates** (`town_gates`) by default on `admin_panel.html` with directional travel arrows.
- **Phone Font Scaling & Borders:** Replaced CSS `zoom` with `--ui-scale` `calc()` on `--fs-title` (`20px`) / `--fs-body` (`16px`) / `--fs-sub` (`13.5px`) so 85%–130% scaling never clips the phone or leaves black borders; unified green accent to `#22C55E` / `#4ADE80`; removed border lines from non-small-action elements; removed nested scrolling containers so each screen scrolls as one.
- **HUD Optimization:** Removed `#hud-tx-chip` (keeping `#under-banner`); locked `#hud-row-stats`, `#row-food`, and `#row-energy` at the top in order; moved rental & damage micro-badges inline into `#hud-row-stats` with text-only styling (key + time/price, amber/red/green wrench + %) plus a 3-time explanatory notification for damage icons.
- **Shift Start Offer:** Starting a shift now presents the first job offer with Accept / Decline / Stop Shift buttons instead of auto-accepting immediately.
- **Updater & Steam Auto-Launch:** Fixed GitHub Releases checker returning a raw 404 when no stable release is published yet (falls back to `/releases?per_page=1` and reports up-to-date cleanly); switched `copy_steam_opt()` to direct Win32 clipboard API (and bundled `launch_with_game.vbs` in `EVO-RP.spec`).
- **Free 10-Min Test Drive & Buy-Car Bug (Milestone 0.5C):** Every unowned car rental now includes a free 10-minute test drive with countdown & new-player purchase prompt; buying a currently rented car immediately settles rent and switches **Now Driving** to the owned car.
- **Tow & Crash Detection Bugs (Milestone 0.5C):** Eliminated false `200 €` tow penalties on server switches (session name, packet reset, zero-coord loading gap) and garage setup changes (12s post-Garage-UI grace + 450 m same-garage radius); fixed reversing (`gear <= 0`) erroneously awarding Not-At-Fault; added side-impact and oncoming-glance detection.
- **Vitals Drain Rate (Milestone 0.5C):** Updated default hunger/sleep drain to `1.5%/min` vs `0.5%/min` (3:1).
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
