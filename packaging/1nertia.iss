; 1nertia — Inno Setup 6 (requires 6.4 or newer; get the latest from
; https://jrsoftware.org/isinfo.php — the "extractarchive" [Files] flag and
; the "full" ArchiveExtraction method used below were added in 6.4/6.5)
;
; Lives in packaging/, alongside 1nertia.spec and the two .bat files — one
; level below the project root (main.py, core/, ui/, etc.), hence the "..\"
; prefixes throughout [Files]/SetupIconFile/LicenseFile below.
;
; Compile this AFTER build.bat has finished and the standalone .zip has
; been attached to the GitHub release named after the version (v1.0.0). The
; compiler needs version.iss, which build.bat writes next to this file.
;
; ── Why no third-party download plugin ──────────────────────────────────────
; Older Inno Setup installers commonly used a third-party DLL (Inno Download
; Plugin / idp.dll) to download files with a progress bar. Since Inno Setup
; 6.4/6.5, this is no longer necessary: the [Files] section supports
; `Flags: download extractarchive` natively — Setup downloads AND extracts
; the archive itself, with its own built-in progress UI, no external DLL,
; maintained directly by Inno Setup's own author. That's what this script
; uses below.
;
; ── What changed vs the old embedded-exe installer ───────────────────────────
; - The standalone build (dist\1nertia\* from PyInstaller) is no longer bundled
;   directly. It's downloaded from GitHub as a single .zip and extracted straight
;   to {app} by Setup itself, ONLY if the "standalone" task is checked.
; - The Resolve bridge source (main.py, core/, ui/, presets/, etc.) is still
;   embedded exactly like before — it's small (plain .py/.json/.html) and
;   Resolve's embedded Python can't import from a frozen exe anyway. It is
;   only installed if "studio" or "free" is checked; someone who only wants
;   the standalone app never gets this copied into %appdata%\1nertia.
; - Three independent task checkboxes: standalone / studio / free.
; - If the standalone download fails, Setup shows its normal file error
;   dialog (Abort/Retry/Ignore). Choosing "Ignore" skips just that file and
;   continues installing everything else selected (Resolve integration is
;   embedded, so it never depends on this download at all).
; - The standalone .zip is verified against a SHA-256 (native "Hash:"
;   parameter, added in Inno Setup 6.5+) computed by build.bat at
;   build time. If the downloaded bytes don't match — corruption in
;   transit, or the file having been tampered with after publishing —
;   Setup treats it the same as a failed download (Abort/Retry/Ignore),
;   it will NOT silently install a mismatched file. The same hash is also
;   shown to the user on the Ready page so they can compare it by hand
;   against the value published in the release's changelog.

; Written by build.bat (release_info.py) from branding.json and the finished
; build: app name, version, publisher, links, and the size and hash of the
; standalone .zip. Run build.bat first.
#include "version.iss"

#define MyAppArch "x64"
#define ReleaseTag "v" + MyAppVersion
#define StandaloneZipName "1nertia-" + ReleaseTag + "-" + MyAppArch + "-standalone.zip"
; A GitHub release: <repo>/releases/download/<tag>/<file>
#define StandaloneZipURL DownloadBaseURL + "/" + ReleaseTag + "/" + StandaloneZipName

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MySupportURL}
DefaultDirName={autopf}\1nertia
DefaultGroupName=1nertia
OutputBaseFilename=1nertia-{#ReleaseTag}-{#MyAppArch}-Setup
OutputDir=installer
; Explicit 64-bit declaration — matches the "-x64" in the filename and
; ensures {autopf}/{app} resolve to the real 64-bit Program Files, not the
; x86 one, on 64-bit Windows.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/ultra64
SolidCompression=yes
CompressionThreads=auto
WizardStyle=modern
MinVersion=10.0
PrivilegesRequired=admin
; "full" is required to extract .zip (the default "basic" only handles .7z).
; Adds ~465 KB to the installer — negligible next to what it saves in
; not having to bundle the standalone build itself.
ArchiveExtraction=full

; Close 1nertia if it is running before install/update
CloseApplications=yes
CloseApplicationsFilter=1nertia.exe
RestartIfNeededByRun=no

; Icons — one level up since this .iss now lives in packaging/
SetupIconFile=..\app.ico
UninstallDisplayName={#MyAppName}

; License dialog
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Independent checkboxes — any combination is valid. A warning is shown if
; the user unchecks all three (see NextButtonClick below).
Name: "standalone"; Description: "Install standalone application (downloads 1nertia.exe from the release server)"; GroupDescription: "Components:"
Name: "studio";     Description: "DaVinci Resolve Studio integration (Workspace > Scripts > 1nertia, any page)"; GroupDescription: "Components:"
Name: "free";       Description: "DaVinci Resolve Free 21.0 or older (Fusion page > Scripts > Comp > 1nertia_Free)"; GroupDescription: "Components:"; Flags: unchecked
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional options:"

[Dirs]
; User data dir — never removed on uninstall (the [Code] handler asks the user)
Name: "{userappdata}\1nertia\themes";   Flags: uninsneveruninstall
Name: "{userappdata}\1nertia\presets";  Flags: uninsneveruninstall
Name: "{userappdata}\1nertia\language"; Flags: uninsneveruninstall

[Files]
; ── Standalone build → {app} ─────────────────────────────────────────────
; Downloaded from GitHub and extracted directly by Setup — no [Code] needed.
; DestName's .zip extension is how Setup knows which archive format to use.
Source: "{#StandaloneZipURL}"; DestDir: "{app}"; DestName: "{#StandaloneZipName}"; \
    ExternalSize: {#StandaloneExternalSize}; Hash: "{#StandaloneSHA256}"; Tasks: standalone; \
    Flags: external download extractarchive ignoreversion recursesubdirs createallsubdirs

; ── Resolve bridge source → %APPDATA%\1nertia ─────────────────────────────────
; Only installed if the Studio or Free integration is selected. Never touches
; the standalone install path — the standalone .exe is fully self-contained
; (PyInstaller onedir bundle) and does not need any of this at runtime.
Source: "..\main.py";              DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\bridge.py";            DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\1nertia_bridge.py";      DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\1nertia_Free.py";        DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\1nertia.lua";            DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\app.ico";            DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\branding.json";      DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
; Licence, credits and notices go wherever the program goes
Source: "..\LICENSE";            DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\FORK.md";            DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\THIRD-PARTY-NOTICES.md"; DestDir: "{userappdata}\1nertia"; Flags: ignoreversion; Tasks: studio or free
Source: "..\licenses\*.txt";     DestDir: "{userappdata}\1nertia\licenses"; Flags: ignoreversion; Tasks: studio or free

Source: "..\core\*.py";            DestDir: "{userappdata}\1nertia\core";     Flags: ignoreversion; Tasks: studio or free
Source: "..\ui\backend.py";        DestDir: "{userappdata}\1nertia\ui";       Flags: ignoreversion; Tasks: studio or free
Source: "..\ui\updates.py";        DestDir: "{userappdata}\1nertia\ui";       Flags: ignoreversion; Tasks: studio or free
Source: "..\ui\app.html";          DestDir: "{userappdata}\1nertia\ui";       Flags: ignoreversion; Tasks: studio or free
Source: "..\ui\dock.html";         DestDir: "{userappdata}\1nertia\ui";       Flags: ignoreversion; Tasks: studio or free
Source: "..\ui\Monaspace_Neon_Var.woff2"; DestDir: "{userappdata}\1nertia\ui"; Flags: ignoreversion; Tasks: studio or free

Source: "..\presets\*.json";       DestDir: "{userappdata}\1nertia\presets";  Flags: ignoreversion; Tasks: studio or free
Source: "..\language\*.json";      DestDir: "{userappdata}\1nertia\language"; Flags: ignoreversion; Tasks: studio or free
; Themes: onlyifdoesntexist — never overwrite user customizations
Source: "..\themes\*.json";        DestDir: "{userappdata}\1nertia\themes";   Flags: onlyifdoesntexist; Tasks: studio or free

[Icons]
Name: "{group}\1nertia";       Filename: "{app}\1nertia.exe"; Tasks: standalone
Name: "{userdesktop}\1nertia"; Filename: "{app}\1nertia.exe"; Tasks: standalone and desktopicon

[Run]
Filename: "{app}\1nertia.exe"; Description: "Launch 1nertia"; Flags: nowait postinstall skipifsilent; Tasks: standalone

[UninstallDelete]
; Remove the entire installation folder on uninstall
; (including files not originally placed by the installer)
Type: filesandordirs; Name: "{app}"

[Code]

var
  SessionId: String;
  MonolithicLogPath: String;
  SessionLogPath: String;

const
  MaxInstallSessionLogs = 10;

function LogTimestamp(): String;
begin
  Result := GetDateTimeString('yyyy-mm-dd hh:nn:ss', '-', ':');
end;

// Filenames are "<prefix>_yyyymmdd_hhnnss.log" — lexicographic sort on that
// suffix is identical to chronological order, so no date parsing needed.
procedure PruneOldInstallLogs(SessionsDir, Pattern: String);
var
  FindRec: TFindRec;
  Names: TStringList;
begin
  Names := TStringList.Create;
  try
    if FindFirst(SessionsDir + '\' + Pattern, FindRec) then
    begin
      try
        repeat
          Names.Add(FindRec.Name);
        until not FindNext(FindRec);
      finally
        FindClose(FindRec);
      end;
    end;
    Names.Sort;
    while Names.Count > MaxInstallSessionLogs - 1 do
    begin
      DeleteFile(SessionsDir + '\' + Names[0]);
      Names.Delete(0);
    end;
  finally
    Names.Free;
  end;
end;

// Best-effort: a logging failure must never stop the installer. Both
// SaveStringToFile and ForceDirectories fail silently (return False, no
// script exception), so no extra guarding is needed here.
procedure AppendInstallLog(Msg: String);
var
  Line: String;
begin
  Line := LogTimestamp() + ' [PID:iss] [INSTALLER] ' + Msg + #13#10;
  SaveStringToFile(MonolithicLogPath, Line, True);
  SaveStringToFile(SessionLogPath, Line, True);
end;

function InitializeSetup(): Boolean;
var
  LogDir, SessionsDir: String;
begin
  Result := True;
  SessionId := GetDateTimeString('yyyymmdd_hhnnss', #0, #0);
  LogDir := ExpandConstant('{%USERPROFILE%}\.1nertia');
  SessionsDir := LogDir + '\sessions';
  ForceDirectories(SessionsDir);
  PruneOldInstallLogs(SessionsDir, 'install_iss_*.log');
  MonolithicLogPath := LogDir + '\1nertia.log';
  SessionLogPath := SessionsDir + '\install_iss_' + SessionId + '.log';
  AppendInstallLog('=== INSTALLER SESSION START (Inno Setup) — 1nertia {#MyAppVersion} ===');
end;

// The uninstaller is a separate compiled executable — InitializeSetup above
// never runs for it, so the log path globals need their own setup here.
function InitializeUninstall(): Boolean;
var
  LogDir, SessionsDir: String;
begin
  Result := True;
  SessionId := GetDateTimeString('yyyymmdd_hhnnss', #0, #0);
  LogDir := ExpandConstant('{%USERPROFILE%}\.1nertia');
  SessionsDir := LogDir + '\sessions';
  ForceDirectories(SessionsDir);
  PruneOldInstallLogs(SessionsDir, 'uninstall_iss_*.log');
  MonolithicLogPath := LogDir + '\1nertia.log';
  SessionLogPath := SessionsDir + '\uninstall_iss_' + SessionId + '.log';
  AppendInstallLog('=== UNINSTALLER SESSION START (Inno Setup) — 1nertia {#MyAppVersion} ===');
end;

// Full transparency on the Ready page: what gets downloaded (and from
// where), its SHA-256 for manual comparison against the published
// changelog, and a plain-language account of what each selected component
// actually touches on disk. Nothing here is required for the install to
// work — it's purely so the user isn't taking anything on faith.
function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo,
  MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine + MemoTasksInfo;

  if IsTaskSelected('standalone') then
  begin
    Result := Result + NewLine + NewLine +
      'Standalone download:' + NewLine +
      Space + '{#StandaloneZipName}' + NewLine +
      Space + 'Source: GitHub Releases, {#MyAppURL}' + NewLine +
      Space + 'SHA-256: {#StandaloneSHA256}' + NewLine +
      Space + '(Setup verifies this automatically; compare it yourself' + NewLine +
      Space + 'against the value published in this version''s changelog' + NewLine +
      Space + 'if you want independent confirmation.)' + NewLine +
      Space + 'Extracted to the install folder you chose above.';
  end;

  if IsTaskSelected('studio') or IsTaskSelected('free') then
  begin
    Result := Result + NewLine + NewLine + 'DaVinci Resolve integration will:';
    Result := Result + NewLine + Space +
      'Copy 1nertia''s source files to %APPDATA%\1nertia (plain .py/.json/.html,' + NewLine +
      Space + 'not an executable).';
    if IsTaskSelected('studio') then
      Result := Result + NewLine + Space +
        'Copy 1nertia.lua into ...\Fusion\Scripts\Utility (Resolve''s own' + NewLine +
        Space + 'script folder) — this is what makes it appear under' + NewLine +
        Space + 'Workspace > Scripts > 1nertia.';
    if IsTaskSelected('free') then
      Result := Result + NewLine + Space +
        'Copy 1nertia_Free.py into ...\Fusion\Scripts\Comp — this is what' + NewLine +
        Space + 'makes it appear under the Fusion page''s Comp > Scripts menu.';
    Result := Result + NewLine + Space +
      'No registry changes, no other folders touched.';
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  // Gentle nudge if the user unchecked everything — not a hard block, since
  // they may legitimately just want to re-run one specific step later.
  if CurPageID = wpSelectTasks then
  begin
    AppendInstallLog('Tasks selected: standalone=' + IntToStr(Ord(IsTaskSelected('standalone'))) +
      ' studio=' + IntToStr(Ord(IsTaskSelected('studio'))) +
      ' free=' + IntToStr(Ord(IsTaskSelected('free'))) +
      ' desktopicon=' + IntToStr(Ord(IsTaskSelected('desktopicon'))));
    if (not IsTaskSelected('standalone')) and (not IsTaskSelected('studio')) and (not IsTaskSelected('free')) then
    begin
      if MsgBox('No components are selected, so this installer will not install anything.' + #13#10 +
                'Continue anyway?', mbConfirmation, MB_YESNO) = IDNO then
        Result := False;
    end;
  end;
end;

// After install: write 1nertia_path.txt to Resolve's Scripts folders and copy bridge files.
// Resolve's embedded Python reads 1nertia_path.txt to locate 1nertia's source.
procedure CurStepChanged(CurStep: TSetupStep);
var
  DataDir, UtilityDir, CompDir: String;
  UtilityDirExisted, CompDirExisted: Boolean;
begin
  if CurStep = ssPostInstall then
  begin
    DataDir := ExpandConstant('{userappdata}\1nertia');
    AppendInstallLog('ssPostInstall — DataDir=' + DataDir);

    // Studio bridge (Utility — any page, launches 1nertia.lua → python main.py)
    if IsTaskSelected('studio') then
    begin
      UtilityDir := ExpandConstant('{userappdata}\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility');
      UtilityDirExisted := DirExists(UtilityDir);
      AppendInstallLog('Studio: UtilityDir=' + UtilityDir + ' exists=' + IntToStr(Ord(UtilityDirExisted)));
      if UtilityDirExisted then
      begin
        if FileCopy(DataDir + '\1nertia.lua', UtilityDir + '\1nertia.lua', False) then
          AppendInstallLog('Studio: copied 1nertia.lua OK')
        else
          AppendInstallLog('Studio: FileCopy 1nertia.lua FAILED');
        if SaveStringToFile(UtilityDir + '\1nertia_path.txt', DataDir, False) then
          AppendInstallLog('Studio: wrote 1nertia_path.txt OK')
        else
          AppendInstallLog('Studio: write 1nertia_path.txt FAILED');
      end
      else
        AppendInstallLog('Studio: SKIPPED — UtilityDir did not exist, nothing copied');
    end;

    // Free bridge (Comp — Fusion page only, Resolve injects app directly)
    if IsTaskSelected('free') then
    begin
      CompDir := ExpandConstant('{userappdata}\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp');
      CompDirExisted := DirExists(CompDir);
      AppendInstallLog('Free: CompDir=' + CompDir + ' exists=' + IntToStr(Ord(CompDirExisted)));
      if CompDirExisted then
      begin
        if FileCopy(DataDir + '\1nertia_Free.py', CompDir + '\1nertia_Free.py', False) then
          AppendInstallLog('Free: copied 1nertia_Free.py OK')
        else
          AppendInstallLog('Free: FileCopy 1nertia_Free.py FAILED');
        if SaveStringToFile(CompDir + '\1nertia_path.txt', DataDir, False) then
          AppendInstallLog('Free: wrote 1nertia_path.txt OK')
        else
          AppendInstallLog('Free: write 1nertia_path.txt FAILED');
      end
      else
        AppendInstallLog('Free: SKIPPED — CompDir did not exist, nothing copied');
    end;

    AppendInstallLog('=== INSTALLER SESSION END ===');
  end;
end;

// After uninstall, ask the user whether to also delete their saved data
// (presets, themes, settings). The install folder is already removed by [UninstallDelete].
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    AppendInstallLog('=== UNINSTALL START ===');
    // Remove bridge files from Resolve's Scripts folders
    DeleteFile(ExpandConstant('{userappdata}\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\1nertia.lua'));
    DeleteFile(ExpandConstant('{userappdata}\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\1nertia_path.txt'));
    DeleteFile(ExpandConstant('{userappdata}\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\1nertia_Free.py'));
    DeleteFile(ExpandConstant('{userappdata}\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\1nertia_path.txt'));

    // Ask whether to delete user data
    DataDir := ExpandConstant('{userappdata}\1nertia');
    if DirExists(DataDir) then
    begin
      if MsgBox(
        '1nertia found saved user data at:' + #13#10 +
        DataDir + #13#10 + #13#10 +
        'This folder contains your presets, themes and settings.' + #13#10 +
        'Do you want to delete it as well?',
        mbConfirmation, MB_YESNO) = IDYES then
      begin
        AppendInstallLog('User data ERASED at ' + DataDir);
        DelTree(DataDir, True, True, True);
      end
      else
        AppendInstallLog('User data kept at ' + DataDir);
    end;
    AppendInstallLog('=== UNINSTALL END ===');
  end;
end;
