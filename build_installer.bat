@echo off
REM ---------------------------------------------------------------------------
REM  Builds installer\Output\Erabox-Setup-2.6.2.exe
REM  Needs (developer PC only, end users need nothing):
REM    - Python 3.10+  (python.org, tick "Add python.exe to PATH")
REM    - Inno Setup 6  (jrsoftware.org/isdl.php)
REM ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"

python -m pip install --upgrade pip || goto :fail
python -m pip install -r requirements.txt pyinstaller || goto :fail

REM Put Erabox's Desktop-app OAuth client JSON in google_client.json (never committed)
REM to build it in; without it, users load their own Google key.
set GCLIENT=
if exist google_client.json set GCLIENT=--add-data "google_client.json;."

REM The small ffmpeg.exe that plays iPhone (HEVC) videos: build it on Linux or WSL with
REM tools\build_ffmpeg.sh ffmpeg-bin, or copy ffmpeg-bin from a GitHub Actions run (artifact ffmpeg-win64).
set FFMPEG=
if exist ffmpeg-bin\ffmpeg.exe (
  set FFMPEG=--add-binary "ffmpeg-bin\ffmpeg.exe;." --add-data "ffmpeg-bin\ffmpeg-LICENSE.txt;."
) else (
  echo WARNING: ffmpeg-bin\ffmpeg.exe not found: iPhone HEVC videos won't play on PCs without the HEVC codec.
)

REM Face models for People (downloaded once, SHA-256 checked).
python -m pip install onnx || goto :fail
python tools\get_face_models.py models face-models-src || goto :fail

echo.
echo === Building Erabox.exe ===
python -m PyInstaller --noconfirm --clean --windowed --noupx --name Erabox ^
  --icon assets\erabox.ico ^
  --version-file version_info.txt ^
  --add-data "ui;ui" %GCLIENT% %FFMPEG% ^
  --add-data "models;models" --collect-binaries onnxruntime ^
  --collect-all pillow_heif ^
  --collect-submodules send2trash ^
  --collect-submodules webview ^
  erabox.py || goto :fail

set ISCC=
for /f "delims=" %%I in ('where iscc 2^>nul') do if not defined ISCC set ISCC="%%I"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set ISCC="%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo.
  echo Inno Setup 6 was not found.
  echo Install it with:  winget install JRSoftware.InnoSetup
  echo or download it from https://jrsoftware.org/isdl.php  then run this again.
  goto :fail
)
echo Using Inno Setup: %ISCC%

echo.
echo === Building the installer ===
%ISCC% installer\Erabox.iss || goto :fail

echo.
echo Done! Installer: %~dp0installer\Output\Erabox-Setup-2.6.2.exe
pause
exit /b 0

:fail
echo.
echo Build failed - see the messages above.
pause
exit /b 1
