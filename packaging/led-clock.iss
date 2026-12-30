; Windows installer, built from the PyInstaller output in dist\led-clock.
; Usage: iscc /DVersion=1.2.3 packaging\led-clock.iss
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
; Never change AppId: it is how upgrades find the installed version.
AppId={{6E0B1C52-7D0A-4B57-9C3E-2F4A8D51E7B9}
AppName=LED Clock
AppVersion={#Version}
AppPublisher=stevemeuse
AppPublisherURL=https://github.com/stevemeuse/led-clock
DefaultDirName={autopf}\LED Clock
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
UninstallDisplayIcon={app}\led-clock.exe
OutputDir=..\dist
OutputBaseFilename=led-clock-{#Version}-windows-x64-setup
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; Clear out libraries left by an older version before copying the new ones.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\led-clock\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\LED Clock"; Filename: "{app}\led-clock.exe"
Name: "{autodesktop}\LED Clock"; Filename: "{app}\led-clock.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\led-clock.exe"; Description: "{cm:LaunchProgram,LED Clock}"; Flags: nowait postinstall skipifsilent
