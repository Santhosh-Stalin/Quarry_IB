; IB Question Quarry installer (Inno Setup 6). Build with installer\build.ps1, which stages the
; bundled Python in installer\build\python and then compiles this script to installer\output\QuarrySetup.exe.
; build.ps1 -NoData compiles the system-only edition (QuarrySetup-System.exe): no question bank, no papers, no IB guides.

[Setup]
AppId={{6B0C1C6E-4F0B-4B1E-9C77-5A1E5C0A51B1}
AppName=IB Question Quarry
AppVersion=1.1.1
AppPublisher=Quarry
DefaultDirName={autopf}\Quarry
DisableProgramGroupPage=yes
DisableReadyPage=no
PrivilegesRequired=lowest
OutputDir=output
#ifdef NoData
OutputBaseFilename=QuarrySetup-System
#else
OutputBaseFilename=QuarrySetup
#endif
Compression=lzma2/fast
SolidCompression=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayName=IB Question Quarry
CloseApplications=no

[Files]
; the question bank and the server
Source: "..\server\*"; DestDir: "{app}\server"; Excludes: "__pycache__,*.pyc,progress.json"; Flags: recursesubdirs ignoreversion
Source: "..\taxonomy\*"; DestDir: "{app}\taxonomy"; Excludes: "__pycache__,*.pyc"; Flags: recursesubdirs ignoreversion
#ifndef NoData
Source: "..\data\*"; DestDir: "{app}\data"; Excludes: "__pycache__,*.pyc,tag_sheets,.claim,.attempts,.failed"; Flags: recursesubdirs ignoreversion
#endif
; tools for adding more papers, and the original papers
Source: "..\pipeline\*"; DestDir: "{app}\pipeline"; Excludes: "__pycache__,*.pyc"; Flags: recursesubdirs ignoreversion
Source: "..\.claude\commands\*"; DestDir: "{app}\.claude\commands"; Flags: recursesubdirs ignoreversion
#ifndef NoData
Source: "..\Test papers\*"; DestDir: "{app}\Test papers"; Excludes: "physics_hl_c1_c3_c5_20min.pdf"; Flags: recursesubdirs ignoreversion
Source: "..\Physics, 2025.pdf"; DestDir: "{app}"; Flags: ignoreversion
#endif
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
; private copy of Python with the packages, so nothing else needs installing
Source: "build\python\*"; DestDir: "{app}\python"; Flags: recursesubdirs ignoreversion
Source: "register_claude.py"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "host_setup.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion

[Dirs]
; fresh, empty folders for this user (worksheets and logs are not copied from the build PC)
Name: "{app}\worksheets"
Name: "{app}\logs"
Name: "{app}\data_pending"
Name: "{app}\data"
Name: "{app}\imports"

[Icons]
Name: "{autoprograms}\Add papers to Quarry"; Filename: "{app}\python\python.exe"; Parameters: """{app}\pipeline\quarry_import.py"""; WorkingDir: "{app}"; Comment: "Add your own IB papers to Quarry"
Name: "{autoprograms}\Quarry worksheets"; Filename: "{app}\worksheets"
Name: "{autoprograms}\Uninstall Quarry"; Filename: "{uninstallexe}"

[Run]
Filename: "notepad.exe"; Parameters: """{app}\connector-info.txt"""; Description: "Show the connector address and token"; Flags: postinstall nowait skipifsilent; Check: HostWorked

[UninstallDelete]
Type: files; Name: "{app}\ChatGPT-setup.txt"
Type: files; Name: "{app}\progress.json"
Type: files; Name: "{app}\.env"
Type: files; Name: "{app}\connector-info.txt"
Type: filesandordirs; Name: "{app}\worksheets"
Type: filesandordirs; Name: "{app}\imports"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\python"

[Code]
var
  AppPage: TInputOptionWizardPage;
  ChatGPTPage: TWizardPage;
  ChatGPTMemo: TNewMemo;
  ClaudeResult: Integer;
  ClaudeTried: Boolean;
  HostResult: Integer;
  HostTried: Boolean;
  HostPreset: Boolean;

function ChatGPTSteps(): String;
var
  A: String;
begin
  A := WizardDirValue;
  Result :=
    'Connect Quarry to ChatGPT' + #13#10 +
    '' + #13#10 +
    '1. In ChatGPT, open the screen called "Connect to a custom MCP" (it is under the app''s' + #13#10 +
    '   connectors / developer settings; the menu names change between versions).' + #13#10 +
    '2. Choose the type STDIO and fill in the fields exactly like this:' + #13#10 +
    '' + #13#10 +
    '   Name:                          quarry' + #13#10 +
    '   Type:                          STDIO' + #13#10 +
    '   Command to launch:             ' + A + '\python\python.exe' + #13#10 +
    '   Arguments (one entry):         ' + A + '\server\ib_server.py' + #13#10 +
    '   Environment variables:         leave empty' + #13#10 +
    '   Environment passthrough:       leave empty' + #13#10 +
    '   Working directory:             ' + A + #13#10 +
    '' + #13#10 +
    '3. Save, then ask: "list the Physics topics" to check it is connected.' + #13#10 +
    '' + #13#10 +
    'Worksheets are saved as PDFs in:  ' + A + '\worksheets' + #13#10 +
    '(These steps are also saved in ' + A + '\ChatGPT-setup.txt)';
end;

procedure InitializeWizard();
begin
  AppPage := CreateInputOptionPage(wpSelectDir, 'Your AI app',
    'Which app will you use Quarry with?',
    'Tick every one you use. You can tick both.', False, False);
  AppPage.Add('Claude Desktop (set up automatically)');
  AppPage.Add('ChatGPT (I will show you the steps to enter)');
  AppPage.Add('Host the server on this PC for claude.ai (needs Tailscale; sets up Funnel and starts at login)');
  AppPage.Values[0] := True;
  if WizardSilent then
  begin
    { silent installs (testing): /claude=0 and /chatgpt=1 choose the apps }
    AppPage.Values[0] := ExpandConstant('{param:claude|1}') <> '0';
    AppPage.Values[1] := ExpandConstant('{param:chatgpt|0}') = '1';
    AppPage.Values[2] := ExpandConstant('{param:host|0}') = '1';
  end;

  ChatGPTPage := CreateCustomPage(wpInstalling, 'Connect ChatGPT',
    'ChatGPT has to be set up by hand. Enter these values in its custom MCP screen.');
  ChatGPTMemo := TNewMemo.Create(ChatGPTPage);
  ChatGPTMemo.Parent := ChatGPTPage.Surface;
  ChatGPTMemo.Align := alClient;
  ChatGPTMemo.ReadOnly := True;
  ChatGPTMemo.ScrollBars := ssVertical;
  ChatGPTMemo.WordWrap := False;
end;

function HostWorked(): Boolean;
begin
  Result := HostTried and (HostResult = 0);
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if PageID = ChatGPTPage.ID then
    Result := not AppPage.Values[1];
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = AppPage.ID) and not HostPreset then
  begin
    HostPreset := True;
    { an update of a PC that already hosts Quarry: keep hosting on, so the server is running again when this finishes }
    if FileExists(WizardDirValue + '\.env') then
      AppPage.Values[2] := True;
  end;
  if CurPageID = ChatGPTPage.ID then
    ChatGPTMemo.Text := ChatGPTSteps();
  if CurPageID = wpFinished then
  begin
    if HostTried then
    begin
      if HostResult = 0 then
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Quarry is hosted on this PC. The URL and token to enter in claude.ai are in ' + ExpandConstant('{app}') + '\connector-info.txt.'
      else if HostResult = 3 then
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Hosting was not set up: Tailscale is not installed. Install it from tailscale.com/download, sign in, then run ' + ExpandConstant('{app}') + '\installer\host_setup.ps1 again.'
      else if HostResult = 4 then
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Hosting was not set up: Tailscale is not signed in. Sign in, then run ' + ExpandConstant('{app}') + '\installer\host_setup.ps1 again.'
      else
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Hosting could not be finished (code ' + IntToStr(HostResult) + '). Run ' + ExpandConstant('{app}') + '\installer\host_setup.ps1 to see why.';
    end;
    if AppPage.Values[0] then
    begin
      if ClaudeTried and (ClaudeResult = 0) then
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Quarry was added to Claude Desktop. Fully quit Claude Desktop (including the tray icon) and open it again to load it.'
      else if ClaudeTried and (ClaudeResult = 2) then
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Claude Desktop was not found on this PC, so nothing was added to it. Install Claude Desktop, then run this setup again.'
      else if ClaudeTried then
        WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
          'Quarry could not be added to Claude Desktop (its settings file could not be updated). Run this setup again after closing Claude Desktop.';
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Code: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\host_setup.ps1') +
      '" -NoPause -Remove -App "' + ExpandConstant('{app}') + '"', '', SW_HIDE, ewWaitUntilTerminated, Code);
    { take Quarry out of Claude Desktop's config before the bundled Python is deleted }
    if Exec(ExpandConstant('{app}\python\python.exe'),
        '"' + ExpandConstant('{app}\installer\register_claude.py') + '" --remove', '', SW_HIDE,
        ewWaitUntilTerminated, Code) then
      Log('register_claude --remove exit code ' + IntToStr(Code))
    else
      Log('could not run register_claude --remove');
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Params: String;
  Code: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    if AppPage.Values[1] then
      SaveStringToFile(ExpandConstant('{app}\ChatGPT-setup.txt'), ChatGPTSteps(), False);
    if AppPage.Values[2] then
    begin
      HostTried := True;
      if not Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\host_setup.ps1') +
          '" -NoPause -App "' + ExpandConstant('{app}') + '"', '', SW_HIDE, ewWaitUntilTerminated, HostResult) then
        HostResult := 1;
    end;
    if AppPage.Values[0] then
    begin
      Params := '"' + ExpandConstant('{app}\installer\register_claude.py') + '" --python "' +
        ExpandConstant('{app}\python\python.exe') + '" --server "' +
        ExpandConstant('{app}\server\ib_server.py') + '"';
      ClaudeTried := True;
      if Exec(ExpandConstant('{app}\python\python.exe'), Params, '', SW_HIDE, ewWaitUntilTerminated, Code) then
        ClaudeResult := Code
      else
        ClaudeResult := 1;
    end;
  end;
end;
