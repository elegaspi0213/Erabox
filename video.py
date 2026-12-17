"""
Plays any phone video inside Erabox, with nothing for the user to install.

Most iPhone videos are HEVC (H.265). Windows only plays HEVC with the "HEVC Video Extensions"
from the Microsoft Store, which many PCs don't have, so the Erabox window can't show them.
When a video can't play, Erabox makes a playable H.264 copy with the small ffmpeg.exe it
bundles (built by tools/build_ffmpeg.sh), and keeps it in a size-capped cache:
  * decoding uses the graphics card (D3D11VA / DXVA2) when it can, else ffmpeg's own decoder;
  * encoding uses Windows' own H.264 encoder (Media Foundation), which every normal Windows has;
  * copies are at most 1920 px on the long side, and iPhone HDR is mapped to normal colours.
The original file is never changed.
"""

import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

CACHE_LIMIT = 3 * 1024 ** 3  # bytes of converted copies to keep
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW


# --------------------------------------------------------------------------- #
# A small MP4/MOV reader: which codec the video track uses, its colours, and the length.

_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf"}


def _boxes(f, start, end):
    pos = start
    while pos + 8 <= end:
        f.seek(pos)
        hdr = f.read(8)
        if len(hdr) < 8:
            return
        size, kind = struct.unpack(">I4s", hdr)
        head = 8
        if size == 1:
            size = struct.unpack(">Q", f.read(8))[0]
            head = 16
        elif size == 0:
            size = end - pos
        if size < head:
            return
        yield kind, pos + head, min(pos + size, end)
        pos += size


def probe(path) -> dict:
    """{'codec': 'hvc1'|'avc1'|..., 'duration': seconds, 'hdr': bool}; missing keys when unknown."""
    info = {}
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            moov = next(((s, e) for k, s, e in _boxes(f, 0, size) if k == b"moov"), None)
            if not moov:
                return info
            for k, s, e in _boxes(f, *moov):
                if k == b"mvhd":
                    f.seek(s)
                    ver = f.read(1)[0]
                    if ver == 1:
                        f.seek(s + 20)
                        scale, dur = struct.unpack(">IQ", f.read(12))
                    else:
                        f.seek(s + 12)
                        scale, dur = struct.unpack(">II", f.read(8))
                    if scale:
                        info["duration"] = dur / scale
                elif k == b"trak" and "codec" not in info:
                    _read_trak(f, s, e, info)
    except (OSError, struct.error, IndexError):
        pass
    return info


def _read_trak(f, s, e, info):
    def walk(s, e, depth=0):
        for k, bs, be in _boxes(f, s, e):
            if k in _CONTAINERS and depth < 6:
                yield from walk(bs, be, depth + 1)
            else:
                yield k, bs, be

    boxes = list(walk(s, e))
    hdlr = next(((bs, be) for k, bs, be in boxes if k == b"hdlr"), None)
    if not hdlr:
        return
    f.seek(hdlr[0] + 8)
    if f.read(4) != b"vide":
        return
    stsd = next(((bs, be) for k, bs, be in boxes if k == b"stsd"), None)
    if not stsd:
        return
    # stsd: version/flags(4) + count(4), then sample entries. A visual sample entry has
    # 78 bytes of fields after its 8-byte header, then child boxes such as colr.
    for k, bs, be in _boxes(f, stsd[0] + 8, stsd[1]):
        info["codec"] = k.decode("latin-1")
        for ck, cs, ce in _boxes(f, bs + 78, be):
            if ck == b"colr":
                f.seek(cs)
                if f.read(4) in (b"nclx", b"nclc"):
                    prim, trc, _ = struct.unpack(">HHH", f.read(6))
                    info["hdr"] = trc in (16, 18) or prim == 9
        return


HEVC = {"hvc1", "hev1", "dvh1", "dvhe"}


# --------------------------------------------------------------------------- #
def find_ffmpeg():
    """The bundled ffmpeg.exe; for development, ERABOX_FFMPEG or an ffmpeg on PATH."""
    env = os.environ.get("ERABOX_FFMPEG")
    if env and os.path.isfile(env):
        return env
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for p in (base / "ffmpeg.exe", base / "ffmpeg" / "ffmpeg.exe"):
        if p.is_file():
            return str(p)
    return shutil.which("ffmpeg")


def _filters(hdr):
    # Keep the long side at most 1920 px (ffmpeg has already turned portrait videos upright).
    vf = ["scale=w='if(gte(iw,ih),min(1920,iw),-2)':h='if(gte(iw,ih),-2,min(1920,ih))'"]
    if hdr:
        # iPhone HDR is HLG in BT.2020. Read it as BT.2020 SDR and convert to BT.709: HLG is
        # made to look right on normal screens, so this gives natural colours without the
        # washed-out look of skipping the conversion.
        vf.append("setparams=color_primaries=bt2020:color_trc=bt2020-10:colorspace=bt2020nc")
        vf.append("format=yuv420p10le")
        vf.append("colorspace=all=bt709:format=yuv420p:fast=1")
    vf.append("format=nv12")
    return ",".join(vf)


def _encoders():
    """Encoder settings to try in order. ERABOX_VENC overrides for tests (e.g. libx264)."""
    env = os.environ.get("ERABOX_VENC")
    if env:
        return [["-c:v", env]]
    # The graphics card's encoder first (fast), then Microsoft's software encoder.
    return [["-c:v", "h264_mf", "-hw_encoding", "1", "-b:v", "8M"], ["-c:v", "h264_mf", "-b:v", "8M"]]


class Playback:
    def __init__(self, data_dir):
        self.dir = Path(data_dir) / "playback"
        self.jobs = {}
        self.lock = threading.Lock()

    def _out(self, pid, path):
        st = os.stat(path)
        sig = hashlib.md5(f"{path}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8", "replace")).hexdigest()[:10]
        return self.dir / f"{pid}-{sig}.mp4"

    def ready_path(self, pid, path):
        try:
            out = self._out(pid, path)
        except OSError:
            return None
        if out.is_file():
            try:
                os.utime(out)  # most recently used: trimmed last
            except OSError:
                pass
            return out
        return None

    def info(self, pid, path):
        p = probe(path)
        job = self.jobs.get(pid) or {}
        ready = self.ready_path(pid, path) is not None
        return {"codec": p.get("codec"), "hevc": p.get("codec") in HEVC, "hdr": bool(p.get("hdr")),
                "ready": ready, "can_convert": bool(find_ffmpeg()),
                "state": "done" if ready else job.get("state"), "progress": job.get("progress", 0),
                "error": job.get("error")}

    def start(self, pid, path):
        with self.lock:
            if self.ready_path(pid, path):
                self.jobs[pid] = {"state": "done", "progress": 1}
                return self.jobs[pid]
            job = self.jobs.get(pid)
            if job and job.get("state") == "running":
                return job
            ff = find_ffmpeg()
            if not ff:
                self.jobs[pid] = {"state": "error", "error": "The video converter is missing. Reinstall Erabox."}
                return self.jobs[pid]
            job = self.jobs[pid] = {"state": "running", "progress": 0, "started": time.time()}
        threading.Thread(target=self._run, args=(pid, path, ff, job), daemon=True).start()
        return job

    def _run(self, pid, path, ff, job):
        info = probe(path)
        dur = info.get("duration") or 0
        out = self._out(pid, path)
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".part.mp4")
        last_err = ""
        for enc in _encoders():
            cmd = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-hwaccel", "auto",
                   "-i", str(path), "-map", "0:v:0", "-map", "0:a:0?", "-vf", _filters(info.get("hdr")),
                   *enc, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                   "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart",
                   "-progress", "pipe:1", "-nostats", str(tmp)]
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
            except OSError as e:
                last_err = str(e)
                break
            err = []
            t = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
            t.start()
            for line in p.stdout:
                m = re.match(rb"out_time_us=(\d+)", line)
                if m and dur:
                    job["progress"] = min(0.99, int(m.group(1)) / 1e6 / dur)
            p.wait()
            t.join(5)
            if p.returncode == 0 and tmp.is_file() and tmp.stat().st_size > 0:
                os.replace(tmp, out)
                job.update(state="done", progress=1)
                self._trim(keep=out)
                return
            last_err = (b"".join(err).decode("utf-8", "replace").strip().splitlines() or ["ffmpeg failed"])[-1]
            job["progress"] = 0
        try:
            tmp.unlink()
        except OSError:
            pass
        job.update(state="error", error=last_err[:300])

    def _trim(self, keep=None):
        try:
            files = sorted((f for f in self.dir.glob("*.mp4") if not f.name.endswith(".part.mp4")),
                           key=lambda f: f.stat().st_mtime, reverse=True)
        except OSError:
            return
        total = 0
        for f in files:
            try:
                total += f.stat().st_size
                if total > CACHE_LIMIT and f != keep:
                    f.unlink()
            except OSError:
                pass

    def clear_for(self, pid):
        for f in self.dir.glob(f"{pid}-*.mp4"):
            try:
                f.unlink()
            except OSError:
                pass
