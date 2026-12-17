"""Set Erabox's version in every file that carries it.

Usage:  python bump_version.py 2.4.4

Then commit and push to main. GitHub Actions sees the new version, tags it,
publishes the release and puts the installer on the website.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent


def current_version():
    text = (ROOT / "erabox.py").read_text(encoding="utf-8")
    return re.search(r'^APP_VERSION\s*=\s*"([0-9.]+)"', text, re.M).group(1)


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        sys.exit("Usage: python bump_version.py X.Y.Z")
    new = sys.argv[1]
    old = current_version()
    if new == old:
        sys.exit(f"Already at {old}.")
    old_t, new_t = old.replace(".", ", "), new.replace(".", ", ")

    edits = {
        "erabox.py": [(f'APP_VERSION = "{old}"', f'APP_VERSION = "{new}"')],
        "version_info.txt": [
            (f"({old_t}, 0)", f"({new_t}, 0)"),
            (f"'{old}'", f"'{new}'"),
        ],
        "installer/Erabox.iss": [(f'#define AppVersion "{old}"', f'#define AppVersion "{new}"')],
        "build_installer.bat": [(f"Erabox-Setup-{old}.exe", f"Erabox-Setup-{new}.exe")],
        "README.md": [(f"Erabox-Setup-{old}.exe", f"Erabox-Setup-{new}.exe")],
    }
    for name, pairs in edits.items():
        path = ROOT / name
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        for a, b in pairs:
            if a not in text:
                sys.exit(f"{name}: '{a}' not found, nothing changed in it. Fix it by hand.")
            text = text.replace(a, b)
        with open(path, "w", encoding="utf-8", newline="") as f:  # keep its line endings
            f.write(text)
        print(f"{name}: {old} -> {new}")
    print(f"\nNow commit and push to main: the release {new} is published automatically.")


if __name__ == "__main__":
    main()
