#!/usr/bin/env python3
"""
Erabox - a desktop photo gallery that also receives photos from your phone.

* Gallery UI: a local web app shown in a native window (pywebview / Edge WebView2),
  served only on 127.0.0.1 and locked with a per-launch key.
* Phone receive: a separate server on your Wi-Fi. Scan the QR code on an iPhone
  or Android phone, pick photos, and they're saved and indexed straight away.

Run:  python erabox.py            (window)
      python erabox.py --browser  (open in your normal browser instead)
"""

import argparse
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from cloud import AuthLost, CloudError, Drive
from library import Library, drive_present
from phone_usb import UsbImport
from video import Playback

APP_NAME = "Erabox"
APP_VERSION = "2.7.0"
LAN_PORT = 8765
CHUNK = 1024 * 1024

WINDOW = None  # pywebview window, when running in one


def resource_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


UI_DIR = resource_dir() / "ui"


def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


def migrate_from_photodrop():
    """Erabox was called PhotoDrop before 2.2: move its library, albums and Google sign-in over once."""
    new = data_dir()
    old = new.parent / "PhotoDrop"
    if old.is_dir() and not new.exists():
        try:
            shutil.move(str(old), str(new))
        except OSError:
            shutil.copytree(old, new, dirs_exist_ok=True)


def default_save_dir() -> Path:
    return Path.home() / "Pictures" / "Erabox"


def check_writable(folder: str):
    """Raises ValueError with a plain message when new photos can't be saved in folder."""
    if not drive_present(folder):
        raise ValueError(f"The drive for {folder} isn't connected. Plug it in and try again.")
    try:
        os.makedirs(folder, exist_ok=True)
        probe = os.path.join(folder, f".erabox-{secrets.token_hex(4)}.tmp")
        with open(probe, "wb") as f:
            f.write(b"ok")
        os.remove(probe)
    except OSError as e:
        raise ValueError(f"Erabox can't save photos in {folder}: {e.strerror or e}") from e


def settings_file() -> Path:
    return data_dir() / "settings.json"


def load_settings() -> dict:
    try:
        return json.loads(settings_file().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(d: dict):
    try:
        settings_file().parent.mkdir(parents=True, exist_ok=True)
        settings_file().write_text(json.dumps(d, indent=2), encoding="utf-8")
    except Exception:
        pass


def default_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def all_ips() -> list:
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    d = default_ip()
    ips.add(d)
    ips = [ip for ip in ips if not ip.startswith("127.")] or [d]
    ips.sort(key=lambda ip: (ip != d, ip))
    return ips


def safe_name(name: str) -> str:
    name = os.path.basename(name.replace("\\", "/"))
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
    if not name or name.upper().split(".")[0] in reserved:
        name = f"photo_{int(time.time())}_{name}"
    return name[:180]


def show_in_folder(path: str):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


def open_folder(path: str):
    if sys.platform == "win32":
        os.startfile(os.path.normpath(path))  # noqa: S606 - a folder from the library
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def pick_folder():
    """Native folder picker when running in a window; None otherwise."""
    if WINDOW is None:
        return None
    import webview

    kind = getattr(getattr(webview, "FileDialog", None), "FOLDER", None)
    if kind is None:
        kind = webview.FOLDER_DIALOG
    res = WINDOW.create_file_dialog(kind)
    if not res:
        return ""
    return res[0] if isinstance(res, (list, tuple)) else res


def pick_file(description, pattern):
    """Native open-file dialog when running in a window; None otherwise."""
    if WINDOW is None:
        return None
    import webview

    kind = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
    if kind is None:
        kind = webview.OPEN_DIALOG
    res = WINDOW.create_file_dialog(kind, file_types=(f"{description} ({pattern})",))
    if not res:
        return ""
    return res[0] if isinstance(res, (list, tuple)) else res


OAUTH_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Erabox</title>
<style>body{font:16px 'Segoe UI',system-ui,sans-serif;background:#0e0f11;color:#e9eaec;display:flex;
align-items:center;justify-content:center;height:100vh;margin:0}div{max-width:440px;text-align:center}
h1{font-size:22px}p{color:#9aa0a8;line-height:1.5}b{color:%s}</style></head>
<body><div><h1><b>%s</b></h1><p>%s</p></div></body></html>"""


# --------------------------------------------------------------------------- #
# Phone receive server (on the Wi-Fi network, token-protected)
# --------------------------------------------------------------------------- #
class PhoneServer:
    def __init__(self, save_dir, token, port, on_saved, on_folder=lambda p: None):
        self.wanted_dir = Path(save_dir)  # where the person chose to save (may be an external drive)
        self.on_folder = on_folder  # makes sure a save folder is in the library
        self.token = token
        self.port = port
        self.on_saved = on_saved
        self.lock = threading.Lock()
        self.httpd = None
        self.state = {"visits": 0, "last_visit": None, "device": None, "received": 0,
                      "last_received": None, "error": None}

    def start(self):
        handler = _phone_handler(self)
        err = None
        for port in range(self.port, self.port + 20):
            try:
                self.httpd = ThreadingHTTPServer(("0.0.0.0", port), handler)
                self.port = port
                break
            except OSError as e:
                err = e
        else:
            raise RuntimeError(f"No free port near {self.port}: {err}")
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url(self, ip):
        return f"http://{ip}:{self.port}/{self.token}"

    @property
    def offline(self):
        """True while the chosen save folder's drive (e.g. an external drive) is unplugged."""
        return not drive_present(self.wanted_dir)

    @property
    def save_dir(self) -> Path:
        """Where new photos go right now: the chosen folder, or Pictures\\Erabox on this PC while
        the chosen folder's drive is unplugged, so nothing is lost. Switches back by itself."""
        folder = default_save_dir() if self.offline else self.wanted_dir
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            folder = default_save_dir()
            folder.mkdir(parents=True, exist_ok=True)
        try:
            self.on_folder(str(folder))
        except Exception:
            pass
        return folder

    def store(self, rfile, length, name, mtime_ms):
        folder = self.save_dir
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / f".erabox-{secrets.token_hex(6)}.part"
        remaining = length
        try:
            with open(tmp, "wb") as f:
                while remaining > 0:
                    chunk = rfile.read(min(CHUNK, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)
            if remaining:
                raise IOError("upload was interrupted")
            with self.lock:
                final = folder / safe_name(name)
                stem, suffix, i = final.stem, final.suffix, 1
                while final.exists():
                    final = folder / f"{stem} ({i}){suffix}"
                    i += 1
                os.replace(tmp, final)
        except BaseException:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
        if mtime_ms:
            try:
                t = int(mtime_ms) / 1000
                os.utime(final, (t, t))
            except (ValueError, OSError):
                pass
        return final


def _phone_handler(srv: PhoneServer):
    class H(BaseHTTPRequestHandler):
        server_version = "Erabox/2.0"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="text/plain; charset=utf-8"):
            data = body.encode("utf-8") if isinstance(body, str) else body
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _route(self):
            u = urlparse(self.path)
            parts = [p for p in u.path.split("/") if p]
            if not parts or not secrets.compare_digest(parts[0].encode("utf-8", "replace"),
                                                       srv.token.encode()):
                return None, u
            return "/".join(parts[1:]), u

        def do_GET(self):
            sub, _ = self._route()
            if sub is None:
                return self._send(404, "This link has expired. Scan the QR code in Erabox again.")
            if sub == "":
                ua = self.headers.get("User-Agent", "")
                srv.state.update(visits=srv.state["visits"] + 1, last_visit=time.time(),
                                 device="iPhone" if "iPhone" in ua or "iPad" in ua
                                 else "Android phone" if "Android" in ua else "Phone")
                return self._send(200, (UI_DIR / "phone.html").read_bytes(), "text/html; charset=utf-8")
            if sub == "ping":
                return self._send(200, "ok")
            self._send(404, "Not found")

        def do_POST(self):
            sub, u = self._route()
            if sub != "upload":
                return self._send(404, "Not found")
            q = parse_qs(u.query)
            name = q.get("name", ["photo"])[0]
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self._send(411, "Length required")
            try:
                path = srv.store(self.rfile, length, name, q.get("lm", [""])[0])
            except Exception as e:  # noqa: BLE001
                srv.state["error"] = f"{name}: {e}"
                return self._send(500, json.dumps({"error": str(e)}), "application/json")
            srv.state.update(received=srv.state["received"] + 1, last_received=time.time(), error=None)
            srv.on_saved(str(path))
            self._send(200, json.dumps({"saved": path.name}), "application/json")

    return H


# --------------------------------------------------------------------------- #
# Gallery app server (127.0.0.1 only, key-protected)
# --------------------------------------------------------------------------- #
class AppServer:
    def __init__(self, lib: Library, phone: PhoneServer, settings: dict, drive: Drive, usb=None):
        self.lib = lib
        self.usb = usb
        self.phone = phone
        self.drive = drive
        self.settings = settings
        self.playback = Playback(data_dir())
        self.key = secrets.token_urlsafe(18)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _app_handler(self))
        self.port = self.httpd.server_address[1]

    def start(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url(self):
        return f"http://127.0.0.1:{self.port}/?k={self.key}"

    def persist(self):
        self.settings.update(token=self.phone.token, port=self.phone.port,
                             save_dir=str(self.phone.wanted_dir))
        save_settings(self.settings)

    # ---- API implementations -------------------------------------------
    def status(self):
        ip = self.settings.get("ip")
        ips = all_ips()
        if ip not in ips:
            ip = ips[0]
        save_dir = self.phone.save_dir
        try:
            du = shutil.disk_usage(save_dir)
            disk = {"label": os.path.splitdrive(str(save_dir))[0] or "Disk",
                    "total": du.total, "free": du.free}
        except OSError:
            disk = None
        return {
            "app_version": APP_VERSION,
            "theme": self.settings.get("theme", "dark"),
            "disk": disk,
            "drive": self.drive.status(),
            "version": self.lib.version,
            "indexing": self.lib.progress,
            "counts": self.lib.counts(),
            "albums": self.lib.albums(),
            "people": self.lib.people_status(),
            "folders": self.lib.folders(),
            "sort_undo": self.lib.sort_undo_info(),
            "move": self.lib.move_progress,
            "usb": self.usb.public() if self.usb else None,
            "phone": {**self.phone.state, "url": self.phone.url(ip), "ip": ip, "ips": ips,
                      "save_dir": str(save_dir), "save_wanted": str(self.phone.wanted_dir),
                      "save_offline": save_dir != self.phone.wanted_dir,
                      "save_choices": self.save_choices(),
                      "ask_save_dir": not self.settings.get("save_asked")},
        }

    def save_choices(self):
        """Folders to offer when choosing where photos go: the current one, ones used before
        (other drives, external drives) and Pictures\\Erabox, with free space on each drive."""
        out, seen = [], set()
        for p in [str(self.phone.wanted_dir), *self.settings.get("save_dirs", []), str(default_save_dir())]:
            key = os.path.normcase(os.path.normpath(p))
            if key in seen:
                continue
            seen.add(key)
            online, free = drive_present(p), None
            if online:
                q = p
                while not os.path.isdir(q) and os.path.dirname(q) != q:
                    q = os.path.dirname(q)  # the folder may not exist yet: ask its drive
                try:
                    free = shutil.disk_usage(q).free
                except OSError:
                    pass
            out.append({"path": p, "online": online, "free": free,
                        "drive": os.path.splitdrive(p)[0] or None})
        return out

    def qr(self, text):
        try:
            import qrcode
        except ImportError:
            return None
        q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(text)
        q.make(fit=True)
        return [[1 if v else 0 for v in row] for row in q.get_matrix()]

    def api(self, method, path, body, query):
        L = self.lib
        if path == "status":
            return self.status()
        if path == "photos":
            return {"items": L.list(query.get("view", "all"), query.get("q", ""))}
        if path.startswith("photo/"):
            return L.detail(int(path.split("/")[1])) or {}
        if path.startswith("video/"):
            parts = path.split("/")
            vpath, _, kind = L.path_of(int(parts[1]))
            if not vpath or kind != "video":
                raise KeyError(path)
            if len(parts) > 2 and parts[2] == "convert":
                self.playback.start(int(parts[1]), vpath, prepare=bool(body.get("prepare")))
            elif len(parts) > 2 and parts[2] == "cancel":
                self.playback.cancel(int(parts[1]))
            return self.playback.info(int(parts[1]), vpath)
        if path == "duplicates":
            return {"groups": L.duplicates()}
        if path == "people":
            return {"people": L.people(bool(query.get("hidden"))), **L.people_status()}
        if path == "qr":
            return {"matrix": self.qr(query.get("text", ""))}
        if path == "stats":
            st = self.lib.stats()
            st["disks"] = self.lib.disks([str(self.phone.save_dir)])
            st["save_dir"] = str(self.phone.wanted_dir)
            st["drive_quota"] = self.drive.status()["quota"]
            return st
        if method != "POST":
            raise KeyError(path)
        ids = body.get("ids", [])
        if path == "fav":
            L.set_fav(ids, bool(body.get("value", True)))
            return {"ok": True}
        if path == "trash":
            return L.trash(ids)
        if path == "organize":
            return L.organize(ids, dry_run=bool(body.get("dry_run", True)), groups=body.get("groups"))
        if path == "organize/undo":
            return L.undo_organize()
        if path == "albums/create":
            aid = L.create_album(body.get("name"))
            if ids:
                L.album_add(aid, ids)
            return {"id": aid}
        if path == "albums/add":
            L.album_add(body["album"], ids)
            return {"ok": True}
        if path == "albums/remove":
            L.album_remove(body["album"], ids)
            return {"ok": True}
        if path == "albums/rename":
            L.rename_album(body["album"], body.get("name"))
            return {"ok": True}
        if path == "albums/delete":
            L.delete_album(body["album"])
            return {"ok": True}
        if path == "people/name":
            return L.name_person(body["person"], body.get("name"))
        if path == "people/merge":
            L.merge_people(body["person"], body.get("others", []))
            return {"ok": True}
        if path == "people/hide":
            L.hide_person(body["person"], bool(body.get("value", True)))
            return {"ok": True}
        if path == "people/remove":
            L.remove_from_person(body["person"], ids)
            return {"ok": True}
        if path == "people/cover":
            L.set_cover(body["person"], body["face"])
            return {"ok": True}
        if path == "faces/name":
            return L.name_face(body["face"], body.get("name"))
        if path == "people/enabled":
            self.settings["people"] = bool(body.get("value", True))
            self.persist()
            L.set_faces_enabled(self.settings["people"])
            return {"ok": True}
        if path == "people/forget":
            L.forget_faces()
            return {"ok": True}
        if path == "folders/pick":
            p = pick_folder()
            return {"path": p, "native": WINDOW is not None}
        if path == "folders/add":
            return L.add_folder(body["path"], body.get("skip"))
        if path == "folders/tree":
            return L.subfolders(body["root"], body.get("path"))
        if path == "folders/choose":
            return L.choose_subfolders(int(body["id"]), body.get("skip", []), bool(body.get("dry_run", True)))
        if path == "folders/reveal":
            p = L.open_folder_path(int(body["id"]))
            if not p:
                return {"ok": False}
            if not os.path.isdir(p):
                return {"ok": False, "missing": True, "path": p,
                        "drive": os.path.splitdrive(p)[0] or None, "drive_connected": drive_present(p)}
            open_folder(p)
            return {"ok": True}
        if path == "folders/move":
            fid = int(body["id"])
            src = L.open_folder_path(fid)
            r = L.move_folder_async(fid, body["dest"])
            # Photos from the phone were going into this folder: follow it to its new place.
            w = str(self.phone.wanted_dir)
            if src and (os.path.normcase(w) + os.sep).startswith(os.path.normcase(src) + os.sep):
                self.phone.wanted_dir = Path(r["target"] + w[len(src):])
                self.settings["save_dirs"] = [str(self.phone.wanted_dir)] + [
                    d for d in self.settings.get("save_dirs", [])
                    if not (os.path.normcase(d) + os.sep).startswith(os.path.normcase(src) + os.sep)]
                self.persist()
            return r
        if path == "folders/remove":
            L.remove_folder(int(body["id"]))
            return {"ok": True}
        if path == "rescan":
            L.scan_async()
            return {"ok": True}
        if path == "reveal":
            p, _, _ = L.path_of(int(body["id"]))
            if not p:
                return {"ok": False}
            if not os.path.exists(p):
                # Windows Explorer opens Documents for a path that isn't there, so say where it was
                # instead: usually an external drive that's unplugged.
                return {"ok": False, "missing": True, "path": p,
                        "drive": os.path.splitdrive(p)[0] or None, "drive_connected": drive_present(p)}
            show_in_folder(p)
            return {"ok": True}
        if path == "settings/theme":
            theme = body.get("theme")
            if theme not in ("dark", "light", "purple", "blue", "yellow"):
                raise ValueError("Unknown theme")
            self.settings["theme"] = theme
            self.persist()
            return {"ok": True}
        if path == "open_url":
            url = body.get("url", "")
            if not (re.match(r"^https://(drive|myaccount|console\.cloud|support)\.google\.com/", url)
                    or url == "https://buymeacoffee.com/erabox"):
                raise ValueError("Not an allowed link")
            webbrowser.open(url)
            return {"ok": True}
        if path == "drive/client":
            if body.get("pick"):
                f = pick_file("Google client file", "*.json")
                if f is None:
                    return {"native": False}
                if not f:
                    return {"native": True, "cancelled": True}
                return {"native": True, **self.drive.set_client(Path(f).read_text(encoding="utf-8"))}
            return self.drive.set_client(body.get("json", ""))
        if path == "drive/connect":
            url = self.drive.begin_auth(f"http://127.0.0.1:{self.port}/oauth/callback")
            return {"url": url}
        if path == "drive/disconnect":
            self.drive.disconnect()
            return {"ok": True}
        if path == "drive/upload":
            if not self.drive.connected:
                raise ValueError("Connect Google Drive first (Google Drive in the sidebar).")
            return self.drive.queue(ids)
        if path == "drive/backup_all":
            self.drive.queue_all()
            return {"ok": True}
        if path == "drive/retry":
            self.drive.retry_failed()
            return {"ok": True}
        if path == "drive/cancel":
            self.drive.cancel_queue()
            return {"ok": True}
        if path == "drive/pause":
            self.drive.set_paused(body.get("value", True))
            return {"ok": True}
        if path == "drive/auto":
            self.drive.set_auto(body.get("value", True))
            return {"ok": True}
        if path == "usb/scan":
            self.usb.scan()
            return {"ok": True}
        if path == "usb/start":
            self.usb.start(body.get("months", []), bool(body.get("again")))
            return {"ok": True}
        if path == "usb/cancel":
            self.usb.cancel()
            return {"ok": True}
        if path == "usb/reset":
            self.usb.reset()
            return {"ok": True}
        if path == "phone/newlink":
            self.phone.token = secrets.token_urlsafe(6)
            self.persist()
            return {"ok": True}
        if path == "phone/ip":
            self.settings["ip"] = body.get("ip")
            self.persist()
            return {"ok": True}
        if path == "phone/savedir":
            p = os.path.normpath(os.path.abspath(body["path"]))
            check_writable(p)
            self.phone.wanted_dir = Path(p)
            self.settings["save_asked"] = True
            recent = [d for d in self.settings.get("save_dirs", [])
                      if os.path.normcase(d) != os.path.normcase(p)]
            self.settings["save_dirs"] = [p, *recent][:6]
            added = L.folder_for(os.path.join(p, "x")) is None
            if added:
                L.add_folder(p)
            self.persist()
            return {"ok": True, "path": p, "added": added}
        raise KeyError(path)


def _app_handler(app: AppServer):
    class H(BaseHTTPRequestHandler):
        server_version = "Erabox/2.0"

        def log_message(self, *a):
            pass

        # -- helpers --
        def _send(self, code, body, ctype="application/json", extra=None):
            data = body.encode("utf-8") if isinstance(body, str) else body
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj), "application/json", {"Cache-Control": "no-store"})

        def _allowed(self, u):
            host = self.headers.get("Host", "")
            if host not in (f"127.0.0.1:{app.port}", f"localhost:{app.port}"):
                return False  # blocks DNS-rebinding tricks from other sites
            p = u.path
            if p in ("/", "/index.html", "/oauth/callback") or p.startswith("/ui/"):
                return True  # static files hold no photo data; the OAuth callback is checked by its state
            key = self.headers.get("X-Key") or parse_qs(u.query).get("k", [""])[0]
            return secrets.compare_digest(key.encode(), app.key.encode())

        def _file(self, path, ctype=None, cache=True):
            try:
                size = os.path.getsize(path)
            except OSError:
                return self._send(404, "missing", "text/plain")
            ctype = ctype or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            start, end, code = 0, size - 1, 200
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes=") and size:
                try:
                    s, e = rng[6:].split(",")[0].split("-")
                    if s:
                        start, end = int(s), (int(e) if e else size - 1)
                    else:
                        start = max(0, size - int(e))
                    end = min(end, size - 1)
                    if start > end:
                        raise ValueError
                    code = 206
                except ValueError:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(end - start + 1))
                if code == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Cache-Control", "private, max-age=86400" if cache else "no-store")
                self.end_headers()
                if self.command == "HEAD":
                    return
                with open(path, "rb") as f:
                    f.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = f.read(min(CHUNK, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def _live(self, pid):
            """A video that is still converting: send it as it grows (no length, no seeking)."""
            job = app.playback.jobs.get(pid)
            if not job or not job.get("playable"):
                return self._send(404, "", "text/plain")
            try:
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command == "HEAD":
                    return
                app.playback.stream(pid, self.wfile.write)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            self.close_connection = True

        # -- routing --
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/favicon.ico":
                return self._file(UI_DIR / "icon.png", "image/png")
            if not self._allowed(u):
                return self._send(403, "Forbidden", "text/plain")
            p = unquote(u.path)
            if p in ("/", "/index.html"):
                return self._file(UI_DIR / "index.html", "text/html; charset=utf-8", cache=False)
            if p == "/oauth/callback":
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                try:
                    app.drive.finish_auth(q.get("state"), q.get("code"), q.get("error"))
                    who = (app.drive.account or {}).get("email") or "your Google account"
                    html = OAUTH_PAGE % ("#3ccf8e", "Google Drive connected",
                                         f"Erabox can now back up to {who}. You can close this tab and go back to Erabox.")
                except Exception as e:  # noqa: BLE001
                    app.drive.error = str(e)
                    html = OAUTH_PAGE % ("#ff5c5c", "Couldn't connect", f"{e}<br><br>Close this tab and try again in Erabox.")
                return self._send(200, html, "text/html; charset=utf-8", {"Cache-Control": "no-store"})
            if p.startswith("/ui/"):
                f = (UI_DIR / p[4:]).resolve()
                if UI_DIR.resolve() in f.parents and f.is_file():
                    return self._file(f, cache=False)
                return self._send(404, "Not found", "text/plain")
            if p.startswith("/thumb/"):
                t = app.lib.thumb_path(int(p.split("/")[2]))
                return self._file(t, "image/jpeg") if t else self._send(404, "", "text/plain")
            if p.startswith("/face/"):
                t = app.lib.face_crop_path(int(p.split("/")[2].split(".")[0]))
                return self._file(t, "image/jpeg") if t else self._send(404, "", "text/plain")
            if p.startswith("/view/"):
                pid = int(p.split("/")[2])
                path, ext, kind = app.lib.path_of(pid)
                if not path:
                    return self._send(404, "", "text/plain")
                if kind == "video":
                    ctype = "video/mp4" if ext in (".mov", ".mp4", ".m4v") else None
                    return self._file(path, ctype)
                pv = app.lib.preview_path(pid)
                return self._file(pv) if pv else self._send(404, "", "text/plain")
            if p.startswith("/play/"):
                pid = int(p.split("/")[2])
                path, ext, kind = app.lib.path_of(pid)
                pv = app.playback.ready_path(pid, path) if path and kind == "video" else None
                if pv:
                    return self._file(pv, "video/mp4")
                if path and kind == "video" and "live" in u.query:
                    return self._live(pid)
                return self._send(404, "", "text/plain")
            if p.startswith("/api/"):
                return self._api("GET", p[5:], {}, u)
            self._send(404, "Not found", "text/plain")

        def do_POST(self):
            u = urlparse(self.path)
            if not self._allowed(u):
                return self._send(403, "Forbidden", "text/plain")
            try:
                n = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            except (ValueError, json.JSONDecodeError):
                return self._json({"error": "bad json"}, 400)
            p = unquote(u.path)
            if not p.startswith("/api/"):
                return self._send(404, "Not found", "text/plain")
            self._api("POST", p[5:], body, u)

        def _api(self, method, path, body, u):
            query = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                self._json(app.api(method, path, body, query))
            except KeyError as e:
                self._json({"error": f"unknown: {e}"}, 404)
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 400)

    return H


# --------------------------------------------------------------------------- #
INSTANCE_PORT = 47651  # localhost only: lets a second launch bring the first window forward


def claim_single_instance():
    """Returns a listening socket if we're the first Erabox; None if one is already running."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", INSTANCE_PORT))
        s.listen(5)
        return s
    except OSError:
        s.close()
        try:
            with socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2) as c:
                c.sendall(b"show")
        except OSError:
            return "unknown"  # port used by something else: just run normally
        return None


def serve_instance(sock):
    while True:
        try:
            conn, _ = sock.accept()
            conn.close()
            if WINDOW is not None:
                try:
                    WINDOW.restore()
                    WINDOW.show()
                except Exception:
                    pass
        except OSError:
            return


def patch_webview_dll_lookup():
    """Stop pywebview crashing when one of its WebView2Loader.dll folders is missing.

    pywebview's Edge backend adds the win-arm64, win-x64 and win-x86 loader folders to PATH
    and raises FileNotFoundError ("Cannot find win-arm64") if any one of them is missing, even
    though Windows only ever loads the one that matches the process (x64 here, also on ARM PCs,
    where Erabox runs under emulation). On some ARM PCs the arm64 copy is not there, so look the
    folders up ourselves and let a missing one pass.
    """
    try:
        import webview.util as wutil
    except Exception:
        return
    original = getattr(wutil, "interop_dll_path", None)
    if original is None or getattr(original, "_erabox_patched", False):
        return

    def interop_dll_path(dll_name):
        try:
            return original(dll_name)
        except FileNotFoundError:
            if dll_name.startswith("win-"):
                return ""  # an empty PATH entry is harmless
            raise

    interop_dll_path._erabox_patched = True
    wutil.interop_dll_path = interop_dll_path


def main():
    global WINDOW
    ap = argparse.ArgumentParser(description="Erabox gallery")
    ap.add_argument("--browser", action="store_true", help="open in the default browser")
    ap.add_argument("--no-open", action="store_true", help="just print the URL (for testing)")
    ap.add_argument("--minimized", action="store_true", help="start minimized (used when starting with Windows)")
    args = ap.parse_args()

    if not args.no_open:
        inst = claim_single_instance()
        if inst is None:
            return  # the running Erabox was brought to the front
        if inst != "unknown":
            threading.Thread(target=serve_instance, args=(inst,), daemon=True).start()

    migrate_from_photodrop()
    first_run = not settings_file().exists()
    settings = load_settings()
    if not first_run:
        settings.setdefault("save_asked", True)  # people updating from older versions aren't asked again
    settings.setdefault("theme", "dark")
    lib = Library(data_dir())
    lib.faces_enabled = settings.get("people", True)
    def ensure_folder(p):
        if lib.folder_for(os.path.join(p, "x")) is None:
            lib.add_folder(p)

    # The save folder can be on another drive or an external drive. If that drive is unplugged,
    # PhoneServer.save_dir uses Pictures\Erabox until it's back, instead of failing to start.
    phone = PhoneServer(settings.get("save_dir") or str(default_save_dir()),
                        settings.get("token") or secrets.token_urlsafe(6),
                        settings.get("port", LAN_PORT), lambda p: lib.add_file(p, "phone"), ensure_folder)
    phone.save_dir  # creates the folder and adds it to the library if needed
    lib.scan_async()
    lib.watch_folders_async()
    phone.start()
    drive = Drive(lib, data_dir(), settings, lambda: save_settings(settings))
    lib.on_new = drive.on_new
    usb = UsbImport(data_dir(), lambda: phone.save_dir, lambda p: lib.add_file(p, "phone"), safe_name)
    app = AppServer(lib, phone, settings, drive, usb)
    app.start()
    app.persist()
    url = app.url()

    if args.no_open:
        print(url, flush=True)
    elif not args.browser:
        try:
            import webview

            if sys.platform == "win32":
                patch_webview_dll_lookup()
                try:
                    import ctypes

                    ctypes.windll.shcore.SetProcessDpiAwareness(1)
                except Exception:
                    pass
            WINDOW = webview.create_window("Erabox", url, width=1320, height=860, min_size=(900, 600),
                                           background_color="#0f1012", minimized=args.minimized)
            webview.start()
            return
        except ImportError:
            webbrowser.open(url)
        except Exception as e:
            # The built-in window could not start (for example a missing WebView2 file).
            # Erabox still works in the default browser, so open it there instead of crashing.
            print(f"Erabox window failed, opening in browser: {e!r}", file=sys.stderr, flush=True)
            webbrowser.open(url)
    else:
        webbrowser.open(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
