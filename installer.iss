#define MyAppName "Vedananya Typing Master"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Vedananya Infotech Academy"
#define MyAppExeName "VedananyaTypingMaster.exe"

[Setup]
AppId={{E8A1F2C3-2C55-4B5D-90A8-7E2D4A1A0001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Vedananya Typing Master
DefaultGroupName=Vedananya Typing Master
OutputDir=Output
OutputBaseFilename=VedananyaTypingMaster_Setup
SetupIconFile=assets\vedananya_app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
Source: "dist\VedananyaTypingMaster\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Vedananya Typing Master"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Vedananya Typing Master"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Permit classroom traffic only on private Windows network profiles.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Vedananya Typing Master LAN"" dir=in action=allow protocol=TCP localport=8765 profile=private"; Flags: runhidden
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Vedananya Typing Master"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Vedananya Typing Master LAN"""; Flags: runhidden
