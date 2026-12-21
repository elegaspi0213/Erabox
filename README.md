# Erabox

*Every era, kept.*

**Erabox frees up space on your iPhone.** Move the old photos and videos you've forgotten about off
your phone and onto your Windows PC, organize them, and back them up to Google Drive.

Erabox is free, with no ads and no account. It is open source under the GPL-3.0 and is kept going by donations.

**Download:** [erabox.app](https://www.erabox.app) · **Releases:** [GitHub Releases](../../releases)

---

## What it does
| Area | What it does |
|---|---|
| **Import from your phone** | **USB cable** (Windows): pick whole years or months, skips photos already imported, needs no free space on the phone. Best for big batches. **Wi-Fi**: scan a QR code on your iPhone or Android, no app needed on the phone |
| **Browse** | Timeline by month and day (date taken), thumbnail size slider, full-screen viewer with details. iPhone HEVC videos play without a paid codec |
| **Find** | Search by name, date, month, year, camera, album or person |
| **Clean up** | Duplicates and look-alikes, screenshots, largest files, Quick sort with the keyboard, Recycle Bin deletes |
| **Organize** | Albums, favorites, optional *Sort into folders* (Year / Month) |
| **People** | Finds faces and groups each person's photos, like the People album on an iPhone. Name, merge and hide people, and search by name. Runs entirely on your PC; nothing is uploaded |
| **Google Drive** | Back up selected photos or the whole library into `My Drive › Erabox › Year › Year-Month`; auto-upload photos received from your phone; resumes after interruptions |
| **Quick actions** | Right-click a photo (or a selection), drag across photos to select them, drag selected photos onto an album, Favorites or Google Drive |
| **Themes** | Dark, Light, Purple, Blue and Yellow |
| **Storage** | Library size, reclaimable duplicate space, free disk space per drive, Google Drive space, size by year |

Erabox copies from your phone. It never deletes anything on the phone.

## Install
1. Download **Erabox-Setup.exe** from [erabox.app](https://www.erabox.app) or [Releases](../../releases) and run it.
2. Setup adds Start Menu and desktop shortcuts, allows Erabox through the firewall on private Wi-Fi,
   and can start Erabox with Windows if you tick that box.
3. Uninstall it from **Settings → Apps** like any other app. Your photo files are never deleted.

> **"Windows protected your PC"?** Windows shows this for any new app that isn't code-signed yet.
> Click **More info → Run anyway**.

## Privacy
Your photos stay on your PC and in your own Google Drive. The app has no server of its own and sends
nothing anywhere else, with no analytics. Google Drive access uses the `drive.file` scope, so Erabox can only see the files it created.
The sign-in is stored encrypted with Windows DPAPI. Full policy: [erabox.app/privacy](https://www.erabox.app/privacy).

Data lives in `%LOCALAPPDATA%\Erabox` (library index, albums, favorites, thumbnails, settings, sign-in).
Photo files stay where they are.

## Support Erabox
Erabox is free. If it saved your phone's storage, you can
[buy me a coffee](https://buymeacoffee.com/erabox) or use GCash (the coffee icon in the app).

---

## Building from source
Everything below is for developers. To just use Erabox, [download the installer](https://www.erabox.app).

Erabox is a Python app (pywebview) with an HTML/JS interface. It is made for **Windows 10 and 11**.
It also starts on macOS and Linux for development, but USB import and the encrypted sign-in are Windows-only.

### What you need
- **Python 3.12** from [python.org](https://www.python.org/downloads/) (3.10 or newer works). In the installer, tick **Add python.exe to PATH**.
- **Git** from [git-scm.com](https://git-scm.com), or use **Code → Download ZIP** on GitHub and unzip it.
- To make the installer: **Inno Setup 6**. In a terminal: `winget install JRSoftware.InnoSetup`

### 1. Get the code
Open **PowerShell** or **Command Prompt**:
```
git clone https://github.com/elegaspi0213/erabox.git
cd erabox
```

### 2. Run it from source
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python erabox.py
```
The Erabox window opens. Other ways to start it:
- `python erabox.py --browser` opens it in your web browser instead of its own window.
- `python erabox.py --no-open` only prints the address (handy for testing).

Good to know when running from source:
- It uses the same data folder as an installed Erabox (`%LOCALAPPDATA%\Erabox`). To keep a test library separate,
  run `set LOCALAPPDATA=C:\temp\erabox-test` in the same Command Prompt first.
- The first time a phone connects over Wi-Fi, Windows asks whether to allow **Python** on the network.
  Allow it on **private networks**. (The installer adds this rule for you.)
- iPhone HEVC videos play only if ffmpeg is on your PATH or `ERABOX_FFMPEG` points to `ffmpeg.exe`.
- **People** needs the face models once: `pip install onnx`, then `python tools\get_face_models.py models`
  (downloads about 40 MB from the OpenCV Zoo and checks each file's SHA-256).
- Google Drive needs a sign-in key: see *Google Drive in your own build* below.

On macOS or Linux use `source .venv/bin/activate`. pywebview may need extra system packages there
(see [pywebview's install guide](https://pywebview.flowrl.com/guide/installation.html)); `--browser` always works.

### 3. Make the installer (Windows)
With Python and Inno Setup installed, double-click **`build_installer.bat`** (or run it from the `erabox` folder).
It installs the Python packages and PyInstaller, downloads the face models, builds `dist\Erabox\Erabox.exe`, then packs it into
**`installer\Output\Erabox-Setup-<version>.exe`**. Run that file to install Erabox like any user would.

Optional extras the script picks up if they're there:
- **`ffmpeg-bin\ffmpeg.exe`** plays iPhone HEVC videos on PCs without Microsoft's paid HEVC codec. Without it the
  build still works and prints a warning. Build it on Linux or WSL with `tools/build_ffmpeg.sh ffmpeg-bin`
  (needs `sudo apt-get install mingw-w64 nasm`), or download the **ffmpeg-win64** artifact from a GitHub Actions run.
- **`google_client.json`** builds a Google sign-in key into the app (see below).

### Or let GitHub build it
Fork the repository and turn on Actions in your fork (**Actions** tab). GitHub Actions (**Build Windows installer**) runs on every push to `main`. Open the run under
the **Actions** tab and download **Erabox-Setup** from *Artifacts*. No tools needed on your PC.

### Google Drive in your own build
The official installer includes Erabox's Google sign-in key. That key is not in this repository, so your own
build asks for one. Either load your key in the app (steps in [GOOGLE_DRIVE_SETUP.md](GOOGLE_DRIVE_SETUP.md)), or save
your Desktop-app OAuth client JSON as `google_client.json` next to `erabox.py`: running from source picks it up,
and `build_installer.bat` builds it in. It is gitignored, so it won't be committed by accident.

### Project layout
| File | Purpose |
|---|---|
| `erabox.py` | App entry: window, gallery server (localhost only), phone receive server |
| `library.py` | Index, thumbnails, duplicates, albums, storage stats |
| `faces.py`, `people.py` | People: face detection (YuNet) and faceprints (SFace) with ONNX Runtime, grouping and naming |
| `cloud.py` | Google Drive sign-in (PKCE) and resumable uploads |
| `phone_usb.py` | Import from a phone over USB (Windows Shell via PowerShell, no extra packages) |
| `video.py` | Converts videos Windows can't play (HEVC) to H.264 with the bundled ffmpeg |
| `ui/` | The gallery interface and the phone upload page |
| `installer/Erabox.iss` | Inno Setup installer script |
| `build_installer.bat` | Local build: exe + installer |
| `tools/build_ffmpeg.sh` | Builds the LGPL-only ffmpeg that the installer bundles |
| `tools/get_face_models.py` | Downloads the face models (SHA-256 checked) into `models/` |
| `msix/` | Microsoft Store package |
| `website/` | The [erabox.app](https://www.erabox.app) website (static, deployed on Vercel) |
| `.github/workflows/build-installer.yml` | Builds the installer on GitHub Actions and publishes releases |

### Releasing (maintainer)
`python bump_version.py X.Y.Z`, commit and push to `main`. The workflow tags the version, publishes the
GitHub Release and puts the installer on the website.

## Contributing
Bug reports and ideas are welcome in [Issues](../../issues). For bigger changes, open an issue first so
we can talk about it.

## License
Erabox is free software: you can redistribute it and/or modify it under the terms of the
**GNU General Public License version 3** ([LICENSE](LICENSE)). Anyone who shares a modified Erabox must
share its source code under the same license.

The name "Erabox" and the Erabox logo identify the official app. Please give a modified version a different
name and icon so people aren't confused about where it came from.

### Third-party software in the installer
- [ffmpeg](https://ffmpeg.org): LGPL 2.1 or later (built without GPL parts by `tools/build_ffmpeg.sh`)
- [pywebview](https://github.com/r0x0r/pywebview): BSD 3-Clause
- [Pillow](https://python-pillow.org): MIT-CMU
- [pillow-heif](https://github.com/bigcat88/pillow_heif): BSD 3-Clause, bundling libheif and libde265 (LGPL 3) and x265 (GPL 2 or later)
- [Send2Trash](https://github.com/arsenetar/send2trash): BSD 3-Clause
- [qrcode](https://github.com/lincolnloop/python-qrcode): BSD
- [ONNX Runtime](https://github.com/microsoft/onnxruntime): MIT
- [NumPy](https://numpy.org): BSD 3-Clause
- Face models from the [OpenCV Zoo](https://github.com/opencv/opencv_zoo): YuNet (MIT) and SFace (Apache 2.0)
