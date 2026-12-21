"""
Google Drive backup for Erabox.

* Sign-in: OAuth 2.0 for desktop apps (system browser + loopback redirect + PKCE).
* Scope: drive.file - Erabox can only see and change files it created itself,
  never the rest of your Drive.
* The sign-in token is stored encrypted with Windows DPAPI (tied to your Windows account).
* Uploads are resumable, go into  My Drive/Erabox/<Year>/<Year-Month>/  and are
  queued in the library database, so an interrupted backup continues after a restart.
"""

import base64
import hashlib
import json
import mimetypes
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

AUTH_URL = os.environ.get("PD_GOOGLE_AUTH_URL", "https://accounts.google.com/o/oauth2/v2/auth")
TOKEN_URL = os.environ.get("PD_GOOGLE_TOKEN_URL", "https://oauth2.googleapis.com/token")
REVOKE_URL = os.environ.get("PD_GOOGLE_REVOKE_URL", "https://oauth2.googleapis.com/revoke")
API = os.environ.get("PD_GOOGLE_API", "https://www.googleapis.com/drive/v3")
UPLOAD_API = os.environ.get("PD_GOOGLE_UPLOAD", "https://www.googleapis.com/upload/drive/v3")
SCOPE = "https://www.googleapis.com/auth/drive.file"
CHUNK = int(os.environ.get("PD_GOOGLE_CHUNK", 8 * 1024 * 1024))  # multiple of 256 KiB
ROOT_NAME = "Erabox"
FOLDER_MIME = "application/vnd.google-apps.folder"
# Erabox's own Desktop-app OAuth client. The release build writes it from a GitHub secret and
# PyInstaller bundles it; local builds without it fall back to "bring your own key" setup.
# (Google treats a desktop client secret as not confidential: PKCE protects the sign-in.)
BUILTIN_CLIENT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "google_client.json"
EXTRA_MIME = {".heic": "image/heic", ".heif": "image/heif", ".mov": "video/quicktime", ".m4v": "video/mp4"}


# --------------------------------------------------------------------------- #
# Token protection (Windows DPAPI; plain on other systems, which are only used for testing)
# --------------------------------------------------------------------------- #
def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    inp = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("Windows could not " + ("encrypt" if protect else "decrypt") + " the Google sign-in")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def protect(data: bytes) -> bytes:
    return b"DPAPI" + _dpapi(data, True) if sys.platform == "win32" else b"PLAIN" + data


def unprotect(blob: bytes) -> bytes:
    if blob.startswith(b"DPAPI"):
        return _dpapi(blob[5:], False)
    if blob.startswith(b"PLAIN"):
        return blob[5:]
    raise ValueError("unknown token format")


class CloudError(Exception):
    def __init__(self, status, message, reason=""):
        super().__init__(message)
        self.status, self.reason = status, reason


class AuthLost(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # Drive uses 308 for "resume incomplete"
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _rfc3339(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))


def _err_info(body: bytes):
    try:
        e = json.loads(body or b"{}").get("error", {})
        if isinstance(e, str):  # OAuth errors are {"error": "invalid_grant", ...}
            return e, json.loads(body).get("error_description", e)
        reasons = [x.get("reason", "") for x in e.get("errors", [])]
        return (reasons[0] if reasons else e.get("status", "")), e.get("message", "")
    except Exception:
        return "", (body or b"")[:200].decode("utf-8", "replace")


class Drive:
    def __init__(self, lib, data_dir, settings, persist):
        self.lib = lib
        self.dir = Path(data_dir)
        self.settings = settings
        self.persist = persist
        self.client_file = self.dir / "google_client.json"
        self.token_file = self.dir / "google_token.bin"
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.refresh_token = None
        self.access = None
        self.access_exp = 0
        self.pending = {}  # oauth state -> (verifier, redirect_uri, created)
        self.account = settings.get("drive_account")
        self.quota = None
        self.root_id = None
        self.current = None
        self.error = None
        self.connecting = False
        self.paused = bool(settings.get("drive_paused", False))
        self.auto = bool(settings.get("drive_auto", True))
        self._load_token()
        threading.Thread(target=self._worker, daemon=True).start()
        if self.refresh_token:
            threading.Thread(target=self._startup, daemon=True).start()

    def _startup(self):
        self._refresh_account()
        self._rename_root()

    def _rename_root(self):
        """Folders made before the rename are called "PhotoDrop" in Drive: rename that folder to "Erabox"."""
        if self.settings.get("drive_root_name") == ROOT_NAME:
            return
        row = self.lib.one("SELECT drive_id FROM cloud_folders WHERE path=''")
        try:
            if row:
                self._json("PATCH", API + f"/files/{row[0]}?fields=id,name", {"name": ROOT_NAME})
            self.settings["drive_root_name"] = ROOT_NAME
            self._save()
        except AuthLost:
            pass
        except CloudError as e:
            if e.status == 404:  # folder deleted in Drive: start a fresh one
                self.lib.x("DELETE FROM cloud_folders")
                self.settings["drive_root_name"] = ROOT_NAME
                self._save()
        except Exception:
            pass

    # ------------------------------------------------------------ settings
    def client(self):
        """The OAuth client: a key the user loaded themselves wins, else the one built into the installer."""
        for f in (self.client_file, BUILTIN_CLIENT):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            c = data.get("installed") or data.get("web") or data
            if c.get("client_id"):
                return c
        return None

    def builtin(self):
        """True when sign-in uses Erabox's own published Google app (no setup needed)."""
        return not self.client_file.exists() and BUILTIN_CLIENT.exists()

    def set_client(self, text: str):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            raise ValueError("That isn't a valid JSON file. Download the OAuth client JSON from Google Cloud Console.")
        c = data.get("installed") or data.get("web") or data
        if not c.get("client_id"):
            raise ValueError("No client_id found. Use the JSON of an OAuth client of type 'Desktop app'.")
        if "web" in data:
            raise ValueError("This is a 'Web application' client. Create an OAuth client of type 'Desktop app' instead.")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.client_file.write_text(json.dumps({"installed": c}, indent=2), encoding="utf-8")
        return {"client_id": c["client_id"]}

    def _save(self):
        self.settings.update(drive_account=self.account, drive_paused=self.paused, drive_auto=self.auto)
        self.persist()

    def _load_token(self):
        try:
            data = json.loads(unprotect(self.token_file.read_bytes()))
            self.refresh_token = data.get("refresh_token")
        except Exception:
            self.refresh_token = None

    def _store_token(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        self.token_file.write_bytes(protect(json.dumps({"refresh_token": self.refresh_token}).encode()))

    @property
    def connected(self):
        return bool(self.refresh_token)

    # --------------------------------------------------------------- oauth
    def begin_auth(self, redirect_uri):
        c = self.client()
        if not c:
            raise ValueError("Set up the Google client file first.")
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(24)
        now = time.time()
        self.pending = {k: v for k, v in self.pending.items() if now - v[2] < 900}
        self.pending[state] = (verifier, redirect_uri, now)
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": c["client_id"], "redirect_uri": redirect_uri, "response_type": "code",
            "scope": SCOPE, "access_type": "offline", "prompt": "consent",
            "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
        })
        self.connecting = True
        self.error = None
        webbrowser.open(url)  # Google requires the real browser, not an embedded window
        return url

    def finish_auth(self, state, code, error):
        self.connecting = False
        pend = self.pending.pop(state or "", None)
        if not pend:
            raise ValueError("This sign-in link is old. Go back to Erabox and click Connect again.")
        if error:
            if error == "access_denied" and self.builtin():
                raise ValueError("The Google sign-in was cancelled. Click Connect Google Drive to try again.")
            if error == "access_denied":
                raise ValueError("Google blocked or cancelled the sign-in. If Google said the app is being tested, "
                                 "add your Gmail under Google Auth Platform > Audience > Test users, then connect again.")
            raise ValueError(f"Google said: {error}")
        verifier, redirect_uri, _ = pend
        c = self.client()
        tok = self._form(TOKEN_URL, {
            "code": code, "client_id": c["client_id"], "client_secret": c.get("client_secret", ""),
            "redirect_uri": redirect_uri, "grant_type": "authorization_code", "code_verifier": verifier,
        })
        if not tok.get("refresh_token"):
            raise ValueError("Google didn't return a long-term sign-in. Remove Erabox at "
                             "myaccount.google.com/permissions and connect again.")
        with self.lock:
            self.refresh_token = tok["refresh_token"]
            self.access = tok.get("access_token")
            self.access_exp = time.time() + int(tok.get("expires_in", 3000))
            self._store_token()
        previous = (self.account or {}).get("email")
        self._refresh_account()
        if previous and self.account and self.account.get("email") != previous:
            # A different Google account: earlier "backed up" marks refer to the old Drive.
            self.lib.x("UPDATE photos SET cloud_state=NULL, cloud_id=NULL, cloud_error=NULL "
                       "WHERE cloud_state IN ('done','error')")
            self.lib.x("DELETE FROM cloud_folders")
        self._rename_root()
        self.error = None
        self._save()
        self.lib.bump()
        self.wake.set()

    def disconnect(self):
        tok = self.refresh_token
        with self.lock:
            self.refresh_token = None
            self.access = None
            self.token_file.unlink(missing_ok=True)
        if tok:
            try:
                self._form(REVOKE_URL, {"token": tok})
            except Exception:
                pass
        self.quota = None
        self.current = None
        self._save()
        self.lib.bump()

    def _form(self, url, fields):
        req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(),
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with _opener.open(req, timeout=30) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            reason, msg = _err_info(e.read())
            if reason == "invalid_grant":
                raise AuthLost(msg)
            raise CloudError(e.code, msg or str(e), reason)

    def _token(self):
        with self.lock:
            if self.access and time.time() < self.access_exp - 60:
                return self.access
            if not self.refresh_token:
                raise AuthLost("Not connected")
            c = self.client() or {}
            try:
                tok = self._form(TOKEN_URL, {
                    "client_id": c.get("client_id", ""), "client_secret": c.get("client_secret", ""),
                    "refresh_token": self.refresh_token, "grant_type": "refresh_token"})
            except AuthLost:
                self.refresh_token = None
                self.token_file.unlink(missing_ok=True)
                self.error = ("Google signed Erabox out (this happens every 7 days while your Google app is in "
                              "Testing). Click Connect Google Drive to continue. Queued uploads will resume.")
                self.lib.bump()
                raise
            self.access = tok["access_token"]
            self.access_exp = time.time() + int(tok.get("expires_in", 3000))
            return self.access

    # ----------------------------------------------------------------- http
    def _req(self, method, url, body=None, json_body=None, headers=None, timeout=120):
        """Returns (status, headers, body). Raises only on network errors or lost sign-in."""
        for attempt in range(2):
            h = dict(headers or {})
            h["Authorization"] = "Bearer " + self._token()
            data = body
            if json_body is not None:
                data = json.dumps(json_body).encode()
                h["Content-Type"] = "application/json; charset=UTF-8"
            req = urllib.request.Request(url, data=data, method=method, headers=h)
            try:
                with _opener.open(req, timeout=timeout) as r:
                    return r.status, r.headers, r.read()
            except urllib.error.HTTPError as e:
                status, hdrs, raw = e.code, e.headers, e.read()
            if status == 401 and attempt == 0:
                with self.lock:
                    self.access = None
                continue
            return status, hdrs, raw
        return status, hdrs, raw

    def _json(self, method, url, json_body=None):
        status, _, raw = self._req(method, url, json_body=json_body, timeout=30)
        if status >= 300:
            reason, msg = _err_info(raw)
            raise CloudError(status, msg or f"HTTP {status}", reason)
        return json.loads(raw or b"{}")

    # ---------------------------------------------------------------- drive
    def _refresh_account(self):
        try:
            a = self._json("GET", API + "/about?fields=" + urllib.parse.quote("user(displayName,emailAddress),storageQuota"))
            self.account = {"email": a.get("user", {}).get("emailAddress"), "name": a.get("user", {}).get("displayName")}
            q = a.get("storageQuota", {})
            self.quota = {k: int(q[k]) for k in ("limit", "usage", "usageInDrive") if q.get(k) is not None}
            self._save()
        except AuthLost:
            pass
        except Exception as e:  # offline etc. - try again later
            self.error = f"Couldn't reach Google Drive: {e}"

    def _folder(self, rel: str) -> str:
        row = self.lib.one("SELECT drive_id FROM cloud_folders WHERE path=?", (rel,))
        if row:
            return row[0]
        if rel:
            parent = self._folder(rel.rsplit("/", 1)[0] if "/" in rel else "")
            name = rel.rsplit("/", 1)[-1]
        else:
            parent, name = "root", ROOT_NAME
        q = f"name = '{name}' and mimeType = '{FOLDER_MIME}' and trashed = false and '{parent}' in parents"
        found = self._json("GET", API + "/files?" + urllib.parse.urlencode(
            {"q": q, "fields": "files(id)", "spaces": "drive", "pageSize": 1})).get("files", [])
        fid = found[0]["id"] if found else self._json(
            "POST", API + "/files?fields=id", {"name": name, "mimeType": FOLDER_MIME, "parents": [parent]})["id"]
        self.lib.x("INSERT OR REPLACE INTO cloud_folders(path, drive_id) VALUES(?,?)", (rel, fid))
        if not rel:
            self.root_id = fid
        return fid

    def _upload(self, pid):
        r = self.lib.one("SELECT path, name, size, taken, mtime, ext FROM photos WHERE id=?", (pid,))
        if not r:
            return None
        path = r["path"]
        if not os.path.exists(path):
            raise CloudError(0, "File no longer exists on this PC")
        size = os.path.getsize(path)
        lt = time.localtime(r["taken"] or r["mtime"])
        rel = f"{lt.tm_year}/{lt.tm_year}-{lt.tm_mon:02d}"
        mime = EXTRA_MIME.get(r["ext"]) or mimetypes.guess_type(r["name"])[0] or "application/octet-stream"
        meta = {"name": r["name"], "parents": [self._folder(rel)], "modifiedTime": _rfc3339(r["taken"] or r["mtime"])}
        status, hdrs, raw = self._req(
            "POST", UPLOAD_API + "/files?uploadType=resumable&fields=id", json_body=meta,
            headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)}, timeout=60)
        if status == 404:  # the folder was deleted in Drive: forget cached folders and retry once
            self.lib.x("DELETE FROM cloud_folders")
            meta["parents"] = [self._folder(rel)]
            status, hdrs, raw = self._req(
                "POST", UPLOAD_API + "/files?uploadType=resumable&fields=id", json_body=meta,
                headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)}, timeout=60)
        if status >= 300:
            reason, msg = _err_info(raw)
            raise CloudError(status, msg or f"HTTP {status}", reason)
        session = hdrs.get("Location")
        if not session:
            raise CloudError(status, "Google Drive didn't start the upload")
        self.current = {"id": pid, "name": r["name"], "sent": 0, "total": size}
        sent, failures = 0, 0
        with open(path, "rb") as f:
            while True:
                if self.paused or not self.refresh_token:
                    raise CloudError(0, "paused", "paused")
                f.seek(sent)
                chunk = f.read(CHUNK)
                if chunk:
                    rng = f"bytes {sent}-{sent + len(chunk) - 1}/{size}"
                else:
                    rng = f"bytes */{size}"
                try:
                    status, hdrs, raw = self._req("PUT", session, body=chunk,
                                                  headers={"Content-Range": rng, "Content-Type": mime})
                except (urllib.error.URLError, OSError, TimeoutError):
                    status, hdrs, raw = 0, {}, b""
                if status in (200, 201):
                    self.current["sent"] = size
                    return json.loads(raw)["id"]
                if status == 308:
                    got = hdrs.get("Range")
                    sent = int(got.rsplit("-", 1)[1]) + 1 if got else 0
                    self.current["sent"] = sent
                    failures = 0
                    continue
                if status in (0, 500, 502, 503, 504, 429):
                    failures += 1
                    if failures > 6:
                        raise CloudError(status, "Upload keeps failing (network or Google busy). Will retry later.",
                                         "retryLater")
                    time.sleep(min(60, 2 ** failures))
                    # ask Google how much it already has, then continue from there
                    try:
                        st, h2, _ = self._req("PUT", session, body=b"", headers={"Content-Range": f"bytes */{size}"})
                        if st in (200, 201):
                            return json.loads(_)["id"]
                        if st == 308:
                            g = h2.get("Range")
                            sent = int(g.rsplit("-", 1)[1]) + 1 if g else 0
                        elif st == 404:
                            raise CloudError(404, "Upload session expired", "retryLater")
                    except (urllib.error.URLError, OSError, TimeoutError):
                        pass
                    continue
                reason, msg = _err_info(raw)
                raise CloudError(status, msg or f"HTTP {status}", reason)

    # --------------------------------------------------------------- queue
    def queue(self, ids):
        ids = [int(i) for i in ids]
        with self.lib.lock:
            self.lib.db.executemany(
                "UPDATE photos SET cloud_state='queued', cloud_error=NULL "
                "WHERE id=? AND (cloud_state IS NULL OR cloud_state != 'done')", [(i,) for i in ids])
        self.lib.bump()
        self.wake.set()
        return {"queued": self.lib.one("SELECT COUNT(*) FROM photos WHERE cloud_state='queued'")[0]}

    def queue_all(self):
        self.lib.x("UPDATE photos SET cloud_state='queued', cloud_error=NULL "
                   "WHERE cloud_state IS NULL OR cloud_state='error'")
        self.lib.bump()
        self.wake.set()

    def retry_failed(self):
        self.lib.x("UPDATE photos SET cloud_state='queued', cloud_error=NULL WHERE cloud_state='error'")
        self.lib.bump()
        self.wake.set()

    def cancel_queue(self):
        self.lib.x("UPDATE photos SET cloud_state=NULL WHERE cloud_state='queued'")
        self.lib.bump()

    def set_paused(self, value):
        self.paused = bool(value)
        if not value:
            self.error = None
        self._save()
        self.wake.set()

    def set_auto(self, value):
        self.auto = bool(value)
        self._save()

    def on_new(self, pid, source):
        if source == "phone" and self.auto and self.connected:
            self.queue([pid])

    def _worker(self):
        done_since_quota = 0
        while True:
            self.wake.wait(10)
            self.wake.clear()
            while self.connected and not self.paused:
                # Skip files on a drive that isn't plugged in; they upload once it's back.
                off = [f["id"] for f in self.lib.folders() if not f["online"]]
                row = self.lib.one("SELECT id FROM photos WHERE cloud_state='queued' AND folder_id NOT IN (%s) "
                                   "ORDER BY taken DESC LIMIT 1" % ",".join("?" * len(off)), off)
                if not row:
                    break
                pid = row[0]
                try:
                    fid = self._upload(pid)
                    self.lib.x("UPDATE photos SET cloud_state='done', cloud_id=?, cloud_error=NULL WHERE id=?",
                               (fid, pid))
                    self.error = None
                    done_since_quota += 1
                    if done_since_quota >= 25:
                        done_since_quota = 0
                        self._refresh_account()
                except AuthLost:
                    break
                except CloudError as e:
                    if e.reason == "paused":
                        break
                    if e.reason == "storageQuotaExceeded":
                        self.paused = True
                        self.error = "Your Google Drive is full. Free up space or upgrade storage, then resume."
                        self._save()
                        break
                    if e.reason in ("userRateLimitExceeded", "rateLimitExceeded", "retryLater") or e.status in (429, 0):
                        self.error = str(e)
                        self.current = None
                        self.lib.bump()
                        time.sleep(30)
                        continue
                    self.lib.x("UPDATE photos SET cloud_state='error', cloud_error=? WHERE id=?", (str(e)[:300], pid))
                    self.error = f"Some files failed: {e}"
                except Exception as e:  # noqa: BLE001 - network down etc.
                    self.error = f"Couldn't reach Google Drive ({e}). Retrying soon."
                    self.current = None
                    self.lib.bump()
                    time.sleep(30)
                    continue
                finally:
                    self.lib.bump()
                self.current = None
            if self.connected and not self.paused:
                self._refresh_account() if done_since_quota else None
                done_since_quota = 0

    # --------------------------------------------------------------- status
    def status(self):
        c = self.client()
        cur = dict(self.current) if self.current else None
        root = self.root_id
        if not root:
            row = self.lib.one("SELECT drive_id FROM cloud_folders WHERE path=''")
            root = row[0] if row else None
        folder_ids = {r["path"]: r["drive_id"] for r in self.lib.q("SELECT path, drive_id FROM cloud_folders")}
        months = self.lib.q(
            "SELECT strftime('%Y', COALESCE(taken, mtime), 'unixepoch', 'localtime') AS y, "
            "strftime('%Y-%m', COALESCE(taken, mtime), 'unixepoch', 'localtime') AS ym, COUNT(*) AS n "
            "FROM photos WHERE cloud_state='done' GROUP BY ym ORDER BY ym DESC")
        tree = []
        for m in months:
            if not tree or tree[-1]["year"] != m["y"]:
                fid = folder_ids.get(m["y"])
                tree.append({"year": m["y"], "count": 0, "months": [],
                             "url": f"https://drive.google.com/drive/folders/{fid}" if fid else None})
            fid = folder_ids.get(f"{m['y']}/{m['ym']}")
            tree[-1]["count"] += m["n"]
            tree[-1]["months"].append({"name": m["ym"], "count": m["n"],
                                       "url": f"https://drive.google.com/drive/folders/{fid}" if fid else None})
        return {
            "tree": tree,
            "configured": bool(c), "builtin": self.builtin(), "client_id": (c or {}).get("client_id", "")[:12] + "…" if c else None,
            "connected": self.connected, "connecting": self.connecting, "account": self.account if self.connected else None,
            "quota": self.quota if self.connected else None, "paused": self.paused, "auto": self.auto,
            "error": self.error, "current": cur,
            "folder_url": f"https://drive.google.com/drive/folders/{root}" if root else "https://drive.google.com/drive/my-drive",
        }
