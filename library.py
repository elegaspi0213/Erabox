"""
Erabox library engine: indexes photo folders into SQLite, makes cached
thumbnails, reads EXIF dates, finds duplicates, manages albums, and can sort
files into Year/Month folders. Deletes always go to the Recycle Bin.
"""

import calendar
import io
import os
import re
import shutil
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from PIL import Image, ImageOps

from people import PeopleMixin

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:  # HEIC files will still be listed, just without thumbnails
    pillow_heif = None

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}
VIDEO_EXT = {".mov", ".mp4", ".m4v", ".3gp", ".avi", ".mkv", ".webm"}
BROWSER_IMAGE = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
THUMB_SHORT = 360     # thumbnail short side (px)
THUMB_LONG_MAX = 1080
PREVIEW_MAX = 2560    # viewer size for formats the window can't show (HEIC, TIFF)
SIMILAR_BITS = 6      # dhash distance counted as "near-duplicate"
RECENT_DAYS = 30
MASK64 = (1 << 64) - 1

_NAME_DATE = re.compile(
    r"(?<!\d)(20\d{2}|19\d{2})[-_.]?(\d{2})[-_.]?(\d{2})(?:[-_ T.]?(\d{2})[-_.:]?(\d{2})[-_.:]?(\d{2}))?(?!\d)"
)
_COPY_NAME = re.compile(r" \(\d+\)\.\w+$|[-_ ]copy\b|_small\b", re.I)
_SHOT_NAME = re.compile(r"screen ?shot|screenshot|screen_recording|scrnli", re.I)


def _popcount(x: int) -> int:
    return bin(x).count("1")


def _to_signed(v: int) -> int:
    return v - (1 << 64) if v >= (1 << 63) else v


def parse_exif_date(v):
    if not v:
        return None
    if isinstance(v, bytes):
        v = v.decode("ascii", "ignore")
    v = str(v).strip("\x00 ").strip()
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M", "%Y:%m:%d"):
        try:
            t = time.mktime(time.strptime(v[: len(time.strftime(fmt, time.localtime(0)))], fmt))
            if t > 0:
                return t
        except (ValueError, OverflowError):
            continue
    return None


def date_from_name(name: str):
    m = _NAME_DATE.search(name)
    if not m:
        return None
    y, mo, d, hh, mm, ss = m.groups()
    try:
        y, mo, d = int(y), int(mo), int(d)
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            return None
        hh, mm, ss = int(hh or 12), int(mm or 0), int(ss or 0)
        if hh > 23 or mm > 59 or ss > 59:
            hh, mm, ss = 12, 0, 0
        return time.mktime((y, mo, d, hh, mm, ss, 0, 0, -1))
    except (ValueError, OverflowError):
        return None


def _mount_point(path):
    p = os.path.abspath(path)
    while not os.path.ismount(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def drive_present(path) -> bool:
    """True when the drive holding path is connected (the folder itself may be missing)."""
    p = os.path.abspath(str(path))
    drive = os.path.splitdrive(p)[0]
    if drive:
        return os.path.isdir(drive + os.sep)
    while not os.path.exists(p):  # no drive letters (Linux, tests): nearest existing parent
        parent = os.path.dirname(p)
        if parent == p:
            return False
        p = parent
    return True


def _key(path) -> str:
    """A path in the form used to compare folders: same case rules as the system, no end slash."""
    return os.path.normcase(str(path)).rstrip("\\/")


def _owner(path, roots: dict, skips: set):
    """Id of the innermost library folder holding path, or None when there is none or when the
    person chose not to read a subfolder on the way to it. roots: {_key(folder): id}."""
    d = os.path.dirname(os.path.normcase(str(path)))
    while True:
        k = d.rstrip("\\/")
        if k in roots:
            return roots[k]
        if k in skips:
            return None
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def _readable_dir(name: str) -> bool:
    return not name.startswith((".", "$")) and name != "System Volume Information"


# Folders that phones, cameras and Erabox make by themselves: 2024, 2024-05, 2024-05-31, 202405__,
# 202509_a, DCIM, 100APPLE. Any other name was chosen by a person, so sorting leaves it alone.
_AUTO_DIR = re.compile(r"(?:19|20)\d\d(?:[-_ ]?\d\d(?:[-_ ]?\d\d)?)?|(?:19|20)\d{4}_[_a-z]*|DCIM|[1-9]\d\d[A-Z0-9_]{5}")


def unique_path(folder: Path, name: str) -> Path:
    p = Path(folder) / name
    stem, suffix = p.stem, p.suffix
    i = 1
    while p.exists():
        p = Path(folder) / f"{stem} ({i}){suffix}"
        i += 1
    return p


_POP8 = None


def _near_pairs(h: dict):
    """Pairs of photo ids whose dhashes differ in at most SIMILAR_BITS bits.

    Two 64-bit hashes that differ in at most 6 bits still agree on at least 2 of their 8 bytes,
    so every such pair shares one of the 28 byte-pair keys. Sorting by each key puts the
    candidates next to each other; numpy then checks them all at once. This grows about
    linearly with the library, where comparing within single-byte buckets grew with its square."""
    global _POP8
    import numpy as np
    if _POP8 is None:
        _POP8 = np.array([bin(i).count("1") for i in range(256)], np.uint8)
    ids = np.fromiter(h.keys(), np.int64, len(h))
    hs = np.fromiter(h.values(), np.uint64, len(h))
    if len(ids) < 2:
        return []
    bits = _POP8[hs.view(np.uint8)].reshape(-1, 8).sum(1)
    keep = (bits >= 6) & (bits <= 58)  # near-blank images: too generic to compare
    ids, hs = ids[keep], hs[keep]
    by = [((hs >> np.uint64(8 * b)) & np.uint64(0xFF)).astype(np.int64) for b in range(8)]
    cand = []
    for i in range(8):
        for j in range(i + 1, 8):
            key = (by[i] << 8) | by[j]
            order = np.argsort(key, kind="stable")
            k = key[order]
            # size of each run of equal keys; skip huge runs (one key shared by >800 photos)
            starts = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
            runs = np.diff(np.r_[starts, len(k)])
            big = np.repeat(runs > 800, runs)
            for d in range(1, int(min(runs.max(), 801))):
                same = (k[d:] == k[:-d]) & ~big[d:]
                if not same.any():
                    break
                a, b = order[:-d][same], order[d:][same]
                cand.append(np.stack([np.minimum(a, b), np.maximum(a, b)], 1))
    if not cand:
        return []
    pairs = np.concatenate(cand)
    x = hs[pairs[:, 0]] ^ hs[pairs[:, 1]]
    pairs = pairs[_POP8[x.view(np.uint8)].reshape(-1, 8).sum(1) <= SIMILAR_BITS]
    code = np.unique(pairs[:, 0] * len(ids) + pairs[:, 1])  # a pair can share several keys
    return list(zip(ids[code // len(ids)].tolist(), ids[code % len(ids)].tolist()))


class Library(PeopleMixin):
    def __init__(self, data_dir):
        self.dir = Path(data_dir)
        self.thumbs = self.dir / "thumbs"
        self.previews = self.dir / "previews"
        for d in (self.dir, self.thumbs, self.previews):
            d.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(self.dir / "library.db"), check_same_thread=False,
                                  isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self._schema()
        workers = max(2, min(6, (os.cpu_count() or 4) - 1))
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self.version = 1
        self.progress = {"done": 0, "total": 0}
        self._scan_lock = threading.Lock()
        self._rescan = False
        self.on_new = None  # callback(photo_id, source) for newly indexed files
        self._vthumb_running = False
        self._vthumb_failed = set()
        self._cache_size = (0, 0)
        self._dupes = None
        self.move_progress = {}

    # ------------------------------------------------------------------ db
    def _schema(self):
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS folders(
                id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL);
            CREATE TABLE IF NOT EXISTS photos(
                id INTEGER PRIMARY KEY,
                path TEXT UNIQUE NOT NULL,
                folder_id INTEGER REFERENCES folders(id) ON DELETE CASCADE,
                name TEXT, ext TEXT, kind TEXT, size INTEGER, mtime REAL,
                taken REAL, width INTEGER, height INTEGER, make TEXT, model TEXT,
                shot INTEGER DEFAULT 0, dhash INTEGER, fav INTEGER DEFAULT 0,
                thumb INTEGER DEFAULT 0, added REAL, source TEXT);
            CREATE INDEX IF NOT EXISTS ix_photos_taken ON photos(taken);
            CREATE INDEX IF NOT EXISTS ix_photos_folder ON photos(folder_id);
            CREATE TABLE IF NOT EXISTS albums(
                id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, created REAL);
            CREATE TABLE IF NOT EXISTS album_photos(
                album_id INTEGER REFERENCES albums(id) ON DELETE CASCADE,
                photo_id INTEGER REFERENCES photos(id) ON DELETE CASCADE,
                added REAL, PRIMARY KEY(album_id, photo_id));
            CREATE TABLE IF NOT EXISTS skip_folders(path TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS sort_undo(
                id INTEGER PRIMARY KEY, src TEXT NOT NULL, dst TEXT NOT NULL, at REAL);
            CREATE TABLE IF NOT EXISTS cloud_folders(path TEXT PRIMARY KEY, drive_id TEXT);
            """
        )
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(photos)")}
        for col in ("cloud_id", "cloud_state", "cloud_error"):  # Google Drive backup
            if col not in cols:
                self.db.execute(f"ALTER TABLE photos ADD COLUMN {col} TEXT")
        self._people_schema()

    def q(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def one(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args).fetchone()

    def x(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args)

    def bump(self):
        self.version += 1

    # ------------------------------------------------------------- folders
    def add_folder(self, path, skip=None) -> dict:
        """skip: subfolders not to read (None keeps what was chosen before)."""
        p = os.path.normpath(os.path.abspath(str(path)))
        if not os.path.isdir(p):
            raise ValueError(f"Folder not found: {p}")
        roots, _ = self._roots()
        fid = roots.get(_key(p))
        if fid is None:
            fid = self.x("INSERT INTO folders(path) VALUES(?)", (p,)).lastrowid
            self._unskip(lambda k: k == _key(p))
        if skip is not None:
            self.choose_subfolders(fid, skip, dry_run=False)  # also scans
        else:
            self._reassign()
            self.bump()
            self.scan_async()
        return {"path": p, "id": fid}

    def remove_folder(self, fid: int):
        path = self.open_folder_path(fid)
        ids = [r[0] for r in self.q("SELECT id FROM photos WHERE folder_id=?", (fid,))]
        self.x("DELETE FROM folders WHERE id=?", (fid,))
        self._drop_cache(ids)
        roots, skips = self._roots()
        if path and _owner(path, roots, skips) is not None:
            # It's inside another library folder: without this the next scan would bring it back.
            self.x("INSERT OR IGNORE INTO skip_folders(path) VALUES(?)", (path,))
        self._unskip(lambda k: _owner(k, roots, set()) is None)  # choices nothing uses anymore
        self.bump()

    # ---------------------------------------------------- which subfolders to read
    def _roots(self):
        """({_key(path): id} of library folders, {_key(path)} of subfolders not to read)."""
        return ({_key(r["path"]): r["id"] for r in self.q("SELECT id, path FROM folders")},
                {_key(r["path"]) for r in self.q("SELECT path FROM skip_folders")})

    def _unskip(self, test):
        for r in self.q("SELECT path FROM skip_folders"):
            if test(_key(r["path"])):
                self.x("DELETE FROM skip_folders WHERE path=?", (r["path"],))

    def _reassign(self):
        """Gives each photo to its innermost library folder. Needed when a folder is added from
        inside one that was already there: its photos are known, so a scan alone skips them."""
        roots, skips = self._roots()
        moves = []
        for r in self.q("SELECT id, path, folder_id FROM photos"):
            fid = _owner(r["path"], roots, skips)
            if fid is not None and fid != r["folder_id"]:
                moves.append((fid, r["id"]))
        if moves:
            with self.lock:
                self.db.executemany("UPDATE photos SET folder_id=? WHERE id=?", moves)

    def subfolders(self, root, path=None) -> dict:
        """The folders directly inside path, for the checklist. root doesn't have to be in the
        library yet. skips: every subfolder of root that is not read now."""
        root = os.path.normpath(os.path.abspath(str(root)))
        path = os.path.normpath(os.path.abspath(str(path or root)))
        if not os.path.isdir(path):
            raise ValueError(f"{path} isn't connected or no longer exists.")
        roots, _ = self._roots()
        counts = {}
        fid = roots.get(_key(root))
        base = _key(path) + os.sep
        if fid is not None:
            for r in self.q("SELECT path FROM photos"):
                k = os.path.normcase(r["path"])
                if k.startswith(base) and os.sep in k[len(base):]:
                    top = k[len(base):].split(os.sep, 1)[0]
                    counts[top] = counts.get(top, 0) + 1

        def dirs(p):
            try:
                with os.scandir(p) as it:
                    return [e for e in it if _readable_dir(e.name) and e.is_dir(follow_symlinks=False)]
            except OSError:
                return []
        out = [{"path": e.path, "name": e.name, "more": bool(dirs(e.path)),
                "own": _key(e.path) in roots,  # in the sidebar by itself
                "count": counts.get(os.path.normcase(e.name), 0)} for e in dirs(path)]
        out.sort(key=lambda d: d["name"].lower())
        others = {k: v for k, v in roots.items() if k != _key(root)}
        inside = {**others, _key(root): 0}
        skips = [r["path"] for r in self.q("SELECT path FROM skip_folders")
                 if _owner(r["path"], inside, set()) == 0]
        return {"path": path, "root": root, "id": fid, "folders": out, "skips": skips}

    def choose_subfolders(self, fid: int, skip, dry_run=True) -> dict:
        """Reads everything in a library folder except the subfolders in skip. No file is touched;
        Erabox only forgets the photos in them. dry_run tells how many that would be."""
        root = self.open_folder_path(fid)
        if not root:
            raise ValueError("That folder isn't in Erabox anymore.")
        roots, old = self._roots()
        want = {}
        for s in skip:
            s = os.path.normpath(os.path.abspath(str(s)))
            if _owner(s, roots, set()) == fid:
                want[_key(s)] = s
        # Choices made for another library folder inside this one stay as they are.
        new = {k for k in old if _owner(k, roots, set()) != fid} | set(want)
        drop = [r["id"] for r in self.q("SELECT id, path FROM photos") if _owner(r["path"], roots, new) is None
                and _owner(r["path"], roots, set()) == fid]
        marked = 0
        if drop:
            keep = {r[0] for r in self.q("SELECT id FROM photos WHERE fav=1 "
                                         "UNION SELECT photo_id FROM album_photos")}
            marked = sum(i in keep for i in drop)
        if dry_run:
            return {"hide": len(drop), "marked": marked}
        self._unskip(lambda k: k not in new)
        for s in want.values():
            self.x("INSERT OR IGNORE INTO skip_folders(path) VALUES(?)", (s,))
        self._reassign()
        if drop:
            self._delete_rows(drop)
        self.bump()
        self.scan_async()
        return {"hide": len(drop), "marked": marked}

    def _repath(self, src, target):
        """After a library folder moved: its unread subfolders and the last sort moved with it."""
        base = _key(src) + os.sep
        n = len(src.rstrip("\\/"))
        with self.lock:
            for table, col in (("skip_folders", "path"), ("sort_undo", "src"), ("sort_undo", "dst")):
                for r in self.db.execute(f"SELECT rowid AS i, {col} AS p FROM {table}").fetchall():
                    if os.path.normcase(r["p"]).startswith(base):
                        self.db.execute(f"UPDATE OR REPLACE {table} SET {col}=? WHERE rowid=?",
                                        (target.rstrip("\\/") + r["p"][n:], r["i"]))

    def open_folder_path(self, fid):
        r = self.one("SELECT path FROM folders WHERE id=?", (fid,))
        return r["path"] if r else None

    def move_folder_async(self, fid: int, dest_parent: str) -> dict:
        """Moves a library folder (and everything in it) into dest_parent, e.g. onto an external
        drive. Albums, favorites, people and backup state stay, because the photos keep their ids.
        Checks everything first and raises ValueError with a plain message; then moves in the background."""
        r = self.one("SELECT path FROM folders WHERE id=?", (fid,))
        if not r:
            raise ValueError("That folder isn't in Erabox anymore.")
        src = os.path.normpath(r["path"])
        if not os.path.isdir(src):
            raise ValueError(f"{src} isn't connected or no longer exists.")
        name = os.path.basename(src)
        if not name:
            raise ValueError(f"{src} is a whole drive. Pick a folder on it instead.")
        dest_parent = os.path.normpath(os.path.abspath(dest_parent))
        if not os.path.isdir(dest_parent):
            raise ValueError(f"{dest_parent} isn't connected or doesn't exist.")
        target = os.path.join(dest_parent, name)
        nc = os.path.normcase
        if nc(target) == nc(src):
            raise ValueError("The folder is already there.")
        if nc(dest_parent + os.sep).startswith(nc(src + os.sep)):
            raise ValueError("You can't move a folder into itself.")
        if os.path.exists(target):
            raise ValueError(f"{target} already exists. Pick another place, or rename one of them first.")
        for o in self.q("SELECT path FROM folders WHERE id!=?", (fid,)):
            op = nc(os.path.normpath(o["path"])) + os.sep
            if op.startswith(nc(src) + os.sep) or (nc(src) + os.sep).startswith(op):
                raise ValueError("This folder is inside another Erabox folder (or holds one). "
                                 "Move the outer folder instead.")
        if self.move_progress.get("running"):
            raise ValueError("Erabox is already moving a folder. Wait for it to finish.")
        same_drive = False
        try:
            same_drive = os.stat(src).st_dev == os.stat(dest_parent).st_dev
        except OSError:
            pass
        files = []
        for dp, dn, fn in os.walk(src):
            for f in fn:
                p = os.path.join(dp, f)
                try:
                    files.append((p, os.path.getsize(p)))
                except OSError:
                    pass
        total = sum(sz for _, sz in files)
        if not same_drive:
            free = shutil.disk_usage(dest_parent).free
            if total > free - 200 * 1024 * 1024:
                raise ValueError(f"Not enough free space there: the folder needs {total / 1e9:.1f} GB "
                                 f"and only {free / 1e9:.1f} GB is free.")
        self.move_progress = {"running": True, "fid": fid, "src": src, "target": target,
                              "done": 0, "total": len(files), "bytes": 0, "total_bytes": total,
                              "errors": [], "finished": False}
        threading.Thread(target=self._move_folder, args=(fid, src, target, files, same_drive),
                         daemon=True, name="move-folder").start()
        return {"target": target, "files": len(files), "bytes": total}

    def _set_paths(self, fid, old_root, new_root, only=None):
        """Points photos at their new place after a move. only: the one old path that moved."""
        rows = self.q("SELECT id, path FROM photos WHERE folder_id=?", (fid,)) if only is None else \
            self.q("SELECT id, path FROM photos WHERE path=?", (only,))
        with self.lock:
            for row in rows:
                rel = os.path.relpath(row["path"], old_root)
                self.db.execute("UPDATE photos SET path=? WHERE id=?", (os.path.join(new_root, rel), row["id"]))

    def _move_folder(self, fid, src, target, files, same_drive):
        try:
            self._move_folder_locked(fid, src, target, files, same_drive)
        finally:
            self.scan_async()  # after the lock is released, so the scan really runs

    def _move_folder_locked(self, fid, src, target, files, same_drive):
        mp = self.move_progress
        with self._scan_lock:  # no scan while files are half moved, or it would see them twice
            try:
                if same_drive:
                    try:
                        os.rename(src, target)  # same drive: instant, nothing is copied
                        with self.lock:
                            self.db.execute("UPDATE folders SET path=? WHERE id=?", (target, fid))
                        self._set_paths(fid, src, target)
                        self._repath(src, target)
                        mp["done"], mp["bytes"] = mp["total"], mp["total_bytes"]
                        return
                    except OSError:
                        pass  # e.g. a file is open: copy file by file below instead
                os.makedirs(target, exist_ok=True)
                with self.lock:
                    self.db.execute("UPDATE folders SET path=? WHERE id=?", (target, fid))
                self._repath(src, target)
                for path, size in files:
                    dst = os.path.join(target, os.path.relpath(path, src))
                    try:
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        shutil.copy2(path, dst)
                        if os.path.getsize(dst) != size:
                            raise OSError("the copy came out a different size")
                        self._set_paths(fid, src, target, only=path)
                        os.remove(path)  # only once the copy is checked
                    except OSError as e:
                        mp["errors"].append(f"{os.path.basename(path)}: {e.strerror or e}")
                    mp["done"] += 1
                    mp["bytes"] += size
                    if mp["done"] % 25 == 0:
                        self.bump()
                for dp, dn, fn in os.walk(src, topdown=False):  # remove folders left empty
                    try:
                        os.rmdir(dp)
                    except OSError:
                        pass
                if os.path.isdir(src):
                    # Some files couldn't move: keep showing the old folder too.
                    self.x("INSERT OR IGNORE INTO folders(path) VALUES(?)", (src,))
                    with self.lock:
                        nid = self.db.execute("SELECT id FROM folders WHERE path=?", (src,)).fetchone()[0]
                        self.db.execute("UPDATE photos SET folder_id=? WHERE folder_id=? AND path LIKE ?",
                                        (nid, fid, src.rstrip("\\/") + os.sep + "%"))
            except Exception as e:  # noqa: BLE001
                mp["errors"].append(str(e))
            finally:
                mp["running"], mp["finished"] = False, True
                self.bump()

    def folders(self):
        rows = self.q(
            "SELECT f.id, f.path, COUNT(p.id) AS n FROM folders f "
            "LEFT JOIN photos p ON p.folder_id=f.id GROUP BY f.id ORDER BY f.path")
        return [{"id": r["id"], "path": r["path"], "name": os.path.basename(r["path"]) or r["path"],
                 "count": r["n"], "online": os.path.isdir(r["path"]),
                 "drive": drive_present(r["path"])} for r in rows]

    def watch_folders_async(self, interval=4.0):
        """Notices drives coming and going (an external drive plugged in or pulled out):
        refreshes the window and rescans a folder as soon as it is back."""
        def run():
            last = {}
            while True:
                try:
                    now = {r["id"]: os.path.isdir(r["path"]) for r in self.q("SELECT id, path FROM folders")}
                    back = [i for i, ok in now.items() if ok and last.get(i) is False]
                    if any(last.get(i, ok) != ok for i, ok in now.items()):
                        self.bump()
                    if back:
                        self.scan_async()
                    last = now
                except Exception:
                    pass
                time.sleep(interval)
        threading.Thread(target=run, daemon=True, name="drive-watch").start()

    def folder_for(self, path):
        return _owner(os.path.abspath(path), *self._roots())

    # ---------------------------------------------------------------- scan
    def scan_async(self):
        threading.Thread(target=self.scan, daemon=True).start()

    def scan(self):
        if not self._scan_lock.acquire(blocking=False):
            self._rescan = True
            return
        try:
            while True:
                self._rescan = False
                self._scan_once()
                if not self._rescan:
                    break
        finally:
            self._scan_lock.release()

    def _scan_once(self):
        known = {r["path"]: (r["id"], r["size"], r["mtime"], r["folder_id"])
                 for r in self.q("SELECT id, path, size, mtime, folder_id FROM photos")}
        seen, todo = set(), []
        folders = self.q("SELECT id, path FROM folders")
        roots, skips = self._roots()
        stop = skips | set(roots)  # a library folder inside another one is read on its own turn
        moved = []
        for f in folders:
            root = f["path"]
            if not os.path.isdir(root):
                continue  # e.g. an external drive that isn't plugged in: keep its photos as they are
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames
                               if _readable_dir(d) and _key(os.path.join(dirpath, d)) not in stop]
                for fn in filenames:
                    if fn.startswith("."):
                        continue
                    ext = os.path.splitext(fn)[1].lower()
                    if ext not in IMAGE_EXT and ext not in VIDEO_EXT:
                        continue
                    p = os.path.join(dirpath, fn)
                    try:
                        st = os.stat(p)
                    except OSError:
                        continue
                    seen.add(p)
                    k = known.get(p)
                    if k and k[3] != f["id"]:
                        moved.append((f["id"], k[0]))
                    if k and k[1] == st.st_size and abs((k[2] or 0) - st.st_mtime) < 1:
                        continue
                    todo.append((p, st))
        # Only forget files whose folder is still there now. A drive unplugged before or during
        # the scan makes its files look deleted, and forgetting them would lose their albums,
        # favorites, faces and backup state.
        if moved:
            with self.lock:
                self.db.executemany("UPDATE photos SET folder_id=? WHERE id=? "
                                    "AND EXISTS(SELECT 1 FROM folders WHERE id=?)",
                                    [(a, b, a) for a, b in moved])
        online = {f["id"] for f in folders if os.path.isdir(f["path"])}
        gone = [v[0] for p, v in known.items()
                if p not in seen and v[3] in online and not os.path.exists(p)]
        if gone:
            self._delete_rows(gone)
        self.progress = {"done": 0, "total": len(todo)}
        futures = [self.pool.submit(self._index_file, p, st, "scan") for p, st in todo]
        for fu in futures:
            try:
                fu.result()
            except Exception:
                pass
        self.progress = {"done": 0, "total": 0}
        self.bump()
        self.video_thumbs_async()
        self.faces_async()

    # --------------------------------------------------------- video thumbnails
    def video_thumbs_async(self):
        """Makes thumbnails for videos that have none, one at a time in the background
        (a frame read with the bundled ffmpeg, see video.py), so scans stay fast."""
        with self.lock:
            if self._vthumb_running:
                self._vthumb_again = True
                return
            self._vthumb_running = True
            self._vthumb_again = False
        threading.Thread(target=self._video_thumbs, daemon=True).start()

    def _video_thumbs(self):
        try:
            from video import video_frame
            while True:
                rows = self.q("SELECT id, path FROM photos WHERE kind='video' AND thumb=0 ORDER BY taken DESC")
                rows = [r for r in rows if r["id"] not in self._vthumb_failed]
                for n, r in enumerate(rows, 1):
                    if not os.path.exists(r["path"]):
                        continue  # its drive isn't plugged in: try again after the next scan
                    im = video_frame(r["path"], THUMB_SHORT)
                    if im is None:
                        self._vthumb_failed.add(r["id"])
                        continue
                    im = im.convert("RGB")
                    s = min(1.0, THUMB_LONG_MAX / max(im.size))
                    if s < 1:
                        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, "JPEG", quality=82)
                    (self.thumbs / f"{r['id']}.jpg").write_bytes(buf.getvalue())
                    with self.lock:
                        self.db.execute("UPDATE photos SET thumb=1 WHERE id=?", (r["id"],))
                    if n % 6 == 0 or n == len(rows):
                        self.bump()
                with self.lock:
                    if not self._vthumb_again:
                        self._vthumb_running = False
                        return
                    self._vthumb_again = False
        except Exception:
            with self.lock:
                self._vthumb_running = False

    def add_file(self, path, source="phone"):
        """Index a single new file (e.g. just received from a phone)."""
        try:
            st = os.stat(path)
        except OSError:
            return
        self.pool.submit(self._index_file, path, st, source)

    def _index_file(self, path, st, source):
        try:
            meta = self._read(path, st)
            fid = self.folder_for(path)
            if fid is None:
                return
            new = False
            with self.lock:
                row = self.db.execute("SELECT id FROM photos WHERE path=?", (path,)).fetchone()
                cols = ("name", "ext", "kind", "size", "mtime", "taken", "width", "height",
                        "make", "model", "shot", "dhash", "thumb")
                vals = [meta[c] for c in cols]
                if row:
                    pid = row[0]
                    self.db.execute(
                        "UPDATE photos SET folder_id=?, " + ", ".join(f"{c}=?" for c in cols)
                        + " WHERE id=?", [fid, *vals, pid])
                else:
                    cur = self.db.execute(
                        "INSERT INTO photos(path, folder_id, added, source, " + ", ".join(cols)
                        + ") VALUES(?,?,?,?," + ",".join("?" * len(cols)) + ")",
                        [path, fid, time.time(), source, *vals])
                    pid = cur.lastrowid
                    new = True
            (self.previews / f"{pid}.jpg").unlink(missing_ok=True)
            if not new and meta["kind"] == "image":
                self.faces_reset_photo(pid)
            if meta["faces"] is not None:
                self._store_faces(pid, *meta["faces"])
            if meta["thumb_bytes"]:
                (self.thumbs / f"{pid}.jpg").write_bytes(meta["thumb_bytes"])
            self.bump()
            if meta["kind"] == "video":
                self.video_thumbs_async()
            elif source != "scan":
                self.faces_async()
            if new and self.on_new:
                try:
                    self.on_new(pid, source)
                except Exception:
                    pass
        finally:
            if self.progress["total"]:
                self.progress["done"] += 1

    def _read(self, path, st):
        name = os.path.basename(path)
        ext = os.path.splitext(name)[1].lower()
        m = dict(name=name, ext=ext, size=st.st_size, mtime=st.st_mtime,
                 kind="video" if ext in VIDEO_EXT else "image", taken=None, width=None,
                 height=None, make=None, model=None, shot=0, dhash=None, thumb=0, thumb_bytes=None,
                 faces=None)
        if m["kind"] == "image":
            try:
                with Image.open(path) as im:
                    w, h = im.size
                    exif = im.getexif()
                    if exif.get(274, 1) in (5, 6, 7, 8):
                        w, h = h, w
                    m["width"], m["height"] = w, h
                    m["make"] = (str(exif.get(271) or "").strip("\x00 ") or None)
                    m["model"] = (str(exif.get(272) or "").strip("\x00 ") or None)
                    sub = exif.get_ifd(0x8769) if exif else {}
                    m["taken"] = parse_exif_date(sub.get(36867) or sub.get(36868) or exif.get(306))
                    uc = sub.get(37510)
                    if uc is not None:
                        ucb = uc if isinstance(uc, bytes) else str(uc).encode("utf-8", "ignore")
                        if b"Screenshot" in ucb:
                            m["shot"] = 1
                    if ext in (".jpg", ".jpeg"):
                        im.draft("RGB", (THUMB_SHORT * 2, THUMB_SHORT * 2))  # fast JPEG decode
                    im2 = ImageOps.exif_transpose(im)
                    if im2.mode in ("RGBA", "LA", "P"):
                        im2 = im2.convert("RGBA")
                        bg = Image.new("RGB", im2.size, (255, 255, 255))
                        bg.paste(im2, mask=im2.split()[-1])
                        im2 = bg
                    else:
                        im2 = im2.convert("RGB")
                    s = min(1.0, THUMB_SHORT / max(1, min(im2.size)), THUMB_LONG_MAX / max(im2.size))
                    tw, th = max(1, round(im2.width * s)), max(1, round(im2.height * s))
                    t = im2.resize((tw, th), Image.LANCZOS, reducing_gap=3.0)
                    buf = io.BytesIO()
                    t.save(buf, "JPEG", quality=82)
                    m["thumb_bytes"] = buf.getvalue()
                    m["thumb"] = 1
                    if ext not in (".jpg", ".jpeg"):
                        # HEIC/PNG/TIFF were just decoded in full, which is most of the work for
                        # People too: look for faces now instead of decoding the photo again later.
                        # (JPEGs decode cheaply at reduced size, so the People worker does those.)
                        m["faces"] = self.faces_in_image(im2)
                    g = t.convert("L").resize((9, 8), Image.LANCZOS)
                    px = list(g.getdata())
                    v = 0
                    for row in range(8):
                        for col in range(8):
                            v = (v << 1) | (px[row * 9 + col] > px[row * 9 + col + 1])
                    m["dhash"] = _to_signed(v)
            except Exception:
                pass
            if not m["shot"] and (_SHOT_NAME.search(name) or (ext == ".png" and not m["make"]
                                                            and date_from_name(name) is None
                                                            and m["width"] and m["height"]
                                                            and max(m["width"], m["height"]) / max(1, min(m["width"], m["height"])) > 1.7)):
                m["shot"] = 1
        if not m["taken"]:
            m["taken"] = date_from_name(name) or st.st_mtime
        return m

    # ------------------------------------------------------------- queries
    def list(self, view="all", q=""):
        where, args, order = [], [], "taken DESC, id DESC"
        if view == "favorites":
            where.append("fav=1")
        elif view == "videos":
            where.append("kind='video'")
        elif view == "screenshots":
            where.append("shot=1")
        elif view == "recent":
            where.append("added > ?")
            args.append(time.time() - RECENT_DAYS * 86400)
            order = "added DESC, id DESC"
        elif view == "largest":
            order = "size DESC, id DESC"
        elif view == "notbacked":
            where.append("(cloud_state IS NULL OR cloud_state != 'done')")
        elif view.startswith("album:"):
            where.append("id IN (SELECT photo_id FROM album_photos WHERE album_id=?)")
            args.append(int(view.split(":", 1)[1]))
        elif view.startswith("person:"):
            where.append("id IN (SELECT photo_id FROM faces WHERE person_id=?)")
            args.append(int(view.split(":", 1)[1]))
        elif view.startswith("folder:"):
            where.append("folder_id=?")
            args.append(int(view.split(":", 1)[1]))
        for tok in (q or "").split():  # every word must match something
            like = f"%{tok}%"
            conds = ["name LIKE ?", "strftime('%Y-%m-%d', taken, 'unixepoch', 'localtime') LIKE ?",
                     "make LIKE ?", "model LIKE ?",
                     "id IN (SELECT ap.photo_id FROM album_photos ap JOIN albums a ON a.id=ap.album_id WHERE a.name LIKE ?)",
                     "id IN (SELECT f.photo_id FROM faces f JOIN people pe ON pe.id=f.person_id WHERE pe.name LIKE ?)"]
            a = [like] * 6
            t = tok.lower()
            month = next((i for i in range(1, 13) if len(t) >= 3 and calendar.month_name[i].lower().startswith(t)), None)
            if month:
                conds.append("strftime('%m', taken, 'unixepoch', 'localtime') = ?")
                a.append(f"{month:02d}")
            where.append("(" + " OR ".join(conds) + ")")
            args += a
        sql = ("SELECT id, taken, width, height, kind, fav, name, size, added, thumb, cloud_state FROM photos"
               + (" WHERE " + " AND ".join(where) if where else "") + f" ORDER BY {order}")
        return [[r["id"], r["taken"], r["width"], r["height"], r["kind"], r["fav"], r["name"],
                 r["size"], r["added"], r["thumb"], r["cloud_state"]] for r in self.q(sql, args)]

    def counts(self):
        r = self.one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(fav),0) AS fav, "
            "COALESCE(SUM(kind='video'),0) AS videos, COALESCE(SUM(shot),0) AS shots, "
            "COALESCE(SUM(added > ?),0) AS recent, COALESCE(SUM(size),0) AS bytes, "
            "COALESCE(SUM(cloud_state='done'),0) AS cdone, COALESCE(SUM(cloud_state='queued'),0) AS cqueued, "
            "COALESCE(SUM(cloud_state='error'),0) AS cerror, "
            "COALESCE(SUM(CASE WHEN cloud_state='queued' THEN size END),0) AS cqbytes FROM photos",
            (time.time() - RECENT_DAYS * 86400,))
        return {"all": r["n"], "favorites": r["fav"], "videos": r["videos"],
                "screenshots": r["shots"], "recent": r["recent"], "bytes": r["bytes"],
                "cloud": {"done": r["cdone"], "queued": r["cqueued"], "error": r["cerror"],
                          "queued_bytes": r["cqbytes"]}}

    def stats(self):
        r = self.one(
            "SELECT COUNT(*) AS n, COALESCE(SUM(size),0) AS b, "
            "COALESCE(SUM(kind='image'),0) AS pn, COALESCE(SUM(CASE WHEN kind='image' THEN size END),0) AS pb, "
            "COALESCE(SUM(kind='video'),0) AS vn, COALESCE(SUM(CASE WHEN kind='video' THEN size END),0) AS vb, "
            "COALESCE(SUM(shot),0) AS sn, COALESCE(SUM(CASE WHEN shot=1 THEN size END),0) AS sb, "
            "COALESCE(SUM(fav),0) AS fn, COALESCE(SUM(CASE WHEN fav=1 THEN size END),0) AS fb, "
            "COALESCE(SUM(cloud_state='done'),0) AS cn, COALESCE(SUM(CASE WHEN cloud_state='done' THEN size END),0) AS cb, "
            "COALESCE(SUM(cloud_state='queued'),0) AS qn, COALESCE(SUM(CASE WHEN cloud_state='queued' THEN size END),0) AS qb, "
            "COALESCE(SUM(cloud_state='error'),0) AS en FROM photos")
        years = [{"year": y["y"], "count": y["n"], "bytes": y["b"] or 0} for y in self.q(
            "SELECT strftime('%Y', taken, 'unixepoch', 'localtime') AS y, COUNT(*) AS n, SUM(size) AS b "
            "FROM photos GROUP BY y ORDER BY y DESC")]
        albums = self.one("SELECT COUNT(*) FROM albums")[0]
        dupes = self.duplicates()
        sizes = {row[0]: row[1] or 0 for row in self.q("SELECT id, size FROM photos")}
        dupe_bytes = sum(sizes.get(i, 0) for g in dupes for i in g["ids"][1:])
        now = time.time()
        if now - self._cache_size[0] > 60:
            total = 0
            for d in (self.thumbs, self.previews):
                for e in os.scandir(d):
                    try:
                        total += e.stat().st_size
                    except OSError:
                        pass
            self._cache_size = (now, total)
        return {
            "items": r["n"], "bytes": r["b"],
            "photos": {"count": r["pn"], "bytes": r["pb"]}, "videos": {"count": r["vn"], "bytes": r["vb"]},
            "screenshots": {"count": r["sn"], "bytes": r["sb"]}, "favorites": {"count": r["fn"], "bytes": r["fb"]},
            "backed": {"count": r["cn"], "bytes": r["cb"]}, "queued": {"count": r["qn"], "bytes": r["qb"]},
            "failed": r["en"], "albums": albums, "years": years,
            "duplicates": {"groups": len(dupes), "extra": sum(len(g["ids"]) - 1 for g in dupes), "bytes": dupe_bytes},
            "cache_bytes": self._cache_size[1],
        }

    def disks(self, extra_paths=()):
        """Free/used space for every drive that holds a library folder."""
        per_folder = {row["folder_id"]: row["b"] or 0 for row in self.q(
            "SELECT folder_id, SUM(size) AS b FROM photos GROUP BY folder_id")}
        out = {}
        items = [(f["id"], f["path"]) for f in self.q("SELECT id, path FROM folders")]
        items += [(None, p) for p in extra_paths]
        offline = {}
        for fid, path in items:
            if not os.path.isdir(path):
                if fid is not None:  # a drive that isn't plugged in right now
                    label = os.path.splitdrive(os.path.abspath(path))[0] or path
                    d = offline.setdefault(label, {"label": label, "offline": True, "library": 0, "folders": []})
                    d["library"] += per_folder.get(fid, 0)
                    d["folders"].append(os.path.basename(path) or path)
                continue
            try:
                dev = os.stat(path).st_dev
                du = shutil.disk_usage(path)
            except OSError:
                continue
            drive = os.path.splitdrive(os.path.abspath(path))[0]
            d = out.setdefault(dev, {"label": drive or _mount_point(path), "total": du.total,
                                     "used": du.used, "free": du.free, "library": 0, "folders": []})
            if fid is not None:
                d["library"] += per_folder.get(fid, 0)
                d["folders"].append(os.path.basename(path) or path)
        return sorted(out.values(), key=lambda d: d["label"]) + sorted(offline.values(), key=lambda d: d["label"])

    def detail(self, pid):
        r = self.one("SELECT * FROM photos WHERE id=?", (pid,))
        if not r:
            return None
        d = {k: r[k] for k in r.keys() if k != "dhash"}
        d["online"] = os.path.exists(r["path"])
        d["drive"] = os.path.splitdrive(r["path"])[0] or None
        d["albums"] = [dict(a) for a in self.q(
            "SELECT a.id, a.name FROM albums a JOIN album_photos ap ON ap.album_id=a.id "
            "WHERE ap.photo_id=? ORDER BY a.name", (pid,))]
        d["faces"] = self.photo_faces(pid)
        return d

    def path_of(self, pid):
        r = self.one("SELECT path, ext, kind FROM photos WHERE id=?", (pid,))
        return (r["path"], r["ext"], r["kind"]) if r else (None, None, None)

    def thumb_path(self, pid):
        p = self.thumbs / f"{pid}.jpg"
        return p if p.exists() else None

    def preview_path(self, pid):
        """A JPEG the window can display, for HEIC/TIFF and other formats."""
        path, ext, kind = self.path_of(pid)
        if not path or kind != "image":
            return None
        if ext in BROWSER_IMAGE:
            return Path(path)
        out = self.previews / f"{pid}.jpg"
        if not out.exists():
            try:
                with Image.open(path) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((PREVIEW_MAX, PREVIEW_MAX), Image.LANCZOS)
                    im.save(out, "JPEG", quality=90)
            except Exception:
                return None
        return out

    # ---------------------------------------------------------------- edit
    def set_fav(self, ids, value: bool):
        ids = [int(i) for i in ids]
        with self.lock:
            self.db.executemany("UPDATE photos SET fav=? WHERE id=?", [(1 if value else 0, i) for i in ids])
        self.bump()

    def trash(self, ids):
        from send2trash import send2trash  # Recycle Bin on Windows; never a permanent delete

        done, errors = [], []
        for pid in [int(i) for i in ids]:
            path, _, _ = self.path_of(pid)
            if not path:
                continue
            try:
                if os.path.exists(path):
                    send2trash(path)
                done.append(pid)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{os.path.basename(path)}: {e}")
        self._delete_rows(done)
        return {"trashed": len(done), "errors": errors}

    def _delete_rows(self, ids):
        with self.lock:
            self.db.executemany("DELETE FROM photos WHERE id=?", [(i,) for i in ids])
        self._drop_cache(ids)
        self.bump()

    def _drop_cache(self, ids):
        for i in ids:
            (self.thumbs / f"{i}.jpg").unlink(missing_ok=True)
            (self.previews / f"{i}.jpg").unlink(missing_ok=True)

    # -------------------------------------------------------------- albums
    def albums(self):
        rows = self.q(
            "SELECT a.id, a.name, COUNT(ap.photo_id) AS n, "
            "(SELECT ap2.photo_id FROM album_photos ap2 JOIN photos p ON p.id=ap2.photo_id "
            " WHERE ap2.album_id=a.id ORDER BY p.taken DESC LIMIT 1) AS cover "
            "FROM albums a LEFT JOIN album_photos ap ON ap.album_id=a.id "
            "GROUP BY a.id ORDER BY a.name COLLATE NOCASE")
        return [{"id": r["id"], "name": r["name"], "count": r["n"], "cover": r["cover"]} for r in rows]

    def create_album(self, name):
        name = (name or "").strip()[:80]
        if not name:
            raise ValueError("Album name is empty")
        existing = self.one("SELECT id FROM albums WHERE name=?", (name,))
        if existing:
            return existing[0]
        aid = self.x("INSERT INTO albums(name, created) VALUES(?,?)", (name, time.time())).lastrowid
        self.bump()
        return aid

    def rename_album(self, aid, name):
        name = (name or "").strip()[:80]
        if not name:
            raise ValueError("Album name is empty")
        self.x("UPDATE albums SET name=? WHERE id=?", (name, int(aid)))
        self.bump()

    def delete_album(self, aid):
        self.x("DELETE FROM albums WHERE id=?", (int(aid),))
        self.bump()

    def album_add(self, aid, ids):
        now = time.time()
        with self.lock:
            self.db.executemany("INSERT OR IGNORE INTO album_photos(album_id, photo_id, added) VALUES(?,?,?)",
                                [(int(aid), int(i), now) for i in ids])
        self.bump()

    def album_remove(self, aid, ids):
        with self.lock:
            self.db.executemany("DELETE FROM album_photos WHERE album_id=? AND photo_id=?",
                                [(int(aid), int(i)) for i in ids])
        self.bump()

    # ---------------------------------------------------------- duplicates
    def duplicates(self):
        """Duplicate groups, remembered until the photos change (the Storage page asks for them on
        every refresh, and working them out takes a while in a big library)."""
        key = tuple(self.one(
            "SELECT COUNT(*), MAX(id), TOTAL(dhash), TOTAL(size), TOTAL(fav), TOTAL(taken), "
            "TOTAL(width * height), TOTAL(LENGTH(name)) FROM photos WHERE kind='image'"))
        cached = self._dupes
        if cached and cached[0] == key:
            return [dict(g, ids=list(g["ids"])) for g in cached[1]]
        out = self._find_duplicates()
        self._dupes = (key, [dict(g, ids=list(g["ids"])) for g in out])
        return out

    def _find_duplicates(self):
        rows = self.q("SELECT id, size, dhash, width, height, fav, taken FROM photos "
                      "WHERE kind='image' AND dhash IS NOT NULL")
        info = {r["id"]: r for r in rows}
        names = {r["id"]: r["name"] for r in self.q("SELECT id, name FROM photos WHERE kind='image'")}
        h = {r["id"]: r["dhash"] & MASK64 for r in rows}
        parent = {i: i for i in h}

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        exact = {}
        for i, r in info.items():
            exact.setdefault((r["size"], h[i]), []).append(i)
        for grp in exact.values():
            for other in grp[1:]:
                union(grp[0], other)

        for a, b in _near_pairs(h):
            union(a, b)

        groups = {}
        for i in h:
            groups.setdefault(find(i), []).append(i)
        out = []
        for ids in groups.values():
            if len(ids) < 2:
                continue
            ids.sort(key=lambda i: (-(info[i]["fav"] or 0),
                                    -((info[i]["width"] or 0) * (info[i]["height"] or 0)),
                                    -(info[i]["size"] or 0),
                                    1 if _COPY_NAME.search(names.get(i, "")) else 0, i))
            kind = "exact" if len({(info[i]["size"], h[i]) for i in ids}) == 1 else "similar"
            out.append({"kind": kind, "ids": ids, "taken": max(info[i]["taken"] or 0 for i in ids)})
        out.sort(key=lambda g: -g["taken"])
        return out

    # ------------------------------------------------------------ organize
    def _sort_group(self, path, root):
        """(folder, named) a photo counts under when sorting: the first folder on its way that a
        person named, or the library folder itself for loose photos and date/camera folders."""
        at = root
        for part in os.path.relpath(os.path.dirname(path), root).split(os.sep):
            if part in (".", ""):
                continue
            at = os.path.join(at, part)
            if not _AUTO_DIR.fullmatch(part):
                return at, True
        return root, False

    @contextmanager
    def _no_scan(self):
        """Keeps scans out while files move. A scan that sees a file halfway takes it for deleted
        and forgets its favorites and albums."""
        if not self._scan_lock.acquire(timeout=8):
            raise ValueError("Erabox is still reading your folders. Try again when it's done.")
        try:
            yield
        finally:
            self._scan_lock.release()
            self.scan_async()

    def organize(self, ids, dry_run=True, groups=None):
        if dry_run:
            return self._organize(ids, True, groups)
        with self._no_scan():
            return self._organize(ids, False, groups)

    def _organize(self, ids, dry_run, groups):
        """Move files into <library folder>/<YYYY>/<YYYY-MM>/ by date taken.
        Photos in folders a person named ("Wedding 2015") stay put unless that folder is in
        groups. groups: the folders to sort, from the dry run; None sorts only the unnamed ones."""
        chosen = None if groups is None else {_key(g) for g in groups}
        plan, found, unread = [], {}, 0
        roots, skips = self._roots()
        for pid in [int(i) for i in ids]:
            r = self.one("SELECT p.path, p.taken, p.mtime, f.path AS root FROM photos p "
                         "JOIN folders f ON f.id=p.folder_id WHERE p.id=?", (pid,))
            if not r or not os.path.exists(r["path"]):
                continue
            lt = time.localtime(r["taken"] or r["mtime"])
            target = os.path.join(r["root"], f"{lt.tm_year}", f"{lt.tm_year}-{lt.tm_mon:02d}")
            if os.path.normcase(os.path.dirname(r["path"])) == os.path.normcase(target):
                continue
            if _owner(os.path.join(target, "x"), roots, skips) is None:
                unread += 1  # it would go into a folder Erabox was told not to read, and vanish from it
                continue
            path, named = self._sort_group(r["path"], r["root"])
            g = found.setdefault(_key(path), {"path": path, "named": named, "count": 0,
                                              "example": os.path.join(target, os.path.basename(r["path"]))})
            g["count"] += 1
            if (not named) if chosen is None else (_key(path) in chosen):
                plan.append((pid, r["path"], target, r["root"]))
        if dry_run:
            return {"count": len(plan), "unread": unread,
                    "groups": sorted(found.values(), key=lambda g: (g["named"], g["path"].lower()))}
        moved, errors = 0, []
        now = time.time()
        for pid, src, target, root in plan:
            if not os.path.isdir(root):  # pulled out while sorting: leave the rest as it is
                errors.append(f"{root} isn't connected anymore, so the rest wasn't sorted")
                break
            log = None
            try:
                os.makedirs(target, exist_ok=True)
                dst = unique_path(Path(target), os.path.basename(src))
                # Written down before the move, so a crash halfway can still be undone.
                log = self.x("INSERT INTO sort_undo(src, dst, at) VALUES(?,?,?)", (src, str(dst), now)).lastrowid
                shutil.move(src, dst)
                st = os.stat(dst)
                self.x("UPDATE photos SET path=?, name=?, mtime=? WHERE id=?",
                       (str(dst), dst.name, st.st_mtime, pid))
                moved += 1
                if moved == 1:  # only the last sort that moved something can be undone
                    self.x("DELETE FROM sort_undo WHERE at<>?", (now,))
            except Exception as e:  # noqa: BLE001
                if log is not None and os.path.exists(src):
                    self.x("DELETE FROM sort_undo WHERE id=?", (log,))
                errors.append(f"{os.path.basename(src)}: {e}")
        self.bump()
        return {"moved": moved, "errors": errors}

    def sort_undo_info(self):
        r = self.one("SELECT COUNT(*) AS n, MAX(at) AS at FROM sort_undo")
        return {"count": r["n"], "at": r["at"]} if r["n"] else None

    def undo_organize(self) -> dict:
        """Puts the files of the last sort back where they were, under their old names."""
        with self._no_scan():
            return self._undo_organize()

    def _undo_organize(self):
        rows = self.q("SELECT id, src, dst FROM sort_undo ORDER BY id DESC")
        if not rows:
            raise ValueError("There is no sort to undo.")
        if not any(os.path.isdir(d) for d in {os.path.dirname(r["dst"]) for r in rows}):
            raise ValueError("The folders with these photos aren't there. If they are on an external drive, "
                             "plug it in and try again.")
        moved, errors, dirs = 0, [], set()
        for r in rows:
            src, dst = r["src"], r["dst"]
            if not os.path.exists(dst):
                if not os.path.isdir(os.path.dirname(dst)):  # maybe unplugged: keep it for another try
                    errors.append(f"{os.path.basename(dst)}: its folder isn't there right now")
                    continue
                # Deleted or moved since, so there is nothing to put back.
                self.x("DELETE FROM sort_undo WHERE id=?", (r["id"],))
                if not os.path.exists(src):
                    errors.append(f"{os.path.basename(dst)}: it's no longer where the sort put it")
                continue
            try:
                os.makedirs(os.path.dirname(src), exist_ok=True)
                back = unique_path(Path(os.path.dirname(src)), os.path.basename(src))
                shutil.move(dst, back)
                self.x("UPDATE photos SET path=?, name=? WHERE path=?", (str(back), back.name, dst))
                self.x("DELETE FROM sort_undo WHERE id=?", (r["id"],))
                dirs.add(os.path.dirname(dst))
                moved += 1
            except Exception as e:  # noqa: BLE001
                errors.append(f"{os.path.basename(dst)}: {e}")  # stays in the list, to try again
        for d in dirs:  # the month and year folders, if they are empty now
            for p in (d, os.path.dirname(d)):
                try:
                    os.rmdir(p)
                except OSError:
                    break
        # A photo may have gone back to a folder that was unticked or added by itself since the sort.
        self._reassign()
        roots, skips = self._roots()
        self._delete_rows([r["id"] for r in self.q("SELECT id, path FROM photos")
                           if _owner(r["path"], roots, skips) is None])
        self.bump()
        return {"moved": moved, "errors": errors}
