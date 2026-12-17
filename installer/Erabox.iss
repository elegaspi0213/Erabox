; Erabox installer (Inno Setup 6)
; Build: run build_installer.bat, or let GitHub Actions build it (.github/workflows/build-installer.yml)

#define AppName "Erabox"
#ifndef AppVersion
  #define AppVersion "2.5.2"
#endif
#define AppPublisher "Erabox"
#define AppExe "Erabox.exe"
#define AppURL "https://www.erabox.app"

[Setup]
; Keep this AppId the same in every version, so new versions upgrade the old one in place.
AppId={{85349910-7841-486D-92EF-49BDACC3347B}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
AppComments=Photo gallery that receives photos from your phone over Wi-Fi
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=Output
OutputBaseFilename=Erabox-Setup-{#AppVersion}
SetupIconFile=..\assets\erabox.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
; Admin rights are needed once, to install into Program Files and allow Erabox through
; the Windows Firewall on private networks (so phones can connect without a firewall popup).
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
; Erabox used to be called PhotoDrop: install fresh into "Program Files\Erabox" instead of the old folder.
UsePreviousAppDir=no
UsePreviousGroup=no
RestartApplications=no
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} Setup
VersionInfoCompany={#AppPublisher}
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}
VersionInfoCopyright=Copyright (C) 2026 {#AppPublisher}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start Erabox when I sign in to Windows (so phones can send any time)"; GroupDescription: "Options:"; Flags: unchecked

[InstallDelete]
; Clean up the old PhotoDrop install (same app, old name). Your photos and library are not touched.
Type: filesandordirs; Name: "{autopf}\PhotoDrop"
Type: files; Name: "{autoprograms}\PhotoDrop.lnk"
Type: files; Name: "{autodesktop}\PhotoDrop.lnk"
Type: files; Name: "{userstartup}\PhotoDrop.lnk"

[Files]
Source: "..\dist\Erabox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; Parameters: "--minimized"; Tasks: startup

[Run]
; Replace any older rule, then allow incoming connections on PRIVATE networks only.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PhotoDrop"""; Flags: runhidden; StatusMsg: "Configuring Windows Firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#AppName}"""; Flags: runhidden; StatusMsg: "Configuring Windows Firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""{#AppName}"" dir=in action=allow program=""{app}\{#AppExe}"" enable=yes profile=private"; Flags: runhidden; StatusMsg: "Allowing Erabox on private Wi-Fi networks..."
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#AppName}"""; Flags: runhidden; RunOnceId: "RemoveFirewallRule"

[Code]
// Erabox's window needs Microsoft Edge WebView2 (built into Windows 11 and up-to-date Windows 10).
function WebView2Installed(): Boolean;
var
  v: String;
begin
  Result :=
    RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) or
    RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) or
    RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v);
  if Result then Result := (v <> '') and (v <> '0.0.0.0');
end;

function InitializeSetup(): Boolean;
var
  ErrCode: Integer;
begin
  Result := True;
  if not WebView2Installed() then
  begin
    if MsgBox('Erabox needs the Microsoft Edge WebView2 Runtime, which is missing on this PC.' + #13#10#13#10 +
              'Open the Microsoft download page now? (Install the "Evergreen Bootstrapper", then run this setup again.)',
              mbConfirmation, MB_YESNO) = IDYES then
      ShellExec('open', 'https://developer.microsoft.com/microsoft-edge/webview2/', '', '', SW_SHOWNORMAL, ewNoWait, ErrCode);
    Result := False;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    if MsgBox('Also remove Erabox''s library data (albums, favorites, thumbnails and Google Drive sign-in)?' + #13#10#13#10 +
              'Your photo files are NOT deleted either way.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{localappdata}\Erabox'), True, True, True);
  end;
end;
