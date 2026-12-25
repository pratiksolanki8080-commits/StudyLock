; StudyLock Windows installer
#define AppName "StudyLock"
#define AppVersion "1.3.0-preview7"
#define AppPublisher "StudyLock"
#define AppExeName "StudyLock.exe"

[Setup]
AppId={{4B1B9EB2-A83C-4AF6-B4E5-8E5A2F36B8AB}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\StudyLock
DefaultGroupName=StudyLock
UninstallDisplayIcon={app}\{#AppExeName}
OutputDir=Output
OutputBaseFilename=StudyLockSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
SetupIconFile=..\assets\StudyLock.ico

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "..\dist\StudyLock.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\recovery\StudyLock-Emergency-Restore.ps1"; DestDir: "{app}\Recovery"; Flags: ignoreversion
Source: "..\dist\recovery\Run-StudyLock-Emergency-Restore.bat"; DestDir: "{app}\Recovery"; Flags: ignoreversion
Source: "..\dist\recovery\EMERGENCY-RESTORE-README.txt"; DestDir: "{app}\Recovery"; Flags: ignoreversion

[Icons]
Name: "{group}\StudyLock Demo"; Filename: "{app}\{#AppExeName}"; Parameters: "--demo"
Name: "{group}\StudyLock"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\StudyLock"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon
Name: "{group}\StudyLock Emergency Restore"; Filename: "{app}\Recovery\Run-StudyLock-Emergency-Restore.bat"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch StudyLock"; Flags: nowait postinstall skipifsilent
