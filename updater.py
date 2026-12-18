"""Lightweight GitHub Releases update checker and safe self-updater for EVO-RP.

Zero third-party dependencies (stdlib only).
Never touches `%LOCALAPPDATA%\\EVO-RP` user saves or config when applying updates.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
import webbrowser
import zipfile

from paths import APP_DIR, APP_VERSION, GITHUB_REPO, IS_FROZEN


def parse_version(v: str) -> tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", str(v or "0"))]
    return tuple(nums[:4]) if nums else (0,)


def is_newer(remote_v: str, local_v: str = APP_VERSION) -> bool:
    r = list(parse_version(remote_v))
    l = list(parse_version(local_v))
    n = max(len(r), len(l))
    r.extend([0] * (n - len(r)))
    l.extend([0] * (n - len(l)))
    return tuple(r) > tuple(l)


class UpdateManager:
    """Checks GitHub Releases for newer versions and applies portable ZIP updates safely."""

    def __init__(self, repo: str = ""):
        self.repo = (repo or GITHUB_REPO or "").strip()
        self.checking = False
        self.updating = False
        self.status = "idle"          # idle | checking | up_to_date | available | not_configured | error | applying
        self.latest_version = ""
        self.release_url = ""
        self.download_url = ""
        self.release_notes = ""
        self.error_msg = ""

    def set_repo(self, repo: str):
        r = (repo or "").strip()
        if r:
            self.repo = r

    def get_state(self) -> dict:
        return {
            "current_version": APP_VERSION,
            "repo": self.repo,
            "is_frozen": IS_FROZEN,
            "checking": self.checking,
            "updating": self.updating,
            "status": self.status,
            "latest_version": self.latest_version,
            "release_url": self.release_url,
            "can_auto_install": bool(IS_FROZEN and self.download_url),
            "release_notes": self.release_notes[:300],
            "error_msg": self.error_msg,
        }

    def check_async(self, on_done=None):
        if self.checking:
            return
        if not self.repo or "/" not in self.repo:
            self.status = "not_configured"
            self.error_msg = "GitHub repository not configured yet."
            if on_done:
                on_done(self.get_state())
            return

        def _worker():
            self.checking = True
            self.status = "checking"
            self.error_msg = ""
            try:
                api_url = f"https://api.github.com/repos/{self.repo}/releases/latest"
                headers = {"User-Agent": f"EVO-RP/{APP_VERSION}", "Accept": "application/vnd.github+json"}
                data = None
                try:
                    req = urllib.request.Request(api_url, headers=headers)
                    with urllib.request.urlopen(req, timeout=8.0) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                except urllib.error.HTTPError as he:
                    if he.code == 404:
                        # /releases/latest returns 404 when no stable release (or only prereleases) exist
                        list_url = f"https://api.github.com/repos/{self.repo}/releases?per_page=1"
                        try:
                            req2 = urllib.request.Request(list_url, headers=headers)
                            with urllib.request.urlopen(req2, timeout=8.0) as resp2:
                                items = json.loads(resp2.read().decode("utf-8", errors="ignore"))
                            if isinstance(items, list) and items:
                                data = items[0]
                            else:
                                self.latest_version = APP_VERSION
                                self.release_url = f"https://github.com/{self.repo}/releases"
                                self.status = "up_to_date"
                                self.error_msg = ""
                                return
                        except Exception:
                            self.latest_version = APP_VERSION
                            self.release_url = f"https://github.com/{self.repo}/releases"
                            self.status = "up_to_date"
                            self.error_msg = ""
                            return
                    else:
                        raise
                tag = str(data.get("tag_name") or data.get("name") or "").lstrip("vV").strip()
                self.latest_version = tag
                self.release_url = str(data.get("html_url") or f"https://github.com/{self.repo}/releases")
                self.release_notes = str(data.get("body") or "").strip()
                self.download_url = ""
                for asset in data.get("assets") or []:
                    aname = str(asset.get("name") or "").lower()
                    if aname.endswith(".zip") and ("evo-rp" in aname or "win" in aname):
                        self.download_url = str(asset.get("browser_download_url") or "")
                        break
                if tag and is_newer(tag, APP_VERSION):
                    self.status = "available"
                else:
                    self.status = "up_to_date"
            except Exception as exc:
                self.status = "error"
                self.error_msg = str(exc)[:120]
            finally:
                self.checking = False
                if on_done:
                    on_done(self.get_state())

        threading.Thread(target=_worker, daemon=True).start()

    def open_release_page(self) -> tuple[bool, str]:
        url = self.release_url or (f"https://github.com/{self.repo}/releases" if self.repo else "")
        if not url:
            return False, "No GitHub repository URL configured."
        try:
            webbrowser.open(url)
            return True, "Opened GitHub Releases page in your browser."
        except Exception as exc:
            return False, f"Could not open browser: {exc}"

    def download_and_apply(self, close_callback=None) -> tuple[bool, str]:
        """Downloads the latest Windows release ZIP, verifies it, and launches a clean swap-and-restart helper."""
        if not IS_FROZEN:
            return self.open_release_page()
        if not self.download_url:
            return self.open_release_page()
        if self.updating:
            return False, "Update download already in progress."

        self.updating = True
        self.status = "applying"
        try:
            tmp_dir = tempfile.mkdtemp(prefix="evorp_upd_")
            zip_path = os.path.join(tmp_dir, "update.zip")
            stage_dir = os.path.join(tmp_dir, "stage")
            req = urllib.request.Request(self.download_url, headers={"User-Agent": f"EVO-RP/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=45.0) as resp, open(zip_path, "wb") as out:
                shutil.copyfileobj(resp, out)

            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(stage_dir)

            # Locate the folder inside the ZIP that holds EVO-RP.exe
            src_root = stage_dir
            if not os.path.exists(os.path.join(src_root, "EVO-RP.exe")):
                entries = [os.path.join(stage_dir, d) for d in os.listdir(stage_dir)]
                dirs = [d for d in entries if os.path.isdir(d) and os.path.exists(os.path.join(d, "EVO-RP.exe"))]
                if dirs:
                    src_root = dirs[0]
            if not os.path.exists(os.path.join(src_root, "EVO-RP.exe")):
                self.updating = False
                self.status = "error"
                return False, "Downloaded archive does not contain EVO-RP.exe."

            # Detached PowerShell helper: waits for this PID to exit, copies updated files (preserving portable saves), relaunches!
            ps_path = os.path.join(tmp_dir, "apply_update.ps1")
            pid = os.getpid()
            exe_target = os.path.join(APP_DIR, "EVO-RP.exe")
            ps_script = f"""
$ErrorActionPreference = 'SilentlyContinue'
$pidToWait = {pid}
for ($i = 0; $i -lt 40; $i++) {{
    if (-not (Get-Process -Id $pidToWait -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 250
}}
$src = '{src_root.replace("'", "''")}'
$dst = '{APP_DIR.replace("'", "''")}'
$skip = @('career_save.json', 'config.json', 'acevo_races_cache.json', 'portable.flag')
Get-ChildItem -Path $src -Force | ForEach-Object {{
    if ($skip -contains $_.Name) {{ return }}
    $destItem = Join-Path $dst $_.Name
    if ($_.PSIsContainer) {{
        if (Test-Path $destItem) {{ Remove-Item -Path $destItem -Recurse -Force }}
        Copy-Item -Path $_.FullName -Destination $destItem -Recurse -Force
    }} else {{
        Copy-Item -Path $_.FullName -Destination $destItem -Force
    }}
}}
Start-Process -FilePath '{exe_target.replace("'", "''")}' -WorkingDirectory $dst
Start-Sleep -Seconds 2
Remove-Item -Path '{tmp_dir.replace("'", "''")}' -Recurse -Force
"""
            with open(ps_path, "w", encoding="utf-8") as f:
                f.write(ps_script)

            subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ps_path],
                creationflags=0x08000000 | 0x00000008,
            )
            if close_callback:
                close_callback()
            return True, f"Applying EVO-RP v{self.latest_version} — restarting automatically..."
        except Exception as exc:
            self.updating = False
            self.status = "error"
            self.error_msg = str(exc)[:120]
            return False, f"Update failed: {self.error_msg}"
