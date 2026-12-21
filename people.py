"""People: groups photos by the faces in them, like the People album on an iPhone.

A background worker (after each scan, one photo at a time) finds faces with faces.py and
stores a 128-number faceprint for each. Faces are then grouped:
  * a face close enough to a person's average faceprint joins that person;
  * the rest are grouped among themselves, and a group seen in 3+ photos becomes a new
    (unnamed) person.
The user names people, merges two by giving them the same name, hides strangers, and
takes out wrong photos ("Not this person", remembered so the face never goes back).
All of it stays on this PC (library.db and the faces/ crop cache).
"""
import os
import threading
import time

import numpy as np
from PIL import Image

ASSIGN_SIM = 0.40      # cosine to a person's average to join them
CLUSTER_SIM = 0.45     # cosine between new faces to start a group together
MIN_PHOTOS = 3         # photos a group needs before it shows up as a person
GOOD_SCORE = 0.88      # detector confidence a face needs to be grouped
GOOD_PX = 36           # face width (px, photo decoded at 1600) a face needs to be grouped
CLUSTER_EVERY = 150    # photos between regroupings while the worker runs


class PeopleMixin:
    def _people_schema(self):
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS people(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, cover INTEGER, hidden INTEGER DEFAULT 0,
                created REAL);
            CREATE TABLE IF NOT EXISTS faces(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                photo_id INTEGER REFERENCES photos(id) ON DELETE CASCADE,
                x REAL, y REAL, w REAL, h REAL, px INTEGER, score REAL, emb BLOB,
                person_id INTEGER REFERENCES people(id) ON DELETE SET NULL,
                pinned INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS ix_faces_photo ON faces(photo_id);
            CREATE INDEX IF NOT EXISTS ix_faces_person ON faces(person_id);
            CREATE TABLE IF NOT EXISTS face_rejects(
                face_id INTEGER REFERENCES faces(id) ON DELETE CASCADE,
                person_id INTEGER REFERENCES people(id) ON DELETE CASCADE,
                PRIMARY KEY(face_id, person_id));
            """
        )
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(photos)")}
        if "faces" not in cols:  # 0 = not looked at yet, 1 = done, -1 = couldn't read
            self.db.execute("ALTER TABLE photos ADD COLUMN faces INTEGER DEFAULT 0")
        self.faces_enabled = True
        self.face_progress = {"done": 0, "total": 0}
        self.face_error = None
        self._face_engine = None
        self._engine_lock = threading.Lock()
        self._faces_dirty = False
        self._face_running = False
        self._face_again = False
        self._face_stop = False
        self.face_crops = self.dir / "faces"
        self.face_crops.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------- worker
    def faces_async(self):
        if not self.faces_enabled:
            return
        with self.lock:
            self._face_stop = False
            if self._face_running:
                self._face_again = True
                return
            self._face_running = True
            self._face_again = False
            self._face_stop = False
        threading.Thread(target=self._faces_worker, daemon=True, name="faces").start()

    def _engine(self):
        with self._engine_lock:
            if self._face_engine is None:
                import faces
                if not faces.available():
                    raise RuntimeError("The face models aren't installed.")
                self._face_engine = faces.FaceEngine()
            return self._face_engine

    def faces_in_image(self, im):
        """Faces in an upright RGB photo that is already decoded (during indexing), so the photo
        isn't read a second time. (size, faces) as analyze() gives, or None to leave it to the worker."""
        if not self.faces_enabled:
            return None
        try:
            import faces
            eng = self._engine()
            s = min(1.0, faces.WORK_MAX / max(im.size))
            if s < 1:
                im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.BILINEAR)
            return eng.analyze_image(im)
        except Exception:
            return None

    def _faces_worker(self):
        try:
            eng = self._engine()
            while True:
                rows = self.q("SELECT id, path FROM photos WHERE kind='image' AND faces=0 "
                              "ORDER BY taken DESC")
                self.face_progress = {"done": 0, "total": len(rows)}
                since = 0
                for n, r in enumerate(rows, 1):
                    if self._face_stop or not self.faces_enabled:
                        return
                    while self.progress.get("total"):  # let a running scan go first
                        time.sleep(0.5)
                    self._faces_for(eng, r["id"], r["path"])
                    self.face_progress = {"done": n, "total": len(rows)}
                    since += 1
                    if since >= max(CLUSTER_EVERY, n // 4):  # regroup less often as the pile grows
                        since = 0
                        self.group_faces()
                    time.sleep(0.005)
                if rows or self._faces_dirty:  # dirty: indexing found faces in HEICs itself
                    self.group_faces()
                with self.lock:
                    if not self._face_again:
                        return
                    self._face_again = False
        except Exception as e:  # noqa: BLE001
            self.face_error = str(e)
        finally:
            self.face_progress = {"done": 0, "total": 0}
            with self.lock:
                self._face_running = False

    def _faces_for(self, eng, pid, path):
        if not os.path.exists(path):
            return  # on a drive that isn't plugged in: looked at once it's back
        try:
            (W, H), found = eng.analyze(path)
        except Exception:
            with self.lock:
                self.db.execute("UPDATE photos SET faces=-1 WHERE id=?", (pid,))
            return
        self._store_faces(pid, (W, H), found)

    def _store_faces(self, pid, size, found):
        W, H = size
        with self.lock:
            if not self.db.execute("SELECT 1 FROM photos WHERE id=?", (pid,)).fetchone():
                return
            self.db.execute("DELETE FROM faces WHERE photo_id=?", (pid,))
            self.db.executemany(
                "INSERT INTO faces(photo_id, x, y, w, h, px, score, emb) VALUES(?,?,?,?,?,?,?,?)",
                [(pid, f["x"] / W, f["y"] / H, f["w"] / W, f["h"] / H, round(f["w"]), f["score"],
                  f["emb"].astype(np.float32).tobytes()) for f in found])
            self._faces_dirty = True
            self.db.execute("UPDATE photos SET faces=1 WHERE id=?", (pid,))

    def faces_reset_photo(self, pid):
        """A file changed on disk: look at its faces again."""
        with self.lock:
            self.db.execute("DELETE FROM faces WHERE photo_id=?", (pid,))
            self.db.execute("UPDATE photos SET faces=0 WHERE id=?", (pid,))

    # ----------------------------------------------------------- grouping
    def group_faces(self):
        with self.lock:
            self._faces_dirty = False
            rows = self.db.execute("SELECT id, photo_id, emb, person_id, score, px FROM faces").fetchall()
            rejects = {}
            for fid, per in self.db.execute("SELECT face_id, person_id FROM face_rejects"):
                rejects.setdefault(fid, set()).add(per)
        if not rows:
            return
        E = np.frombuffer(b"".join(r["emb"] for r in rows), np.float32).reshape(len(rows), -1)
        person = [r["person_id"] for r in rows]
        good = np.array([(r["score"] or 0) >= GOOD_SCORE and (r["px"] or 0) >= GOOD_PX for r in rows])
        pids = sorted({p for p in person if p is not None})
        updates = []
        free = [i for i, p in enumerate(person) if p is None and good[i]]
        if pids and free:
            col = {p: j for j, p in enumerate(pids)}
            C = np.zeros((len(pids), E.shape[1]), np.float32)
            for i, p in enumerate(person):
                if p is not None:
                    C[col[p]] += E[i]
            C /= np.maximum(np.linalg.norm(C, axis=1, keepdims=True), 1e-9)
            S = E[free] @ C.T
            for k, i in enumerate(free):
                for p in rejects.get(rows[i]["id"], ()):
                    if p in col:
                        S[k, col[p]] = -1
            best = S.argmax(1)
            for k, i in enumerate(free):
                if S[k, best[k]] >= ASSIGN_SIM:
                    person[i] = pids[best[k]]
                    updates.append((person[i], rows[i]["id"]))
            free = [i for i in free if person[i] is None]
        # group the faces nobody has yet, best faces first
        free.sort(key=lambda i: -(rows[i]["score"] or 0) * min(rows[i]["px"] or 0, 200))
        members = []
        sums = np.zeros((max(16, len(free)), E.shape[1]), np.float32)
        cents = np.zeros_like(sums)
        for i in free:
            e = E[i]
            k = len(members)
            if k:
                s = cents[:k] @ e
                j = int(s.argmax())
                if s[j] >= CLUSTER_SIM:
                    members[j].append(i)
                    sums[j] += e
                    cents[j] = sums[j] / max(float(np.linalg.norm(sums[j])), 1e-9)
                    continue
            members.append([i])
            sums[k] = e
            cents[k] = e
        new_people = [m for m in members if len({rows[i]["photo_id"] for i in m}) >= MIN_PHOTOS]
        with self.lock:
            self.db.executemany("UPDATE faces SET person_id=? WHERE id=? AND person_id IS NULL", updates)
            for m in new_people:
                p = self.db.execute("INSERT INTO people(created) VALUES(?)", (time.time(),)).lastrowid
                self.db.executemany("UPDATE faces SET person_id=? WHERE id=? AND person_id IS NULL",
                                    [(p, rows[i]["id"]) for i in m])
        if updates or new_people:
            self.bump()

    # -------------------------------------------------------------- reads
    def people(self, include_hidden=False):
        rows = self.q(
            "SELECT p.id, p.name, p.hidden, p.cover, COUNT(DISTINCT f.photo_id) AS n, "
            "(SELECT f2.id FROM faces f2 WHERE f2.person_id=p.id "
            " ORDER BY f2.score * MIN(f2.px, 160) DESC LIMIT 1) AS best "
            "FROM people p JOIN faces f ON f.person_id=p.id "
            + ("" if include_hidden else "WHERE p.hidden=0 ")
            + "GROUP BY p.id")
        out = [{"id": r["id"], "name": r["name"] or "", "hidden": bool(r["hidden"]), "count": r["n"],
                "face": r["cover"] or r["best"]} for r in rows]
        out.sort(key=lambda d: (not d["name"], -d["count"], d["name"].lower()))
        return out

    def people_status(self):
        r = self.one("SELECT COALESCE(SUM(faces!=0),0) AS done, COUNT(*) AS n FROM photos WHERE kind='image'")
        if getattr(self, "_faces_available", None) is None:
            import faces
            self._faces_available = faces.available()
        n = self.one("SELECT COUNT(DISTINCT f.person_id) FROM faces f JOIN people p ON p.id=f.person_id "
                     "WHERE p.hidden=0")[0]
        return {"enabled": self.faces_enabled, "available": self._faces_available, "count": n,
                "progress": self.face_progress, "looked": r["done"], "images": r["n"],
                "error": self.face_error}

    def photo_faces(self, pid):
        return [{"id": r["id"], "x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"],
                 "person": r["person_id"], "name": r["name"] or ""}
                for r in self.q("SELECT f.id, f.x, f.y, f.w, f.h, f.person_id, p.name FROM faces f "
                                "LEFT JOIN people p ON p.id=f.person_id "
                                "WHERE f.photo_id=? AND (f.person_id IS NOT NULL OR (f.score>=? AND f.px>=?)) "
                                "ORDER BY f.x", (int(pid), GOOD_SCORE, GOOD_PX))]

    def face_crop_path(self, fid):
        out = self.face_crops / f"{int(fid)}.jpg"
        if out.exists():
            return out
        r = self.one("SELECT f.x, f.y, f.w, f.h, p.path FROM faces f JOIN photos p ON p.id=f.photo_id "
                     "WHERE f.id=?", (int(fid),))
        if not r:
            return None
        try:
            import faces
            im = faces.face_crop(r["path"], (r["x"], r["y"], r["w"], r["h"]))
            im.save(out, "JPEG", quality=88)
            return out
        except Exception:
            return None

    # -------------------------------------------------------------- edits
    def _person_named(self, name, exclude=None):
        r = self.one("SELECT id FROM people WHERE name=? COLLATE NOCASE AND id IS NOT ?", (name, exclude))
        return r[0] if r else None

    def name_person(self, pid, name):
        """Names a person. A name someone else already has merges the two."""
        pid = int(pid)
        name = (name or "").strip()[:60]
        other = self._person_named(name, pid) if name else None
        with self.lock:
            if other:
                self._merge(other, [pid])
                pid = other
            else:
                self.db.execute("UPDATE people SET name=?, hidden=0 WHERE id=?", (name or None, pid))
        self.bump()
        return {"id": pid, "merged": bool(other)}

    def _merge(self, into, others):
        for o in others:
            if o == into:
                continue
            self.db.execute("UPDATE faces SET person_id=? WHERE person_id=?", (into, o))
            self.db.execute("INSERT OR IGNORE INTO face_rejects(face_id, person_id) "
                            "SELECT face_id, ? FROM face_rejects WHERE person_id=?", (into, o))
            self.db.execute("DELETE FROM people WHERE id=?", (o,))

    def merge_people(self, into, others):
        with self.lock:
            self._merge(int(into), [int(o) for o in others])
        self.bump()

    def hide_person(self, pid, hidden=True):
        self.x("UPDATE people SET hidden=? WHERE id=?", (1 if hidden else 0, int(pid)))
        self.bump()

    def remove_from_person(self, pid, photo_ids):
        """'Not this person': takes these photos out and keeps them out."""
        pid = int(pid)
        with self.lock:
            for ph in photo_ids:
                for (fid,) in self.db.execute("SELECT id FROM faces WHERE person_id=? AND photo_id=?",
                                              (pid, int(ph))).fetchall():
                    self.db.execute("INSERT OR IGNORE INTO face_rejects(face_id, person_id) VALUES(?,?)",
                                    (fid, pid))
                    self.db.execute("UPDATE faces SET person_id=NULL, pinned=0 WHERE id=?", (fid,))
        self.bump()

    def name_face(self, fid, name):
        """Names one face (from the photo info panel); creates the person if it's a new name."""
        fid = int(fid)
        name = (name or "").strip()[:60]
        with self.lock:
            if not name:
                old = self.db.execute("SELECT person_id FROM faces WHERE id=?", (fid,)).fetchone()
                if old and old[0]:
                    self.db.execute("INSERT OR IGNORE INTO face_rejects(face_id, person_id) VALUES(?,?)",
                                    (fid, old[0]))
                self.db.execute("UPDATE faces SET person_id=NULL, pinned=0 WHERE id=?", (fid,))
            else:
                pid = self._person_named(name)
                if pid is None:
                    pid = self.db.execute("INSERT INTO people(name, created) VALUES(?,?)",
                                          (name, time.time())).lastrowid
                self.db.execute("DELETE FROM face_rejects WHERE face_id=? AND person_id=?", (fid, pid))
                self.db.execute("UPDATE faces SET person_id=?, pinned=1 WHERE id=?", (pid, fid))
                self.db.execute("UPDATE people SET hidden=0 WHERE id=?", (pid,))
        self.bump()
        return {"ok": True}

    def set_cover(self, pid, fid):
        self.x("UPDATE people SET cover=? WHERE id=?", (int(fid), int(pid)))
        self.bump()

    def set_faces_enabled(self, value):
        self.faces_enabled = bool(value)
        if self.faces_enabled:
            self.faces_async()
        else:
            self._face_stop = True

    def forget_faces(self):
        """Deletes every face, faceprint and person (People can then start over)."""
        self._face_stop = True
        with self.lock:
            self.db.execute("DELETE FROM face_rejects")
            self.db.execute("DELETE FROM faces")
            self.db.execute("DELETE FROM people")
            self.db.execute("UPDATE photos SET faces=0")
        for f in self.face_crops.glob("*.jpg"):
            f.unlink(missing_ok=True)
        self.bump()
        if self.faces_enabled:
            self.faces_async()
