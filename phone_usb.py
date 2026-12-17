"""
Import photos from a phone plugged into this PC with a USB cable (Windows).

Why: when photos are picked in Safari on an iPhone, iOS first copies every one
into temporary storage on the phone. With hundreds of photos on a nearly full
phone that runs out of space and iOS silently cancels the whole pick. Reading
the phone over USB needs no free space on the phone and has no picker.

How: Windows shows a connected iPhone (or Android phone in File transfer mode)
under "This PC" as a portable device with a DCIM folder. There's no drive
letter, so we use the Windows Shell (Shell.Application) through PowerShell,
which every Windows 10/11 PC has: no extra Python packages needed.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from library import IMAGE_EXT, VIDEO_EXT

PS_SCRIPT = r"""
param([string]$Mode, [string]$JobFile)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
function Emit($o) { [Console]::Out.WriteLine(($o | ConvertTo-Json -Compress -Depth 4)); [Console]::Out.Flush() }
function Prop($item, $name) { try { return $item.ExtendedProperty($name) } catch { return $null } }

$sh = New-Object -ComObject Shell.Application

function Kids($folderItem) {
  $f = $null; try { $f = $folderItem.GetFolder } catch {}
  if ($null -eq $f) { return @() }
  $out = @(); try { foreach ($k in $f.Items()) { $out += $k } } catch {}
  return ,$out
}

# Devices: everything under This PC that isn't a disk, plus Windows' Portable Devices folder.
function Get-Devices {
  $seen = @{}; $out = @()
  foreach ($ns in @(17, 'shell:::{35786D3C-B075-49b9-88DD-029876E11C01}')) {
    $root = $null; try { $root = $sh.NameSpace($ns) } catch {}
    if ($null -eq $root) { continue }
    $items = @(); try { foreach ($i in $root.Items()) { $items += $i } } catch {}
    foreach ($dev in $items) {
      $fs = $false; try { $fs = [bool]$dev.IsFileSystem } catch {}
      if ($Mode -eq 'list') {
        $kn = @(); foreach ($k in (Kids $dev)) { $kn += [string]$k.Name; if ($kn.Count -ge 6) { break } }
        Emit @{ t = 'seen'; ns = [string]$ns; name = [string]$dev.Name; fs = $fs; kids = $kn }
      }
      if ($fs -or $seen.ContainsKey([string]$dev.Name)) { continue }
      $seen[[string]$dev.Name] = $true
      $out += $dev
    }
  }
  return ,$out
}

# Every device with a DCIM folder, either right inside it or inside one of its storages.
function Get-Dcims {
  $list = New-Object System.Collections.ArrayList
  foreach ($dev in (Get-Devices)) {
    $stores = Kids $dev
    $found = $false
    # Don't trust IsFolder here: phone storages and folders can report False. Opening them is the test.
    foreach ($x in $stores) {
      if ([string]$x.Name -eq 'DCIM') { $g = $null; try { $g = $x.GetFolder } catch {}; if ($g) { [void]$list.Add(@{ dev = $dev.Name; folder = $g }); $found = $true } }
    }
    foreach ($store in $stores) {
      if ($found) { continue }
      $inside = Kids $store
      if ($Mode -eq 'list') {
        $kn = @(); foreach ($k in $inside) { $f2 = $false; try { $f2 = [bool]$k.IsFolder } catch {}; $kn += ([string]$k.Name + $(if ($f2) { '/' } else { '' })); if ($kn.Count -ge 8) { break } }
        Emit @{ t = 'seen'; ns = 'storage'; name = ([string]$dev.Name + ' > ' + [string]$store.Name); fs = $false; kids = $kn }
      }
      foreach ($x in $inside) {
        if ([string]$x.Name -eq 'DCIM') { $g = $null; try { $g = $x.GetFolder } catch {}; if ($g) { [void]$list.Add(@{ dev = $dev.Name; folder = $g }); $found = $true } }
      }      # Some Windows setups show the iPhone's photo folders (202509_a, 100APPLE...) right in the
      # storage, with no DCIM folder in between: then the storage itself is the photo root.
      if (-not $found) {
        foreach ($x in $inside) {
          if ([string]$x.Name -match '^(\d{6}_|\d{3}APPLE|\d{3}CANON|\d{3}ANDRO)') {
            $g = $null; try { $g = $store.GetFolder } catch {}
            if ($g) { [void]$list.Add(@{ dev = $dev.Name; folder = $g }); $found = $true }
            break
          }
        }
      }
    }
    if (-not $found -and $stores.Count -eq 0 -and $Mode -eq 'list') { Emit @{ t = 'locked'; dev = $dev.Name } }
  }
  return ,$list
}

# Name is the display name, which drops the extension when Explorer hides extensions.
function File-Name($f) {
  $n = [string]$f.Name
  if ($n -notmatch '\.[A-Za-z0-9]{2,5}$') {
    $x = Prop $f 'System.FileName'
    if ($x) { $n = [string]$x }
    else { $e = Prop $f 'System.FileExtension'; if ($e) { $n = $n + [string]$e } }
  }
  return $n
}

if ($Mode -eq 'list') {
  # Signatures of folders read before ("dev|dir" -> sig). A folder whose list of names hasn't changed
  # is answered from Erabox's own record, skipping the slow per-file questions to the phone.
  $known = @{}
  if ($JobFile -and (Test-Path -LiteralPath $JobFile)) {
    try { $c = Get-Content -Raw -Encoding UTF8 $JobFile | ConvertFrom-Json; foreach ($p in $c.PSObject.Properties) { $known[$p.Name] = [string]$p.Value } } catch {}
  }
  $md5 = [Security.Cryptography.MD5]::Create()
  $dcims = Get-Dcims
  foreach ($d in $dcims) {
    Emit @{ t = 'device'; dev = $d.dev }
    foreach ($sub in $d.folder.Items()) {
      $sf = $null; try { $sf = $sub.GetFolder } catch {}
      if ($null -eq $sf) { continue }
      $items = @(); foreach ($f in $sf.Items()) { $items += $f }
      $names = @(); foreach ($f in $items) { $names += [string]$f.Name }
      $joined = (($names | Sort-Object -CaseSensitive) -join '/')
      $sig = [BitConverter]::ToString($md5.ComputeHash([Text.Encoding]::UTF8.GetBytes($joined))) + ':' + $names.Count
      $key = [string]$d.dev + '|' + [string]$sub.Name
      if ($known.ContainsKey($key) -and $known[$key] -eq $sig) {
        Emit @{ t = 'cached'; dev = $d.dev; dir = $sub.Name; sig = $sig }
        continue
      }
      foreach ($f in $items) {
        if ($f.IsFolder -and -not ([string]$f.Name -match '\.[A-Za-z0-9]{2,5}$')) { continue }
        $size = 0; try { $size = [int64]$f.Size } catch {}
        if (-not $size) { $s2 = Prop $f 'System.Size'; if ($s2) { $size = [int64]$s2 } }
        $dm = $null; try { $dm = [datetime]$f.ModifyDate } catch {}
        if (-not ($dm -is [datetime]) -or $dm.Year -lt 1990) { $dm = Prop $f 'System.DateModified' }
        $date = $null; $ts = $null
        if ($dm -is [datetime] -and $dm.Year -gt 1990) { $date = $dm.ToString('yyyy-MM-dd'); $ts = ([DateTimeOffset]$dm).ToUnixTimeSeconds() }
        Emit @{ t = 'file'; dev = $d.dev; dir = $sub.Name; name = (File-Name $f); size = $size; date = $date; ts = $ts }
      }
      Emit @{ t = 'dirdone'; dev = $d.dev; dir = $sub.Name; sig = $sig }
    }
  }
  Emit @{ t = 'end' }
  exit 0
}

if ($Mode -eq 'copy') {
  $job = Get-Content -Raw -Encoding UTF8 $JobFile | ConvertFrom-Json
  $dcims = Get-Dcims
  $whole = @{}; foreach ($w in @($job.whole)) { $whole[[string]$w] = $true }
  # Group the wanted items by phone folder, keeping their job index.
  $groups = [ordered]@{}
  for ($i = 0; $i -lt $job.items.Count; $i++) {
    $it = $job.items[$i]; $key = [string]$it.dev + '|' + [string]$it.dir
    if (-not $groups.Contains($key)) { $groups[$key] = New-Object System.Collections.ArrayList }
    [void]$groups[$key].Add($i)
  }
  $batch = 0
  # Copy one shell operation's worth of files into a fresh folder and report each file as it lands.
  # Shell copies them one after another, so a file that's unlocked and isn't the newest one is complete.
  function Watch-Batch($dest, $idxs) {
    $want = @{}; $stems = @{}
    foreach ($i in $idxs) {
      $n = [string]$job.items[$i].name; $want[$n.ToLower()] = $i
      $st = [IO.Path]::GetFileNameWithoutExtension($n).ToLower()
      if (-not $stems.ContainsKey($st)) { $stems[$st] = New-Object System.Collections.ArrayList }
      [void]$stems[$st].Add($i)
    }
    $done = @{}; $order = New-Object System.Collections.ArrayList; $lastLen = @{}
    $since = Get-Date
    while ($true) {
      Start-Sleep -Milliseconds 40
      $files = @(Get-ChildItem -LiteralPath $dest -File -ErrorAction SilentlyContinue)
      foreach ($f in $files) { if (-not $order.Contains($f.Name)) { [void]$order.Add($f.Name); $since = Get-Date } }
      foreach ($f in $files) {
        if ($done.ContainsKey($f.Name)) { continue }
        $len = $f.Length
        if ($lastLen[$f.Name] -ne $len) { $lastLen[$f.Name] = $len; $since = Get-Date }
        # Which wanted item is it? Same name, or same stem when the phone converted it (HEIC to JPG, MOV to MP4).
        $i = $null
        if ($want.ContainsKey($f.Name.ToLower())) { $i = $want[$f.Name.ToLower()] }
        else {
          $st = [IO.Path]::GetFileNameWithoutExtension($f.Name).ToLower()
          $vid = $f.Extension -match '^\.(mp4|mov|m4v)$'
          $media = $f.Extension -match '^\.(jpe?g|png|heic|heif|mp4|mov|m4v)$'
          if ($media -and $stems.ContainsKey($st)) {
            foreach ($c in $stems[$st]) {
              $cv = ([string]$job.items[$c].name) -match '\.(mp4|mov|m4v)$'
              if ($cv -eq $vid -and -not $done.ContainsValue($c)) { $i = $c; break }
            }
          }
        }
        $newest = ($order[$order.Count - 1] -eq $f.Name)
        $full = ($null -ne $i) -and ($len -ge [int64]$job.items[$i].size)
        $still = ((Get-Date) - $since).TotalSeconds -gt 0.6
        if ($len -le 0 -or -not ((-not $newest) -or $full -or $still)) { continue }
        try { $fs = [IO.File]::Open($f.FullName, 'Open', 'Read', 'None'); $fs.Close() } catch { continue }
        $done[$f.Name] = $i
        if ($null -ne $i) { Emit @{ t = 'done'; i = $i; path = $f.FullName } }
        else { Remove-Item -LiteralPath $f.FullName -ErrorAction SilentlyContinue }  # e.g. an .AAE edit file
        if ($null -eq $i) { $done[$f.Name] = -1 }
      }
      $got = @($done.Values | Where-Object { $_ -ge 0 }).Count
      if ($got -ge $idxs.Count) { break }
      $limit = $(if ($order.Count -eq 0) { 90 } else { 300 })  # nothing arrived at all: give up sooner
      if (((Get-Date) - $since).TotalSeconds -gt $limit) {
        foreach ($i in $idxs) { if (-not $done.ContainsValue($i)) { Emit @{ t = 'error'; i = $i; msg = 'Copy stalled. Is the phone still unlocked and plugged in?' } } }
        break
      }
    }
  }
  foreach ($key in $groups.Keys) {
    $idxs = @($groups[$key])
    $first = $job.items[$idxs[0]]
    try {
      $d = $dcims | Where-Object { $_.dev -eq $first.dev } | Select-Object -First 1
      if ($null -eq $d) { throw 'Phone not found. Is it still plugged in and unlocked?' }
      $sf = $null
      foreach ($sub in $d.folder.Items()) { if ([string]$sub.Name -eq [string]$first.dir) { try { $sf = $sub.GetFolder } catch {}; break } }
      if ($null -eq $sf) { throw 'This folder is no longer on the phone.' }
      $batch++
      $dest = Join-Path $job.dest ('b' + $batch)
      New-Item -ItemType Directory -Force -Path $dest | Out-Null
      Emit @{ t = 'start'; i = $idxs[0] }
      # 4 no progress window, 16 yes to all, 512 no folder prompt, 1024 no error window
      if ($whole.ContainsKey($key)) {
        # Every photo in this folder is wanted: one copy for the whole folder is far faster over USB.
        $sh.NameSpace($dest).CopyHere($sf.Items(), 1556)
        Watch-Batch $dest $idxs
      } else {
        $map = @{}; foreach ($f in $sf.Items()) { $map[(File-Name $f).ToLower()] = $f }
        foreach ($i in $idxs) {
          $src = $map[([string]$job.items[$i].name).ToLower()]
          if ($null -eq $src) { Emit @{ t = 'error'; i = $i; msg = 'This file is no longer on the phone.' }; continue }
          $batch++
          $one = Join-Path $job.dest ('b' + $batch)
          New-Item -ItemType Directory -Force -Path $one | Out-Null
          $sh.NameSpace($one).CopyHere($src, 1556)
          Watch-Batch $one @($i)
        }
      }
    } catch {
      $msg = [string]$_.Exception.Message
      foreach ($i in $idxs) { Emit @{ t = 'error'; i = $i; msg = $msg } }
    }
  }
  Emit @{ t = 'end' }
  exit 0
}
"""

MONTH_DIR = re.compile(r"^(\d{4})(\d{2})")  # iPhone DCIM folders look like 202307__


def _month(f):
    m = MONTH_DIR.match(f.get("dir") or "")
    if m and 1990 <= int(m.group(1)) <= 2100 and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(1)}-{m.group(2)}"
    d = f.get("date") or ""
    if re.match(r"^\d{4}-\d{2}", d):
        return d[:7]
    return "unknown"


def _key(f):
    return f"{f['dev']}|{f['dir']}|{f['name']}|{f['size']}"


def unique_path(folder: Path, name: str) -> Path:
    final = folder / name
    stem, suffix, i = final.stem, final.suffix, 1
    while final.exists():
        final = folder / f"{stem} ({i}){suffix}"
        i += 1
    return final


class UsbImport:
    def __init__(self, data_dir: Path, get_save_dir, on_saved, safe_name=lambda n: n):
        self.data_dir = Path(data_dir)
        self.get_save_dir = get_save_dir
        self.on_saved = on_saved
        self.safe_name = safe_name
        self.lock = threading.Lock()
        self.proc = None
        self.files = []
        self.cancelled = False
        self.state = {"stage": "idle"}
        self.registry_file = self.data_dir / "usb_imported.json"
        try:
            self.imported = set(json.loads(self.registry_file.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            self.imported = set()

    # ---- process plumbing (replaceable in tests) -----------------------
    def command(self, mode, job_file=""):
        script = self.data_dir / "usb-import.ps1"
        script.write_text(PS_SCRIPT, encoding="utf-8-sig")
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                "-File", str(script), mode, job_file]

    def _spawn(self, mode, job_file=""):
        flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        return subprocess.Popen(self.command(mode, job_file), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                stdin=subprocess.DEVNULL, creationflags=flags)

    def _lines(self, proc):
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("{"):
                continue
            try:
                yield json.loads(line)
            except ValueError:
                continue

    def _save_registry(self):
        try:
            tmp = self.registry_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(self.imported)), encoding="utf-8")
            os.replace(tmp, self.registry_file)
        except OSError:
            pass

    # ---- public API -----------------------------------------------------
    def public(self):
        with self.lock:
            st = dict(self.state)
        if st.get("stage") == "copying" and st.get("started"):
            st["elapsed"] = time.time() - st["started"]
        return st

    def busy(self):
        return self.state["stage"] in ("scanning", "copying")

    def scan(self):
        if self.busy():
            return
        if sys.platform != "win32" and type(self).command is UsbImport.command:
            self.state = {"stage": "error", "error": "USB import works on Windows only."}
            return
        self.state = {"stage": "scanning", "found": 0}
        self.cancelled = False
        threading.Thread(target=self._scan, daemon=True).start()

    def _scan(self):
        files, devices, locked, seen = [], [], [], []
        # Folder cache: "dev|dir" -> {"sig": ..., "files": [...]} from earlier reads of this phone.
        cache_file = self.data_dir / "usb_scan_cache.json"
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
        sigs = self.data_dir / "usb_scan_sigs.json"
        try:
            sigs.write_text(json.dumps({k: v.get("sig", "") for k, v in cache.items()}), encoding="utf-8")
        except OSError:
            pass
        pending, cached_dirs = {}, 0
        try:
            self.proc = proc = self._spawn("list", str(sigs))
            for ev in self._lines(proc):
                t = ev.get("t")
                if t == "device" and ev.get("dev") not in devices:
                    devices.append(ev["dev"])
                elif t == "seen":
                    k = ev.get("kids") or []
                    seen.append(f"{ev.get('name')}{' (disk/folder)' if ev.get('fs') else ''}"
                                f"{': ' + ', '.join(map(str, k)) if k else ': (nothing inside)'}")
                elif t == "locked":
                    locked.append(ev.get("dev") or "Phone")
                elif t == "file":
                    ext = os.path.splitext(ev.get("name") or "")[1].lower()
                    if ext in IMAGE_EXT or ext in VIDEO_EXT:
                        ev["size"] = int(ev.get("size") or 0)
                        ev["kind"] = "video" if ext in VIDEO_EXT else "photo"
                        files.append(ev)
                        pending.setdefault(f"{ev['dev']}|{ev['dir']}", []).append(
                            {k: ev.get(k) for k in ("name", "size", "date", "ts")})
                        if len(files) % 25 == 0:
                            with self.lock:
                                self.state["found"] = len(files)
                elif t == "dirdone":
                    key = f"{ev.get('dev')}|{ev.get('dir')}"
                    cache[key] = {"sig": ev.get("sig"), "files": pending.pop(key, [])}
                elif t == "cached":
                    key = f"{ev.get('dev')}|{ev.get('dir')}"
                    for c in (cache.get(key) or {}).get("files", []):
                        ext = os.path.splitext(c.get("name") or "")[1].lower()
                        files.append({**c, "t": "file", "dev": ev.get("dev"), "dir": ev.get("dir"),
                                      "kind": "video" if ext in VIDEO_EXT else "photo"})
                    cached_dirs += 1
                    with self.lock:
                        self.state["found"] = len(files)
            err = proc.stderr.read().decode("utf-8", "replace").strip()
            proc.wait()
            if devices:  # also after Cancel: a long first read is kept for next time
                try:
                    tmp = cache_file.with_suffix(".tmp")
                    tmp.write_text(json.dumps(cache), encoding="utf-8")
                    os.replace(tmp, cache_file)
                except OSError:
                    pass
        except FileNotFoundError:
            self.state = {"stage": "error", "error": "Windows PowerShell wasn't found on this PC."}
            return
        except Exception as e:  # noqa: BLE001
            self.state = {"stage": "error", "error": str(e)}
            return
        finally:
            self.proc = None
        if self.cancelled:
            self.state = {"stage": "idle"}
            return
        if not devices:
            if locked:
                msg = (f"Found {locked[0]}, but can't see its photos. Unlock the phone and tap Trust "
                       "(or Allow), then try again.")
            elif err:
                msg = "Couldn't read the phone: " + err.splitlines()[-1][:300]
            else:
                msg = "No phone found. Plug it in with a cable, unlock it and tap Trust, then try again."
            if err and locked:
                msg += " (" + err.splitlines()[-1][:200] + ")"
            self.state = {"stage": "error", "error": msg, "locked": bool(locked), "seen": seen[:40]}
            return
        for f in files:
            f["month"] = _month(f)
            f["imported"] = _key(f) in self.imported
        groups = {}
        for f in files:
            g = groups.setdefault(f["month"], {"month": f["month"], "count": 0, "bytes": 0,
                                               "new": 0, "new_bytes": 0, "videos": 0})
            g["count"] += 1
            g["bytes"] += f["size"]
            g["videos"] += f["kind"] == "video"
            if not f["imported"]:
                g["new"] += 1
                g["new_bytes"] += f["size"]
        self.files = files
        self.state = {"stage": "ready", "devices": devices, "total": len(files),
                      "groups": sorted(groups.values(), key=lambda g: g["month"], reverse=True)}

    def start(self, months, include_imported=False):
        if self.busy():
            raise ValueError("An import is already running.")
        months = set(months or [])
        todo = [f for f in self.files if f["month"] in months and (include_imported or not f["imported"])]
        if not todo:
            raise ValueError("Nothing new to import in the months you picked.")
        save_dir = Path(self.get_save_dir())
        save_dir.mkdir(parents=True, exist_ok=True)
        need = sum(f["size"] for f in todo)
        try:
            free = __import__("shutil").disk_usage(save_dir).free
            if free < need + 200 * 1024 * 1024:
                raise ValueError(f"Not enough space on this PC: need {need / 1e9:.1f} GB, "
                                 f"{free / 1e9:.1f} GB free.")
        except OSError:
            pass
        self.cancelled = False
        self.state = {"stage": "copying", "total": len(todo), "bytes": need, "copied": 0,
                      "copied_bytes": 0, "failed": 0, "current": "", "errors": [], "started": time.time()}
        threading.Thread(target=self._copy, args=(todo, save_dir), daemon=True).start()

    def _copy(self, todo, save_dir):
        staging = Path(tempfile.mkdtemp(prefix=".erabox-usb-", dir=save_dir))
        job = staging / "job.json"
        # Folders where every photo is wanted get copied in one go (much faster than file by file).
        want, have = {}, {}
        for f in todo:
            want.setdefault(f"{f['dev']}|{f['dir']}", set()).add(f["name"])
        for f in self.files:
            have.setdefault(f"{f['dev']}|{f['dir']}", set()).add(f["name"])
        # Off for now: a whole-folder copy made Windows show "The requested resource is in use" on a
        # real iPhone (2.4.5). File by file works; the PowerShell side still supports it if needed.
        whole = []
        job.write_text(json.dumps({"dest": str(staging), "whole": whole, "items": [
            {k: f[k] for k in ("dev", "dir", "name", "size")} for f in todo]}), encoding="utf-8")
        seen = set()
        try:
            self.proc = proc = self._spawn("copy", str(job))
            for ev in self._lines(proc):
                t, i = ev.get("t"), ev.get("i")
                if not isinstance(i, int) or not 0 <= i < len(todo):
                    continue
                f = todo[i]
                if t == "start":
                    with self.lock:
                        self.state["current"] = f["name"]
                elif t == "done":
                    seen.add(i)
                    with self.lock:
                        self.state["current"] = f["name"]
                    self._place(Path(ev.get("path", "")), f, save_dir)
                elif t == "error":
                    seen.add(i)
                    with self.lock:
                        self.state["failed"] += 1
                        if len(self.state["errors"]) < 20:
                            self.state["errors"].append(f"{f['name']}: {ev.get('msg', 'failed')}")
            err = proc.stderr.read().decode("utf-8", "replace").strip()
            proc.wait()
        except Exception as e:  # noqa: BLE001
            err = str(e)
        finally:
            self.proc = None
            self._save_registry()
            __import__("shutil").rmtree(staging, ignore_errors=True)
        with self.lock:
            missing = len(todo) - len(seen)
            if self.cancelled:
                self.state.update(stage="done", cancelled=True, current="")
                return
            if missing:
                self.state["failed"] += missing
                if err:
                    self.state["errors"].append(err.splitlines()[-1][:300])
            self.state.update(stage="done", current="")
        # Mark the scan so a second import of the same months only brings new ones.
        for f in todo:
            f["imported"] = _key(f) in self.imported

    def _place(self, tmp: Path, f, save_dir):
        try:
            # Use the copied file's own name: the phone may have converted it (IMG_1.HEIC -> IMG_1.JPG).
            final = unique_path(save_dir, self.safe_name(tmp.name or f["name"]))
            os.replace(tmp, final)
            if f.get("ts"):
                try:
                    os.utime(final, (float(f["ts"]), float(f["ts"])))
                except (ValueError, OSError, OverflowError):
                    pass
            self.imported.add(_key(f))
            with self.lock:
                self.state["copied"] += 1
                self.state["copied_bytes"] += f["size"]
            if len(self.imported) % 50 == 0:
                self._save_registry()
            self.on_saved(str(final))
        except OSError as e:
            with self.lock:
                self.state["failed"] += 1
                self.state["errors"].append(f"{f['name']}: {e}")

    def cancel(self):
        self.cancelled = True
        p = self.proc
        if p:
            try:
                p.kill()
            except OSError:
                pass
        if self.state["stage"] == "scanning":
            self.state = {"stage": "idle"}

    def reset(self):
        if not self.busy():
            self.state = {"stage": "idle"}
