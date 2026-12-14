# EVO-RP — Career & Roleplay Overlay for Assetto Corsa EVO

**EVO-RP** is a 100% external, open-source career & roleplay companion overlay for **Assetto Corsa EVO (0.10+)** built for both the **Eifel Free Roam** map and **Circuit / Daily Racing**.

> **Zero DLL injection. Zero game file modifications.** EVO-RP runs completely outside `AssettoCorsaEVO.exe` using read-only shared memory telemetry and read-only log tailing.

---

## Key Highlights

- **Hybrid Dispatch System:** Start continuous back-to-back **Taxi**, **Cargo Delivery**, or **Ring Taxi** shifts with a **+5% to +25% streak bonus**, plus featured **Special Contracts** (**Car Deliveries**, **Pit-to-Pit Transfers**, and **Ring Coach** client-car sessions).
- **Realistic German Market Economy:** Buy or finance cars with real AC EVO variants & trims, check rotating **Used Deals**, unlock **Official Eifel Garages** as fleet slots, and get auto-billed when saving Paintshop mods or refueling at a Tankstelle.
- **2-Tier Per-Car Insurance & Driver Rating:** Mandatory **Liability** (`300 km`) or direct **Full Cover** (includes Liability + At-Fault crashes with 300 € deductible or cash settlement + Free Towing), prorated upgrades, additive `+300 km` renewals, and speed-based not-at-fault crash detection.
- **Motorsport Career & Licensing:** Progress through 5 real-inspired **DMSB / FIA Licenses** (`National C` → `National B` → `Nordschleife DPN` → `National A` → `International C`), attract dynamic **Sponsors** (including free Works Team loaner seats), and earn purses from **Eifel Time Attacks**, **Eifel Sprints**, **Nordschleife BTG**, and **Daily Racing (`acevo.gg`)**.
- **Live Eifel Navigation & Immersion:** Real 600 km Eifel shortest-path road distances, heading-aware German **Speed Limit Sign**, **Speed Camera Anti-Radar** detector, **Pit Stop** Nutrition/Energy/Fuel loop, and custom keyboard / wheel / gamepad bindings.

Read the full breakdown in **[docs/FEATURES.md](docs/FEATURES.md)**.

---

## Requirements

### For Players (Compiled `EVO-RP.exe`)
- **OS:** Windows 10 (1903+) or Windows 11 (64-bit) — **no Python installation required**.
- **Display Mode:** Set Assetto Corsa EVO to **Borderless Windowed** mode so transparent HUD windows can render on top of the game.
- **WebView2 Runtime:** Microsoft Edge WebView2 (pre-installed on Windows 11 and most Windows 10 PCs; if missing, install from Microsoft's official WebView2 page).
- **Internet (Optional):** Only used to fetch the live Daily Racing schedule from `acevo.gg` and check GitHub Releases for updates. Everything else works **100% offline**.

### For Developers (Running from Source)
- **Python 3.11 – 3.13** (recommended for PyInstaller builds) or **Python 3.15** on Windows.
- One dependency: `pip install -r requirements.txt` (`pywebview`).

---

## Fool-Proof Installation (Players)

1. Download the latest **`EVO-RP-vX.Y.Z-win64.zip`** from the GitHub Releases page.
2. **Unzip** the folder anywhere you like (e.g., `C:\Games\EVO-RP\`).
3. Double-click **`EVO-RP.exe`** (or launch it automatically with Steam — see below).

### Optional: Automatic Silent Steam Launch
1. Open **Settings** inside EVO-RP and click **Copy** next to **Steam Auto-Launch Command**.
2. In Steam, right-click **Assetto Corsa EVO → Properties → General → Launch Options** and paste the command.
3. Now EVO-RP launches silently alongside AC EVO with zero command-prompt windows! Enable **"Auto-close overlay when AC EVO exits"** in Settings for a seamless console-like experience.

### Default Controls
- **`TAB`** — Show / Hide the Smartphone HUD (rebindable to any keyboard key, steering wheel button, or gamepad button in Settings).
- **`Shift + TAB`** — Show / Hide the Driving HUD overlay (rebindable in Settings).
- **`ESC`** — Go back / close Profile Drawer.

---

## Easy Updating (Saves Are Never Wiped!)

By default, EVO-RP stores your career save and settings **outside the application folder**:

```text
%LOCALAPPDATA%\EVO-RP\
├── career_save.json       # Your money, cars, garages, licenses, records, achievements
├── config.json            # Your HUD layout, keybinds, speed-sign position
└── acevo_races_cache.json # Cached Daily Racing schedule
```

- **Updating manually:** Unzip the new release over your existing `EVO-RP` folder (or into a brand-new folder) and run `EVO-RP.exe` — your career save and settings load automatically.
- **Built-in Updater:** Open **Settings → EVO-RP Version & Updates → Check**. When a new GitHub Release is published, click **Update** to download, swap app files safely, and restart automatically without touching `%LOCALAPPDATA%\EVO-RP\`.
- **Portable Mode (Optional):** If you prefer keeping saves inside the app folder (e.g. on a USB drive), create an empty file named `portable.flag` next to `EVO-RP.exe`.

---

## Transparency: What EVO-RP Reads & Writes

EVO-RP is strictly **external and read-only** with respect to Assetto Corsa EVO:

| Source | Access Mode | Exact Location / Endpoint | Why EVO-RP Needs It |
| :--- | :--- | :--- | :--- |
| **AC EVO Physics SHM** | Read-Only (`FILE_MAP_READ`) | `Local\acevo_pmf_physics` | Speed, gear, throttle, 3D G-forces, fuel level, 5-zone car damage |
| **AC EVO Graphics SHM** | Read-Only (`FILE_MAP_READ`) | `Local\acevo_pmf_graphics` | 3D world position, car nose heading, session type, pause state, official lap/BTG time, in-game clock |
| **AC EVO Static SHM** | Read-Only (`FILE_MAP_READ`) | `Local\acevo_pmf_static` | Active car model ID, active track ID, max fuel tank capacity |
| **AC EVO Text Logs** | Read-Only (tail) | `<Saved Games>\ACE\Logs\log-*.txt` | Detects World Map / Garage / Paintshop UI, saved visual mods, in-game GPS POI, and Time Attack / Sprint start lights & leaderboard benchmarks |
| **Input Polling** | Read-Only (Win32) | `user32` / `winmm` | Checks only your configured toggle key / wheel / gamepad button (never logs keystrokes) |
| **Daily Races (Optional)** | Read-Only HTTPS | `https://acevo.gg/daily-races` | Displays the live Daily Racing schedule & car eligibility |
| **Updates (Optional)** | Read-Only HTTPS | GitHub Releases API (if configured) | Checks for newer EVO-RP versions |
| **Local Save Files** | Read/Write | `%LOCALAPPDATA%\EVO-RP\*.json` | Saves your career progress, settings, and race schedule cache |

**EVO-RP never writes to game memory, never injects DLLs, and never edits any Assetto Corsa EVO game file.**

---

## Documentation & Contributing

- **[docs/FEATURES.md](docs/FEATURES.md)** — Complete, easy-to-read guide to every gameplay system and rule.
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — Deep dive into code architecture, telemetry offsets, log parsing, road routing, and how to extend EVO-RP.
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — Running from source, compiling `EVO-RP.exe`, and submitting pull requests.

## License

EVO-RP is free and open-source software licensed under the **GNU General Public License v3.0 (GPL-3.0)**. See [LICENSE](LICENSE) for full terms. Anyone is welcome to fork, improve, and share modified versions under GPL-3.0.
