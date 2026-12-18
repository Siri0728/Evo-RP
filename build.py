"""Reproducible 1-command build & release packager for EVO-RP.

Generates:
  1. evo_rp.ico                        (crisp flat AC EVO motorsport app icon, stdlib PNG-in-ICO)
  2. release/EVO-RP/                   (ready-to-run standalone folder with EVO-RP.exe)
  3. release/EVO-RP-vX.Y.Z-win64.zip   (clean portable release archive; zero personal saves included!)

Usage:
    python build.py
"""

import os
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from paths import APP_NAME, APP_VERSION  # noqa: E402


def _make_png_rgba(w: int, h: int, rows: list[bytes]) -> bytes:
    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + r for r in rows)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )


def _generate_icon_gdi_png(size: int, png_out: str) -> bool:
    """Renders crisp anti-aliased 'EVO' (top) / 'RP' (bottom) in bold Corsa Red using Windows GDI+."""
    if os.name != "nt":
        return False
    ps = f"""
Add-Type -AssemblyName System.Drawing
$s = {size}
$bmp = New-Object System.Drawing.Bitmap($s, $s, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.Clear([System.Drawing.Color]::FromArgb(255, 9, 10, 13))

# Subtle steel outer frame + crisp top/bottom Corsa Red accents
$penFrame = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 42, 49, 62), [Math]::Max(2, [int]($s * 0.03)))
$g.DrawRectangle($penFrame, [int]($s * 0.02), [int]($s * 0.02), [int]($s * 0.96), [int]($s * 0.96))

$red = [System.Drawing.Color]::FromArgb(255, 230, 0, 18)
$redBrush = New-Object System.Drawing.SolidBrush($red)
$barH = [Math]::Max(4, [int]($s * 0.065))
$g.FillRectangle($redBrush, 0, 0, $s, $barH)
$g.FillRectangle($redBrush, 0, $s - $barH, $s, $barH)

# Pick Titillium Web if installed, otherwise Bahnschrift / Segoe UI Bold
$famName = 'Segoe UI'
foreach ($cand in @('Titillium Web', 'Bahnschrift', 'Segoe UI', 'Arial')) {{
    try {{
        $tf = New-Object System.Drawing.FontFamily($cand)
        $famName = $cand
        $tf.Dispose()
        break
    }} catch {{}}
}}
$style = [System.Drawing.FontStyle]::Bold
$sf = New-Object System.Drawing.StringFormat
$sf.Alignment = [System.Drawing.StringAlignment]::Center
$sf.LineAlignment = [System.Drawing.StringAlignment]::Center

$fTop = New-Object System.Drawing.Font($famName, [float]($s * 0.34), $style, [System.Drawing.GraphicsUnit]::Pixel)
$fBot = New-Object System.Drawing.Font($famName, [float]($s * 0.38), $style, [System.Drawing.GraphicsUnit]::Pixel)

$rectTop = New-Object System.Drawing.RectangleF(0, [float]($s * 0.09), [float]$s, [float]($s * 0.42))
$rectBot = New-Object System.Drawing.RectangleF(0, [float]($s * 0.47), [float]$s, [float]($s * 0.44))
$g.DrawString('EVO', $fTop, $redBrush, $rectTop, $sf)
$g.DrawString('RP',  $fBot, $redBrush, $rectBot, $sf)

$bmp.Save('{png_out.replace("'", "''")}', [System.Drawing.Imaging.ImageFormat]::Png)
$fTop.Dispose(); $fBot.Dispose(); $sf.Dispose(); $redBrush.Dispose(); $penFrame.Dispose(); $g.Dispose(); $bmp.Dispose()
"""
    try:
        rc = subprocess.call(
            ["powershell", "-NoProfile", "-Command", ps],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        return rc == 0 and os.path.exists(png_out) and os.path.getsize(png_out) > 200
    except Exception:
        return False


def _resize_src_icon_png(src_img: str, size: int, png_out: str) -> bool:
    """High-quality bicubic resize of evo_rp_icon_src.jpg into a crisp square PNG for multi-size Windows .ico."""
    if os.name != "nt" or not os.path.exists(src_img):
        return False
    ps = f"""
Add-Type -AssemblyName System.Drawing
$s = {size}
$src = [System.Drawing.Image]::FromFile('{src_img.replace("'", "''")}')
$bmp = New-Object System.Drawing.Bitmap($s, $s, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$g.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
$g.DrawImage($src, 0, 0, $s, $s)
$bmp.Save('{png_out.replace("'", "''")}', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose(); $src.Dispose()
"""
    try:
        rc = subprocess.call(
            ["powershell", "-NoProfile", "-Command", ps],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        return rc == 0 and os.path.exists(png_out) and os.path.getsize(png_out) > 200
    except Exception:
        return False


def generate_icon(out_path: str):
    """Generates a multi-resolution (256, 64, 48, 32, 16) Windows .ico from 'evo-rp icon.png' (or fallback)."""
    sizes = [256, 64, 48, 32, 16]
    src_img = os.path.join(ROOT, "evo-rp icon.png")
    if not os.path.exists(src_img):
        src_img = os.path.join(ROOT, "evo_rp_icon_src.jpg")
    png_blobs = []
    for sz in sizes:
        tmp_png = os.path.join(ROOT, f"_tmp_ico_{sz}.png")
        try:
            ok = _resize_src_icon_png(src_img, sz, tmp_png) or _generate_icon_gdi_png(sz, tmp_png)
            if ok:
                with open(tmp_png, "rb") as f:
                    png_blobs.append((sz, f.read()))
        finally:
            if os.path.exists(tmp_png):
                try:
                    os.remove(tmp_png)
                except Exception:
                    pass

    if not png_blobs:
        # Pure-Python fallback (64x64 bold Corsa Red EVO / RP)
        w = h = 64
        bg = (9, 10, 13, 255)
        red = (230, 0, 18, 255)
        glyphs = {
            "E": ["1111", "1000", "1110", "1000", "1111"],
            "V": ["1001", "1001", "1001", "0110", "0110"],
            "O": ["0110", "1001", "1001", "1001", "0110"],
            "R": ["1110", "1001", "1110", "1010", "1001"],
            "P": ["1110", "1001", "1110", "1000", "1000"],
        }
        grid = [[bg for _ in range(w)] for _ in range(h)]
        for y in range(4):
            for x in range(w):
                grid[y][x] = red
                grid[h - 1 - y][x] = red
        for row_idx, word in enumerate(("EVO", "RP")):
            sc = 3 if word == "EVO" else 4
            word_w = len(word) * (4 * sc) + (len(word) - 1) * sc
            ox = (w - word_w) // 2
            oy = 11 if row_idx == 0 else 34
            for ci, ch in enumerate(word):
                g_map = glyphs[ch]
                cx = ox + ci * (5 * sc)
                for gy, r_str in enumerate(g_map):
                    for gx, bit in enumerate(r_str):
                        if bit == "1":
                            for dy in range(sc):
                                for dx in range(sc):
                                    grid[oy + gy * sc + dy][cx + gx * sc + dx] = red
        rows = [b"".join(struct.pack("BBBB", *px) for px in r) for r in grid]
        png_blobs = [(w, _make_png_rgba(w, h, rows))]

    # Pack all PNG images into a single standard multi-size Windows .ico container
    count = len(png_blobs)
    ico_hdr = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = []
    for sz, blob in png_blobs:
        dim = 0 if sz >= 256 else sz
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset))
        offset += len(blob)
    with open(out_path, "wb") as f:
        f.write(ico_hdr + b"".join(entries) + b"".join(blob for _, blob in png_blobs))


def main():
    os.chdir(ROOT)
    ico_path = os.path.join(ROOT, "evo_rp.ico")
    generate_icon(ico_path)
    print(f"[1/4] Generated app icon: {ico_path}")

    # Verify PyInstaller is available
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("ERROR: PyInstaller is not installed. Run: pip install -r requirements-build.txt")
        sys.exit(1)

    print(f"[2/4] Compiling {APP_NAME} v{APP_VERSION} via PyInstaller...")
    cmd = [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", "EVO-RP.spec"]
    rc = subprocess.call(cmd)
    if rc != 0:
        print(f"ERROR: PyInstaller failed with exit code {rc}")
        sys.exit(rc)

    dist_app = os.path.join(ROOT, "dist", "EVO-RP")
    exe_path = os.path.join(dist_app, "EVO-RP.exe")
    if not os.path.exists(exe_path):
        print(f"ERROR: Expected compiled binary missing at {exe_path}")
        sys.exit(1)

    # Assemble clean release folder (zero personal saves or caches!)
    rel_dir = os.path.join(ROOT, "release")
    rel_app = os.path.join(rel_dir, "EVO-RP")
    if os.path.exists(rel_app):
        shutil.rmtree(rel_app)
    os.makedirs(rel_dir, exist_ok=True)
    shutil.copytree(dist_app, rel_app)

    for extra in ("launch_with_game.vbs", "README.md", "LICENSE"):
        src = os.path.join(ROOT, extra)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(rel_app, extra))

    docs_src = os.path.join(ROOT, "docs")
    if os.path.isdir(docs_src):
        shutil.copytree(docs_src, os.path.join(rel_app, "docs"))

    # Safety scrub: never ship personal saves inside a release folder
    for forbidden in ("career_save.json", "config.json", "acevo_races_cache.json", "portable.flag"):
        fp = os.path.join(rel_app, forbidden)
        if os.path.exists(fp):
            os.remove(fp)

    print(f"[3/4] Assembled clean standalone folder: {rel_app}")

    # Create portable release ZIP (root folder inside zip = EVO-RP/)
    zip_name = f"{APP_NAME}-v{APP_VERSION}-win64.zip"
    zip_path = os.path.join(rel_dir, zip_name)
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for base, _, files in os.walk(rel_app):
            for fn in files:
                full = os.path.join(base, fn)
                arc = os.path.relpath(full, rel_dir)
                zf.write(full, arc)

    size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    print(f"[4/4] Built release archive: {zip_path} ({size_mb:.1f} MB)")
    print("DONE! Share the ZIP directly — players just unzip & double-click EVO-RP.exe.")


if __name__ == "__main__":
    main()
