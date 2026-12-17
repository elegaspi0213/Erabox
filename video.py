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
import io
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

COPY_VERSION = 2  # bump when old converted copies must be made again (2.5.1-2.5.2 made unplayable ones)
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

# Set while a video is being converted: thumbnails wait, so only one ffmpeg runs at a time.
CONVERTING = threading.Event()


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


def _filters(hdr, scale=None, fmt="nv12"):
    # Keep the long side at most 1920 px (ffmpeg has already turned portrait videos upright).
    vf = [scale or "scale=w='if(gte(iw,ih),min(1920,iw),-2)':h='if(gte(iw,ih),-2,min(1920,ih))'"]
    if hdr:
        # iPhone HDR is HLG in BT.2020. Read it as BT.2020 SDR and convert to BT.709: HLG is
        # made to look right on normal screens, so this gives natural colours without the
        # washed-out look of skipping the conversion.
        vf.append("setparams=color_primaries=bt2020:color_trc=bt2020-10:colorspace=bt2020nc")
        vf.append("format=yuv420p10le")
        vf.append("colorspace=all=bt709:format=yuv420p:fast=1")
    vf.append("format=" + fmt)
    return ",".join(vf)


def _encoders():
    """Encoder settings to try in order. ERABOX_VENC overrides for tests (e.g. libx264)."""
    env = os.environ.get("ERABOX_VENC")
    if env:
        return [["-c:v", *env.split()]]
    # The graphics card's encoder first (fast), then Microsoft's software encoder.
    return [["-c:v", "h264_mf", "-hw_encoding", "1", "-b:v", "8M"], ["-c:v", "h264_mf", "-b:v", "8M"]]


def video_frame(path, short_side=360):
    """One frame from about 1 s into the video, upright and in normal colours, as a PIL image
    with the given short side. None if there is no ffmpeg or the frame can't be read."""
    ff = find_ffmpeg()
    if not ff:
        return None
    from PIL import Image  # only needed here
    info = probe(path)
    dur = info.get("duration") or 0
    size = f"scale=w='if(gte(iw,ih),-2,{short_side})':h='if(gte(iw,ih),{short_side},-2)'"
    vf = _filters(info.get("hdr"), size, "rgb24")
    while CONVERTING.is_set():
        time.sleep(1)
    for at in ([min(1.0, dur / 3)] if dur else [1.0]) + [0]:
        cmd = [ff, "-hide_banner", "-nostdin", "-loglevel", "error", "-threads", "2",
               "-ss", f"{at:.2f}", "-i", str(path),
               "-map", "0:v:0", "-frames:v", "1", "-vf", vf, "-c:v", "ppm", "-f", "image2pipe", "pipe:1"]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
                               creationflags=NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if r.returncode == 0 and r.stdout:
            try:
                im = Image.open(io.BytesIO(r.stdout))
                im.load()
                return im
            except Exception:
                pass
    return None


class Playback:
    def __init__(self, data_dir):
        self.dir = Path(data_dir) / "playback"
        self.jobs = {}
        self.lock = threading.Lock()

    def _out(self, pid, path):
        st = os.stat(path)
        # COPY_VERSION is part of the name, so copies made by an older, broken build are not reused.
        sig = hashlib.md5(f"{COPY_VERSION}|{path}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8", "replace")).hexdigest()[:10]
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
                "playable": bool(job.get("playable")), "attempt": job.get("attempt", 0),
                "error": job.get("error")}

    def start(self, pid, path, prepare=False):
        """Converts one video at a time: starting one stops any other conversion.
        prepare=True (getting the next video ready) only starts when nothing else is converting."""
        with self.lock:
            if self.ready_path(pid, path):
                self.jobs[pid] = {"state": "done", "progress": 1}
                return self.jobs[pid]
            job = self.jobs.get(pid)
            if job and job.get("state") == "running":
                return job
            others = [j for p, j in self.jobs.items() if p != pid and j.get("state") == "running"]
            if prepare and others:
                return {"state": None}
            for j in others:
                self._stop(j)
            ff = find_ffmpeg()
            if not ff:
                self.jobs[pid] = {"state": "error", "error": "The video converter is missing. Reinstall Erabox."}
                return self.jobs[pid]
            job = self.jobs[pid] = {"state": "running", "progress": 0, "started": time.time()}
        threading.Thread(target=self._run, args=(pid, path, ff, job), daemon=True).start()
        return job

    def cancel(self, pid):
        with self.lock:
            job = self.jobs.get(pid)
            if job and job.get("state") == "running":
                self._stop(job)

    @staticmethod
    def _stop(job):
        job["cancel"] = True
        p = job.get("proc")
        if p and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass

    def _run(self, pid, path, ff, job):
        CONVERTING.set()
        try:
            self._convert(pid, path, ff, job)
        finally:
            with self.lock:
                if not any(j.get("state") == "running" for j in self.jobs.values()):
                    CONVERTING.clear()

    def _convert(self, pid, path, ff, job):
        info = probe(path)
        dur = info.get("duration") or 0
        out = self._out(pid, path)
        self.dir.mkdir(parents=True, exist_ok=True)
        # ffmpeg writes a fragmented MP4 (a playable piece every second), so the window can
        # start playing it while the rest is still converting (see stream()). At the end it is
        # copied, without re-encoding, into a normal MP4 that can be seeked anywhere.
        # delay_moov: Windows' H.264 encoder only gives its stream header (SPS/PPS) with the first
        # frame, so the file header must wait for it; without it the copy can't be played.
        live = out.with_suffix(".live.mp4")
        job["live"] = str(live)
        last_err = ""
        for attempt, enc in enumerate(_encoders()):
            job.update(attempt=attempt, playable=False)
            if job.get("cancel"):
                break
            # -threads 4: HEVC decoding keeps a few frames per thread, so all cores would use
            # a lot of memory for 4K video without being much faster.
            cmd = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-hwaccel", "auto",
                   "-threads", "4", "-filter_threads", "2", "-i", str(path), "-map", "0:v:0", "-map", "0:a:0?", "-vf", _filters(info.get("hdr")),
                   "-fpsmax", "30", *enc, "-g", "60",
                   "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                   "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                   "-movflags", "empty_moov+delay_moov+default_base_moof", "-frag_duration", "1000000",
                   "-progress", "pipe:1", "-nostats", str(live)]
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
            except OSError as e:
                last_err = str(e)
                break
            job["proc"] = p
            if job.get("cancel"):
                self._stop(job)
            err = []
            t = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
            t.start()
            for line in p.stdout:
                m = re.match(rb"out_time_us=(\d+)", line)
                if m:
                    done_s = int(m.group(1)) / 1e6
                    if dur:
                        job["progress"] = min(0.99, done_s / dur)
                    # A couple of seconds are ready: the window can start playing.
                    if done_s >= min(2.5, dur * 0.5 if dur else 2.5):
                        job["playable"] = True
            p.wait()
            t.join(5)
            job.pop("proc", None)
            if job.get("cancel"):
                break
            if p.returncode == 0 and live.is_file() and live.stat().st_size > 0:
                job["encoded"] = True  # the live file is complete: stream() reads it to the end
                job["playable"] = True
                tmp = out.with_suffix(".part.mp4")
                r = subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", str(live),
                                    "-c", "copy", "-movflags", "+faststart", str(tmp)],
                                   capture_output=True, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
                try:
                    if r.returncode != 0 or tmp.stat().st_size == 0:
                        raise OSError(r.stderr.decode("utf-8", "replace").strip()[-300:] or "could not finish the copy")
                    os.replace(tmp, out)
                except OSError as e:
                    last_err = str(e)
                    break
                job.update(state="done", progress=1)
                self._remove(live)
                self._trim(keep=out)
                return
            last_err = (b"".join(err).decode("utf-8", "replace").strip().splitlines() or ["ffmpeg failed"])[-1]
            job["progress"] = 0
        self._remove(out.with_suffix(".part.mp4"))
        if job.get("cancel"):
            self._remove(live)
            job.update(state="cancelled", playable=False, progress=0)
            return
        job.update(state="error", error=last_err[:300], playable=False)

    def stream(self, pid, write):
        """Sends the copy that is still being made, as it grows. Returns False if there is none."""
        job = self.jobs.get(pid)
        if not job or not job.get("playable") or not job.get("live"):
            return False
        attempt = job.get("attempt")
        try:
            f = open(job["live"], "rb")
        except OSError:
            return False
        with f:
            idle = 0
            while True:
                chunk = f.read(256 * 1024)
                if chunk:
                    write(chunk)
                    idle = 0
                    continue
                if job.get("encoded") or job.get("attempt") != attempt or job.get("state") in ("error", "cancelled"):
                    return True
                idle += 1
                if idle > 1200:  # nothing new for 2 minutes
                    return True
                time.sleep(0.1)

    @staticmethod
    def _remove(f):
        try:
            os.unlink(f)
        except OSError:
            pass  # still open for streaming (Windows): _trim removes it later

    def _trim(self, keep=None):
        try:
            files = sorted((f for f in self.dir.glob("*.mp4") if not f.name.endswith((".part.mp4", ".live.mp4"))),
                           key=lambda f: f.stat().st_mtime, reverse=True)
        except OSError:
            return
        for f in self.dir.glob("*.live.mp4"):  # leftovers from finished conversions
            pid = f.name.split("-")[0]
            job = self.jobs.get(int(pid)) if pid.isdigit() else None
            if not job or job.get("state") != "running":
                self._remove(f)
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
