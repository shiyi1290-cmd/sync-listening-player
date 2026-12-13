#ifndef Bundle
  #error Define Bundle as a staging directory
#endif
#define Version "1.0.2"
#define Product "同步精听播放器"
#define Program "SyncListeningPlayer.exe"
[Setup]
AppId={{6CE7C89E-7C7C-4401-972C-70A90DB1E798}
AppName={#Product}
AppVersion={#Version}
AppVerName={#Product} {#Version}
AppPublisher=shiyi1290-cmd
AppPublisherURL=https://github.com/shiyi1290-cmd/sync-listening-player
AppSupportURL=https://github.com/shiyi1290-cmd/sync-listening-player/issues
AppUpdatesURL=https://github.com/shiyi1290-cmd/sync-listening-player/releases
AppMutex=Local\SyncListeningPlayerDesktopApp
VersionInfoVersion={#Version}.0
VersionInfoDescription=Sync Listening Player Installer
DefaultDirName={localappdata}\Programs\SyncListeningPlayer
DisableProgramGroupPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
WizardStyle=modern
SetupIconFile={#Bundle}\stage\assets\app_icon.ico
UninstallDisplayIcon={app}\{#Program}
OutputDir={#Bundle}\out
OutputBaseFilename=SyncListeningPlayer-{#Version}-Windows-x64
Compression=lzma2/max
SolidCompression=yes
LZMANumBlockThreads=2
; Reserve room for expanded weights and compression scratch, including upgrades.
ExtraDiskSpaceRequired=7500000000
ChangesEnvironment=no
CloseApplications=no
RestartApplications=no
CreateUninstallRegKey=not TestInstallation
UsePreviousAppDir=yes
UsePreviousTasks=yes
DisableReadyPage=no
DisableWelcomePage=no

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "ko"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
Weights=Checking and optimizing offline models. This may take a few minutes...
zh.Weights=正在校验并优化本地模型，可能需要几分钟…
Failed=The offline model could not be prepared. Please check free disk space and retry.
zh.Failed=离线模型准备失败，请检查磁盘空间后重试。
WebViewError=Microsoft WebView2 setup failed. Close the installer and retry.
zh.WebViewError=Microsoft WebView2 安装失败，请关闭安装程序后重试。

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Dirs]
Name: "{app}\data"
Name: "{app}\subtitles"
Name: "{app}\uploads"
Name: "{app}\jobs"

[Files]
Source: "{#Bundle}\stage\{#Program}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Bundle}\stage\*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Bundle}\stage\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Bundle}\notices\*.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "{#Bundle}\stage\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs
Source: "{#Bundle}\stage\web\*"; DestDir: "{app}\web"; Flags: ignoreversion recursesubdirs
Source: "{#Bundle}\stage\scripts\*.py"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "{#Bundle}\stage\models\*"; DestDir: "{app}\models"; Excludes: ".cache\*,*.safetensors,*.partial"; Flags: ignoreversion recursesubdirs
Source: "{#Bundle}\stage\runtime\*"; DestDir: "{app}\runtime"; Excludes: "\Lib\site-packages\bin\*,\Lib\site-packages\torch\include\*,*.whl,*.lib,*.pdb,*.pyc,__pycache__\*,direct_url.json"; Flags: ignoreversion recursesubdirs
Source: "{#Bundle}\downloads\WebView2.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall nocompression; Check: NeedWebView; AfterInstall: InstallWebView
Source: "{#Bundle}\packages\whisper-large-v3-turbo.slpw"; DestDir: "{app}\models\whisper-large-v3-turbo"; DestName: "model.slpw"; Flags: ignoreversion nocompression deleteafterinstall; AfterInstall: ExpandModel
Source: "{#Bundle}\packages\Qwen2.5-1.5B-Instruct.slpw"; DestDir: "{app}\models\Qwen2.5-1.5B-Instruct"; DestName: "model.slpw"; Flags: ignoreversion nocompression deleteafterinstall; AfterInstall: ExpandModel

[UninstallDelete]
Type: files; Name: "{app}\models\whisper-large-v3-turbo\model.safetensors"
Type: files; Name: "{app}\models\Qwen2.5-1.5B-Instruct\model.safetensors"

[Icons]
Name: "{userprograms}\{#Product}"; Filename: "{app}\{#Program}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\app_icon.ico"; AppUserModelID: "shiyi1290.SyncListeningPlayer.Desktop"; Check: not TestInstallation
Name: "{userdesktop}\{#Product}"; Filename: "{app}\{#Program}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\app_icon.ico"; AppUserModelID: "shiyi1290.SyncListeningPlayer.Desktop"; Tasks: desktopicon; Check: not TestInstallation

[Run]
Filename: "{app}\{#Program}"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#Product}}"; Flags: nowait postinstall skipifsilent; Check: ReadyToLaunch

[Code]
var
  SetupFailed: Boolean;

function ReadyToLaunch: Boolean;
begin
  Result := not SetupFailed;
end;

function GetCustomSetupExitCode: Integer;
begin
  if SetupFailed then Result := 21 else Result := 0;
end;

procedure ReportFailure(MessageText: String);
begin
  SetupFailed := True;
  Log(MessageText);
  SuppressibleMsgBox(MessageText, mbCriticalError, MB_OK, IDOK);
end;

function TestInstallation: Boolean;
begin
  Result := ExpandConstant('{param:SLPTEST|0}') = '1';
end;

function WebViewPresent(Root: Integer): Boolean;
var
  V: String;
begin
  Result := RegQueryStringValue(Root, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', V) and (V <> '') and (V <> '0.0.0.0');
end;

function NeedWebView: Boolean;
begin
  Result := not (WebViewPresent(HKLM32) or WebViewPresent(HKCU32) or WebViewPresent(HKCU64));
end;

procedure InstallWebView;
var
  Code: Integer;
begin
  if not Exec(ExpandConstant('{tmp}\WebView2.exe'), '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, Code) or NeedWebView then
    ReportFailure(CustomMessage('WebViewError'));
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and SetupFailed then begin
    WizardForm.FinishedHeadingLabel.Caption := 'Setup error';
    WizardForm.FinishedLabel.Caption := CustomMessage('Failed');
  end;
end;

procedure ExpandModel;
var
  Code: Integer;
  Args, SavedStatus: String;
begin
  SavedStatus := WizardForm.StatusLabel.Caption;
  WizardForm.StatusLabel.Caption := CustomMessage('Weights');
  Args := '-I -B -X utf8 "' + ExpandConstant('{app}\scripts\weights.py') + '" install "' + ExpandConstant(CurrentFileName) + '"';
  Log('Preparing offline model: ' + ExpandConstant(CurrentFileName));
  try
    if not Exec(ExpandConstant('{app}\runtime\python.exe'), Args, ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
      ReportFailure(CustomMessage('Failed') + ' (' + IntToStr(Code) + ')')
    else
      DeleteFile(ExpandConstant(CurrentFileName));
  finally
    WizardForm.StatusLabel.Caption := SavedStatus;
  end;
end;
