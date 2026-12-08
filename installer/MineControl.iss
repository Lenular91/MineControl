; MineControl - Windows installer (Inno Setup 6), ADR 0029.
; Built by installer\build_installer.py, which passes AppVersion and SourceDir.
; User data (%LOCALAPPDATA%\MineControl) is never touched by an install or an
; update; the uninstaller deletes it only if the user says so (default: keep).

#ifndef AppVersion
  #error AppVersion is required (run scripts\build-installer.cmd)
#endif
#ifndef SourceDir
  #define SourceDir "build\MineControl"
#endif

[Setup]
; Never change AppId: updates and uninstall find the installed copy through it.
AppId={{67ACC09E-F23B-4D98-9D0D-959573525A66}
AppName=MineControl
AppVersion={#AppVersion}
AppVerName=MineControl {#AppVersion}
AppPublisher=MineControl
DefaultDirName={autopf}\MineControl
DefaultGroupName=MineControl
DisableProgramGroupPage=yes
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Same mutex as the tray launcher: setup asks to quit MineControl first, so
; the servers are stopped cleanly by MineControl itself, never killed.
AppMutex=Local\MineControl.Tray
CloseApplications=no
SetupIconFile={#SourceDir}\MineControl.ico
UninstallDisplayIcon={app}\MineControl.ico
UninstallDisplayName=MineControl
OutputBaseFilename=MineControl-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le bureau"; GroupDescription: "Raccourcis :"; Flags: unchecked

[InstallDelete]
; An update replaces the program files entirely (no stale modules).
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\frontend"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\MineControl"; Filename: "{app}\python\pythonw.exe"; Parameters: "-m minecontrol.tray"; WorkingDir: "{app}"; IconFilename: "{app}\MineControl.ico"; Comment: "Gérer vos serveurs Minecraft"
Name: "{autodesktop}\MineControl"; Filename: "{app}\python\pythonw.exe"; Parameters: "-m minecontrol.tray"; WorkingDir: "{app}"; IconFilename: "{app}\MineControl.ico"; Comment: "Gérer vos serveurs Minecraft"; Tasks: desktopicon

[Registry]
; « Démarrer avec Windows » is set from the tray menu; the uninstaller removes it.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "MineControl"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-m minecontrol.tray"; WorkingDir: "{app}"; Description: "Lancer MineControl"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; Only the program folder: compiled files left by Python.
Type: filesandordirs; Name: "{app}"

[Code]
const
  DataQuestion =
    'Effacer aussi vos serveurs, mondes et sauvegardes ?' + #13#10#13#10 +
    'Dossier : %s' + #13#10#13#10 +
    'Attention : cette suppression est définitive. Choisissez « Non » pour les garder ' +
    '(une réinstallation de MineControl les retrouvera).';

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep <> usPostUninstall then
    exit;
  DataDir := ExpandConstant('{localappdata}\MineControl');
  if not DirExists(DataDir) then
    exit;
  { Default answer, and the answer of a silent uninstall: No (keep the data). }
  if SuppressibleMsgBox(Format(DataQuestion, [DataDir]), mbConfirmation,
       MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
    DelTree(DataDir, True, True, True);
end;
