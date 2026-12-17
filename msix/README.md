# Erabox on the Microsoft Store (MSIX)

Every build on GitHub Actions now makes two extra downloads (Actions > the run > Artifacts):

- **Erabox-Store-MSIX**: `Erabox-X.Y.Z.msix`, the file you upload in Partner Center. It's unsigned on purpose: the Store signs it.
- **Erabox-MSIX-test**: the same package signed with a throwaway test certificate, so you can try it on your PC first. Never upload this one.

The normal `Erabox-Setup.exe` installer and the website download are unchanged.

## 1. Connect the build to your Store listing (once)

In Partner Center open Erabox > **Product management > Product identity**. Copy three values into
GitHub: repository **Settings > Secrets and variables > Actions > Variables tab > New repository variable**.

| GitHub variable | Partner Center value |
|---|---|
| `MSIX_IDENTITY_NAME` | Package/Identity/Name |
| `MSIX_PUBLISHER` | Package/Identity/Publisher (starts with `CN=`) |
| `MSIX_PUBLISHER_DISPLAY_NAME` | Package/Properties/PublisherDisplayName |

Then rebuild (Actions > Build Windows installer > Run workflow, or the next push to main).
Without these the package uses a placeholder identity, which the Store refuses.

## 2. Test the Store package on your PC (optional, recommended)

1. Download and unzip **Erabox-MSIX-test**.
2. Double-click `Erabox-test-certificate.cer` > **Install Certificate** > **Local Machine** >
   **Place all certificates in the following store** > Browse > **Trusted People** > OK > Finish.
3. Uninstall the normal Erabox first if it's installed (Settings > Apps), so you're sure you're testing the Store version.
4. Double-click `Erabox-X.Y.Z-test.msix` > **Install**.
5. Check: the window opens, your library shows, the phone QR code works over Wi-Fi, a cable import works, and Google Drive sign-in works.

When you're done, uninstall it, and remove the test certificate (run `certlm.msc` > Trusted People > Certificates > delete "Erabox Test" or your publisher name).

## How the Store version differs from the .exe installer

- **Firewall:** the package declares an inbound rule for TCP 8765 to 8784 on **private** networks (same as the installer's rule). Windows adds it on install and removes it on uninstall.
- **Start at sign-in:** off by default. Turn it on in **Settings > Apps > Startup > Erabox** (or Task Manager > Startup apps). It starts Erabox minimized.
- **Library data:** Erabox still uses `%LOCALAPPDATA%\Erabox`, but Windows keeps new files the Store version writes there in the package's private folder, and deletes them when Erabox is uninstalled. Photos in `Pictures\Erabox` (or your chosen folder) are never touched.
- **Updates:** the Store updates the app. Bump the version as usual (`python bump_version.py X.Y.Z`), then upload the new `.msix` as a new submission.
- **WebView2:** needed as before. It's built into Windows 11 and current Windows 10.

Build locally on Windows (needs the Windows SDK): run `build_installer.bat` (or PyInstaller), then `python msix\build_msix.py`.
