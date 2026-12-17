"""Build Erabox's MSIX package for the Microsoft Store (Windows only).

Usage (after PyInstaller has made dist\\Erabox):
    python msix\\build_msix.py [--version X.Y.Z] [--dist dist\\Erabox] [--out installer\\Output]

The Store signs the package itself, so this makes an UNSIGNED .msix to upload in Partner Center.
(To try it on your own PC first, see "Test the Store package" in msix\\README.md.)

The package identity must match Partner Center > your app > Product management > Product identity.
Set these environment variables (GitHub: repository Settings > Secrets and variables > Actions > Variables):
    MSIX_IDENTITY_NAME            Package/Identity/Name            e.g. 12345YourName.Erabox
    MSIX_PUBLISHER                Package/Identity/Publisher       e.g. CN=1A2B3C4D-....
    MSIX_PUBLISHER_DISPLAY_NAME   Package/Properties/PublisherDisplayName
Without them a placeholder identity is used: fine for a test build, refused by the Store.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "msix"

PLACEHOLDER = {
    "MSIX_IDENTITY_NAME": "Erabox.Test",
    "MSIX_PUBLISHER": "CN=Erabox Test",
    "MSIX_PUBLISHER_DISPLAY_NAME": "Erabox",
}

# name: (width, height) at scale-100. The icon is drawn centered; wide tiles get transparent sides.
LOGOS = {
    "StoreLogo": (50, 50),
    "Square44x44Logo": (44, 44),
    "Square150x150Logo": (150, 150),
    "Wide310x150Logo": (310, 150),
    "SmallTile": (71, 71),
    "LargeTile": (310, 310),
}
SCALES = (100, 125, 150, 200, 400)
TARGET_SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256)


def app_version():
    text = (ROOT / "erabox.py").read_text(encoding="utf-8")
    return re.search(r'^APP_VERSION\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', text, re.M).group(1)


def xml_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def draw(icon, w, h, pad):
    """The icon centered on a transparent w x h canvas, with `pad` (0..1) of the short side as margin."""
    side = max(1, round(min(w, h) * (1 - 2 * pad)))
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img = icon.resize((side, side), Image.LANCZOS)
    canvas.alpha_composite(img, ((w - side) // 2, (h - side) // 2))
    return canvas


def make_logos(dest):
    icon = Image.open(ROOT / "assets" / "erabox.png").convert("RGBA")
    dest.mkdir(parents=True, exist_ok=True)
    for name, (w, h) in LOGOS.items():
        # Tiles look best with some breathing room; small icons use the full square.
        pad = 0 if name in ("StoreLogo", "Square44x44Logo") else 0.16
        for s in SCALES:
            draw(icon, round(w * s / 100), round(h * s / 100), pad).save(dest / f"{name}.scale-{s}.png")
    for t in TARGET_SIZES:
        img = draw(icon, t, t, 0)
        img.save(dest / f"Square44x44Logo.targetsize-{t}.png")
        # Taskbar and Start use "unplated" icons: without them Windows puts the icon on a colored plate.
        img.save(dest / f"Square44x44Logo.targetsize-{t}_altform-unplated.png")
        img.save(dest / f"Square44x44Logo.targetsize-{t}_altform-lightunplated.png")


def sdk_tool(name):
    roots = [os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files")]
    found = []
    for r in roots:
        found += glob.glob(os.path.join(r, "Windows Kits", "10", "bin", "10.*", "x64", name))
    if not found:
        found = [shutil.which(name)] if shutil.which(name) else []
    if not found:
        sys.exit(f"{name} not found: install the Windows 10/11 SDK (winget install Microsoft.WindowsSDK.10.0.26100).")

    def ver(p):
        m = re.search(r"\\(10\.[0-9.]+)\\", p)
        return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)

    return sorted(found, key=ver)[-1]


def run(cmd):
    print(">", " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default=None, help="X.Y.Z (default: APP_VERSION in erabox.py)")
    ap.add_argument("--dist", default=str(ROOT / "dist" / "Erabox"), help="PyInstaller output folder")
    ap.add_argument("--out", default=str(ROOT / "installer" / "Output"), help="where to put the .msix")
    args = ap.parse_args()

    version = args.version or app_version()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit(f"Version must be X.Y.Z, got {version!r}")
    dist = Path(args.dist)
    if not (dist / "Erabox.exe").is_file():
        sys.exit(f"{dist}\\Erabox.exe not found: build Erabox.exe with PyInstaller first.")

    values = {}
    for key, fallback in PLACEHOLDER.items():
        v = (os.environ.get(key) or "").strip()
        if not v:
            print(f"warning: {key} not set, using placeholder {fallback!r} (the Store will refuse this package)")
            v = fallback
        values[key] = v

    work = ROOT / "build" / "msix"
    stage = work / "package"
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(dist, stage)

    manifest = (HERE / "AppxManifest.xml").read_text(encoding="utf-8")
    manifest = (manifest.replace("{{IDENTITY_NAME}}", xml_escape(values["MSIX_IDENTITY_NAME"]))
                .replace("{{PUBLISHER}}", xml_escape(values["MSIX_PUBLISHER"]))
                .replace("{{PUBLISHER_DISPLAY_NAME}}", xml_escape(values["MSIX_PUBLISHER_DISPLAY_NAME"]))
                .replace("{{VERSION}}", version))
    left = re.findall(r"\{\{[A-Z_]+\}\}", manifest)
    if left:
        sys.exit(f"Unfilled manifest values: {left}")
    (stage / "AppxManifest.xml").write_text(manifest, encoding="utf-8")

    # Logos, and a resources.pri so Windows picks the right size for each place (Start, taskbar, Store).
    # makepri indexes a folder holding only the Assets, not the whole app.
    pri_src = work / "pri"
    make_logos(pri_src / "Assets")
    shutil.copytree(pri_src / "Assets", stage / "Assets")
    makepri = sdk_tool("makepri.exe")
    run([makepri, "createconfig", "/cf", work / "priconfig.xml", "/dq", "en-US", "/pv", "10.0.0", "/o"])
    run([makepri, "new", "/pr", pri_src, "/cf", work / "priconfig.xml", "/mn", stage / "AppxManifest.xml",
         "/of", stage / "resources.pri", "/o"])

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    msix = out / f"Erabox-{version}.msix"
    run([sdk_tool("makeappx.exe"), "pack", "/d", stage, "/p", msix, "/o"])
    print(f"\nDone: {msix}")
    print("Upload it in Partner Center > your app > Packages. It's unsigned on purpose: the Store signs it.")


if __name__ == "__main__":
    main()
