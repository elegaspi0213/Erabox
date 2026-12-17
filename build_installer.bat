@echo off
REM ---------------------------------------------------------------------------
REM  Builds installer\Output\Erabox-Setup-2.4.10.exe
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

echo.
echo === Building Erabox.exe ===
python -m PyInstaller --noconfirm --clean --windowed --name Erabox ^
  --icon assets\erabox.ico ^
  --version-file version_info.txt ^
  --add-data "ui;ui" %GCLIENT% ^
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
echo Done! Installer: %~dp0installer\Output\Erabox-Setup-2.4.10.exe
pause
exit /b 0

:fail
echo.
echo Build failed - see the messages above.
pause
exit /b 1
