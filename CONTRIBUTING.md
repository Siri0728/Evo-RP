# Contributing to EVO-RP

Thank you for helping grow **EVO-RP**! EVO-RP is open-source under **GNU GPL v3.0**, and pull requests, bug reports, speed-limit map fixes, car catalog updates, and new career mechanics are all welcome.

---

## Running from Source

1. Install **Python 3.11 – 3.13** (recommended) or **3.15** on Windows 10/11.
2. Clone the repository and install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Launch the overlay:
   ```powershell
   python eifel_career_overlay.pyw
   ```
   (Use `pythonw eifel_career_overlay.pyw` to launch without a console window.)

---

## Building the Standalone `EVO-RP.exe` Locally

1. Install build dependencies:
   ```powershell
   pip install -r requirements-build.txt
   ```
2. Run the build script:
   ```powershell
   python build.py
   ```
3. Outputs are created in `release/`:
   - `release/EVO-RP/` — Ready-to-run standalone folder (`EVO-RP.exe`, `_internal/`, `launch_with_game.vbs`, docs)
   - `release/EVO-RP-vX.Y.Z-win64.zip` — Fool-proof portable ZIP ready for sharing or uploading to GitHub Releases

---

## Core Design Principles (Please Preserve!)

1. **Zero DLL Injection / Zero Game File Modification:** EVO-RP must remain 100% external and read-only toward `AssettoCorsaEVO.exe` (SHM + log tailing only).
2. **AC EVO Flat Square UI Language:** Keep `0px` square motorsport geometry, transparent dark containers, borders only on clickable buttons, and crisp high-contrast typography.
3. **Never Break Existing Saves:** Any new field added to `career_save.json` or `config.json` must be safely defaulted inside `CareerEconomy._migrate_save()` and `DEFAULT_CONFIG`.
4. **Verify Before Submitting:**
   ```powershell
   python -m py_compile eifel_career_overlay.pyw paths.py updater.py eifel_world.py bridge.py telemetry.py economy.py dispatch.py catalog_data.py
   node --check app.js
   ```

## License Note

By submitting a contribution to EVO-RP, you agree that your contribution will be licensed under the **GNU General Public License v3.0** ([LICENSE](LICENSE)).
