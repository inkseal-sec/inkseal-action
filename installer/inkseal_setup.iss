; INKSEAL Agent Standard Windows Installer (Inno Setup 6)
; Features: INKSEAL Logo, Choose Install Folder, Start Menu, Auto-Start, inkseal:// Protocol, Uninstaller

#define MyAppName "INKSEAL Agent"
#define MyAppVersion "2.3.0"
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
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=yes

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
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\inkseal.ico"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\inkseal.ico"; Tasks: desktopicon

[Registry]
; Register inkseal:// custom URL protocol (Zero Admin required via HKCU)
Root: HKCU; Subkey: "Software\Classes\inkseal"; ValueType: string; ValueName: ""; ValueData: "URL:INKSEAL Agent Protocol"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\inkseal"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\inkseal\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"",0"
Root: HKCU; Subkey: "Software\Classes\inkseal\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" --no-browser --uri ""%1"""
; Optional Auto-start with Windows
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "INKSEALAgent"; ValueData: """{app}\{#MyAppExeName}"" --no-browser"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--no-browser"; Description: "Launch INKSEAL Agent now and connect to tensofttech.com/inkseal"; Flags: nowait postinstall skipifsilent
