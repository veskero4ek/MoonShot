#define AppName "MoonShot"
#define AppExe "MoonShot.exe"
#define Bundle "..\dist\MoonShot"
#define BundleExe AddBackslash(SourcePath) + Bundle + "\" + AppExe
#define AppVersion GetStringFileInfo(BundleExe, "FileVersion")

[Setup]
AppId={{89490A98-EEB8-4AF3-94FA-EA9C6FD179F2}
AppName={#AppName}
AppVersion={#AppVersion}
VersionInfoVersion={#GetVersionNumbersString(BundleExe)}
VersionInfoProductName={#AppName}
DefaultDirName={localappdata}\Programs\MoonShot
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=..\dist\installer
OutputBaseFilename=MoonShot-Setup
SetupIconFile=..\assets\moonshot.ico
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
CloseApplicationsFilter=MoonShot.exe,MoonPixel.exe
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Bundle}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\MoonShot"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\MoonShot"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,MoonShot}"; Flags: nowait postinstall skipifsilent

[Code]
const
  StartupKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  StartupValue = 'MoonPixel';

procedure CurStepChanged(Step: TSetupStep);
var
  Value: String;
  OldExe: String;
begin
  if Step <> ssPostInstall then
    Exit;
  OldExe := ExpandConstant('{app}\MoonPixel.exe');
  if RegQueryStringValue(HKCU, StartupKey, StartupValue, Value) then
    if Pos(Lowercase(OldExe), Lowercase(Value)) > 0 then
      RegWriteStringValue(HKCU, StartupKey, StartupValue,
        '"' + ExpandConstant('{app}\{#AppExe}') + '" --tray');
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Value: String;
begin
  if (Step = usUninstall) and RegQueryStringValue(HKCU, StartupKey, StartupValue, Value) then
    if Pos(Lowercase(ExpandConstant('{app}\{#AppExe}')), Lowercase(Value)) > 0 then
      RegDeleteValue(HKCU, StartupKey, StartupValue);
end;
