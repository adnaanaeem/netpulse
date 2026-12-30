; Inno Setup script. Build the app first (pyinstaller netpulse.spec), then:  ISCC installer\netpulse.iss
#define AppName "NetPulse"
#ifndef AppVersion
  #define AppVersion "0.1.2"
#endif

[Setup]
AppId={{62E8FA9B-6AD1-4F5F-8299-578DF60D6C74}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=NetPulse contributors
AppPublisherURL=https://github.com/adnaanaeem/netpulse
AppSupportURL=https://github.com/adnaanaeem/netpulse/issues
DefaultDirName={autopf}\NetPulse
DefaultGroupName=NetPulse
; installs for the current user: no administrator rights needed
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\installer-out
OutputBaseFilename=NetPulse-Setup-{#AppVersion}
SetupIconFile=..\assets\netpulse.ico
UninstallDisplayIcon={app}\NetPulse.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\NetPulse\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\NetPulse"; Filename: "{app}\NetPulse.exe"; Comment: "Home network dashboard"
Name: "{group}\Uninstall NetPulse"; Filename: "{uninstallexe}"
Name: "{autodesktop}\NetPulse"; Filename: "{app}\NetPulse.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\NetPulse.exe"; Description: "Start NetPulse now"; Flags: nowait postinstall skipifsilent

[Code]
{ On uninstall, offer to remove the saved device list and settings (they live outside the program folder). }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
    if MsgBox('Also delete NetPulse''s saved device list and settings?' + #13#10 + #13#10 +
              'Choose No to keep them in case you reinstall.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{localappdata}\NetPulse'), True, True, True);
end;
