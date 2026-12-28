; INKSEAL Agent Standard Windows Installer (Inno Setup 6)
; Features: INKSEAL Logo, Choose Install Folder, Force-Remove Old Versions, Start Menu, Auto-Start, inkseal:// Protocol, Full Uninstaller

#define MyAppName "INKSEAL Agent"
#define MyAppVersion "2.5.0"
#define MyAppPublisher "INKSEAL Security (tensofttech.com)"
#define MyAppURL "https://tensofttech.com/inkseal/"
#define MyAppExeName "INKSEAL-Agent.exe"

[Setup]
AppId={{8F9D4A1E-4B2C-4E7A-9C3D-7E2F1A5B8C90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\INKSEAL
DefaultGroupName={#MyAppName}
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=INKSEAL-Agent-Setup
SetupIconFile=..\assets\inkseal.ico
WizardImageFile=..\assets\wizard_large.bmp
WizardSmallImageFile=..\assets\wizard_small.bmp
WizardStyle=modern
ShowLanguageDialog=yes
LanguageDetectionMethod=uilanguage
Compression=lzma2
SolidCompression=yes
Uninstallable=yes
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=yes
CloseApplicationsFilter=*.exe,*.py

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Additional icons:"
Name: "autostart"; Description: "Start INKSEAL Agent automatically with Windows (recommended for 1-click web scan)"; GroupDescription: "Background service:"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\inkseal.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Uninstall-INKSEAL-Agent.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\inkseal.ico"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"; IconFilename: "{app}\inkseal.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\inkseal.ico"; Tasks: desktopicon

[Registry]
; Register inkseal:// custom URL protocol (Zero Admin required via HKCU)
Root: HKCU; Subkey: "Software\Classes\inkseal"; ValueType: string; ValueName: ""; ValueData: "URL:INKSEAL Agent Protocol"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\inkseal"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\inkseal\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"",0"
Root: HKCU; Subkey: "Software\Classes\inkseal\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" --no-browser --uri ""%1"""
; Optional Auto-start with Windows
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "INKSEALAgent"; ValueData: """{app}\{#MyAppExeName}"" --no-browser"; Flags: uninsdeletevalue; Tasks: autostart

[UninstallDelete]
Type: files; Name: "{app}\agent.log"
Type: files; Name: "{app}\inkseal_bridge.py"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{localappdata}\INKSEAL"
Type: dirifempty; Name: "{app}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--no-browser"; Description: "Launch INKSEAL Agent v{#MyAppVersion} now and connect to tensofttech.com/inkseal"; Flags: nowait postinstall skipifsilent

[Code]
procedure ForceStopAndCleanOld(RemoveAllFiles: Boolean);
var
  ResultCode: Integer;
  CmdArgs: String;
  OldDir: String;
begin
  { 1. Kill any running INKSEAL-Agent.exe, port 47821 listener, or pythonw/python running inkseal_bridge.py }
  CmdArgs := '/c taskkill /F /IM INKSEAL-Agent.exe >nul 2>&1 & ' +
             'for /f "tokens=5" %a in (''netstat -ano 2^>nul ^| findstr ":47821 " ^| findstr "LISTENING"'') do taskkill /F /PID %a >nul 2>&1';
  Exec('cmd.exe', CmdArgs, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);

  Exec('powershell.exe',
       '-NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like ''*inkseal_bridge*'' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"',
       '', SW_HIDE, ewWaitUntilTerminated, ResultCode);

  { 2. Remove legacy HKCU registry keys so stale v2.3.x pythonw paths never persist }
  RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\inkseal');
  RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'INKSEALAgent');

  { 3. Force delete old legacy script/log/exe files from %LOCALAPPDATA%\INKSEAL }
  OldDir := ExpandConstant('{localappdata}\INKSEAL');
  if DirExists(OldDir) then
  begin
    DeleteFile(OldDir + '\inkseal_bridge.py');
    DeleteFile(OldDir + '\agent.log');
    DeleteFile(OldDir + '\INKSEAL-Agent.exe');
    if RemoveAllFiles then
      DelTree(OldDir, True, True, True);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
  begin
    ForceStopAndCleanOld(True);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    ForceStopAndCleanOld(False);
  end;
end;
