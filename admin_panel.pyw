"""Windowless launcher for the EVO-RP Local Admin Control Panel (zero CMD window!).

Double-click `admin_panel.pyw` (or launch via EVO-RP's System Tray menu).
- If the Admin server is already running on 127.0.0.1:8765, opens the browser tab and exits immediately.
- Otherwise starts the local HTTP server silently in the background and opens http://127.0.0.1:8765.
- Stop the server anytime via the 'Stop' button in the Admin Panel topbar.
"""

import os
import sys
import threading
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)


def _is_running(host: str = "127.0.0.1", port: int = 8765) -> bool:
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False


def main():
    host, port = "127.0.0.1", 8765
    url = f"http://{host}:{port}"
    if _is_running(host, port):
        webbrowser.open(url)
        return

    from http.server import ThreadingHTTPServer
    import admin as admin_mod

    server = ThreadingHTTPServer((host, port), admin_mod.AdminHandler)
    admin_mod._SERVER_REF["server"] = server
    threading.Timer(0.35, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
