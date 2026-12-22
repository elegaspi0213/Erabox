# Erabox 2.2

*Every era, kept.*

A Windows photo gallery that receives photos from your iPhone or Android phone over Wi-Fi,
helps you organize thousands of photos, and backs them up to Google Drive.

---

## For people using Erabox
1. Download **Erabox-Setup-2.7.0.exe** and run it.
2. Click through the setup. It adds Start Menu and desktop shortcuts, allows Erabox through the
   firewall on private Wi-Fi, and can start Erabox with Windows if you tick that box.
3. Uninstall it from **Settings → Apps** like any other app. Your photo files are never deleted.

> **"Windows protected your PC"?** Windows shows this for any new app that isn't code-signed yet.
> Click **More info → Run anyway**. See *Code signing* below to remove the warning.

### Upgrading from PhotoDrop
Erabox is the new name of PhotoDrop. Install Erabox over it. Setup removes the old PhotoDrop shortcuts,
program folder and firewall rule. On first start, Erabox moves your library, albums, favorites and
Google sign-in from `%LOCALAPPDATA%\PhotoDrop` to `%LOCALAPPDATA%\Erabox`, and renames your
**PhotoDrop** folder in Google Drive to **Erabox**. Nothing needs to be re-uploaded.

---

## For the developer: building the installer

### Option A: let GitHub build it (no tools on your PC)
1. Put this folder in a GitHub repository and push it.
2. GitHub Actions runs **Build Windows installer** automatically. Open the run under the
   **Actions** tab and download **Erabox-Setup** from *Artifacts*.
3. To publish a version for others, bump the version and push to main:
   `python bump_version.py 2.4.4`, then commit and push. GitHub sees the new version, tags it,
   publishes the installer under **Releases** and puts it on the website. Pushes that keep
   the same version only build. (Tagging by hand, or creating a release in GitHub, still works.)

### Option B: build on your PC
Install **Python 3.10+** (tick *Add to PATH*) and **Inno Setup 6**, then double-click
**`build_installer.bat`**. Output: `installer\Output\Erabox-Setup-2.7.0.exe`.

### Code signing (removes the SmartScreen warning)
Sign `dist\Erabox\Erabox.exe` and the setup file with a code-signing certificate:
- **Azure Trusted Signing**: the cheapest current option for individuals and small businesses (monthly fee).
- **OV/EV certificate** from a certificate authority (yearly fee).
Unsigned apps still work. Windows builds trust as more people install them.

---

## Features
| Area | What it does |
|---|---|
| **Browse** | Timeline by month and day (date taken), thumbnail size slider, full-screen viewer with details |
| **Find** | Search by name, date, month, year, camera, album or person |
| **Clean up** | Duplicates and look-alikes, screenshots, **Largest files**, Quick sort with the keyboard, Recycle Bin deletes |
| **Organize** | Albums, favorites, optional *Sort into folders* (Year / Month), which leaves folders you named alone unless you tick them, and can be undone |
| **Choose folders** | Pick which subfolders of a drive or folder Erabox reads, when you add it or later (right-click it in the sidebar) |
| **People** | Finds faces and groups each person's photos, like the People album on an iPhone. Name people, merge two groups by giving them the same name, hide strangers, take out wrong photos (*Not this person*), name faces from a photo's info panel, search by name. Runs entirely on the PC (YuNet + SFace with ONNX Runtime); nothing is uploaded |
| **Phone** | **Receive from phone**: QR code, iPhone or Android, same Wi-Fi. **Import with a USB cable** (Windows): pick whole years or months, skips photos already imported, needs no free space on the phone. Best for hundreds of photos |
| **Google Drive** | Back up selected photos or the whole library into `My Drive › Erabox › Year › Year-Month`; auto-upload photos received from your phone; resumes after interruptions |
| **Quick actions** | **Right-click** a photo (or a selection) for Favorite, Add to album, Upload to Drive, Show in folder, Sort into folders, Recycle Bin. **Drag across photos** to select them like on a phone. **Drag selected photos** onto an album, Favorites, Google Drive, or "Drop here: new album" in the sidebar |
| **Themes** | Dark, Light, Purple, Blue and Yellow: click the palette icon next to the Erabox logo |
| **Storage** | Library size, photos/videos/screenshots/favorites/albums, reclaimable duplicate space, free disk space per drive, Google Drive space, size by year; selection size in the selection bar |

## Google Drive setup
See **GOOGLE_DRIVE_SETUP.md**. You create one free "sign-in key" in Google Cloud (about 5 minutes) and load it in Erabox.

## Where data is kept
`%LOCALAPPDATA%\Erabox`: library index, albums, favorites, thumbnails, settings, and the Google sign-in
(encrypted with Windows' DPAPI so only your Windows account can read it). Photo files stay where they are.

## Files
| File | Purpose |
|---|---|
| `erabox.py` | App entry: window, gallery server (localhost only), phone receive server |
| `library.py` | Index, thumbnails, duplicates, albums, storage stats |
| `faces.py` | Face detection (YuNet) and faceprints (SFace) with ONNX Runtime |
| `people.py` | People: background face scan, grouping, naming, merging |
| `tools/get_face_models.py` | Downloads the face models (SHA-256 checked) into `models/` for the build |
| `cloud.py` | Google Drive sign-in and resumable uploads |
| `phone_usb.py` | Import from a phone over USB (Windows Shell via PowerShell, no extra packages) |
| `ui/` | The gallery interface and the phone upload page |
| `installer/Erabox.iss` | Inno Setup installer script |
| `build_installer.bat` | Local build: exe + installer |
| `.github/workflows/build-installer.yml` | Automatic installer build on GitHub |
