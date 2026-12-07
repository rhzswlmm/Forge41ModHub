; Forge 4.1 Mod Hub 在线安装/更新程序（Inno Setup 6）
; 安装时从 GitHub 获取最新 Release 的程序文件与 main 分支的数据快照；
; 重复运行会覆盖程序文件并刷新数据，保留 downloads/、cache/（队列）与配置。
; 安装包本身不进 git、不上传 GitHub Release。

#define AppName "Forge 4.1 Mod Hub"
#define AppPublisher "rhzswlmm"
#define AppURL "https://github.com/rhzswlmm/Forge41ModHub"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8E2E1C3A-6B4D-4F2A-9C1E-7A5B3D9E6F21}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
DefaultDirName={localappdata}\Programs\Forge41ModHub
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=Forge41ModHub-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\网站本地服务器\启动服务器.bat
LicenseFile=..\LICENSE

[Languages]
Name: "cn"; MessagesFile: "..\dist\installer\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked
Name: "autostart"; Description: "安装完成后启动服务"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "bootstrap.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\启动 {#AppName}"; Filename: "{app}\网站本地服务器\启动服务器.bat"; WorkingDir: "{app}\网站本地服务器"
Name: "{group}\检查更新"; Filename: "{app}\网站本地服务器\检查更新.bat"; WorkingDir: "{app}\网站本地服务器"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\网站本地服务器\启动服务器.bat"; WorkingDir: "{app}\网站本地服务器"; Tasks: desktopicon

[Run]
Filename: "{app}\网站本地服务器\启动服务器.bat"; Description: "启动 {#AppName}"; Flags: postinstall nowait shellexec skipifsilent; Tasks: autostart

[UninstallDelete]
Type: files; Name: "{app}\网站本地服务器\server.py"
Type: files; Name: "{app}\网站本地服务器\updater.py"
Type: files; Name: "{app}\网站本地服务器\version.json"
Type: files; Name: "{app}\网站本地服务器\LICENSE"
Type: files; Name: "{app}\网站本地服务器\启动服务器.bat"
Type: files; Name: "{app}\网站本地服务器\检查更新.bat"
Type: filesandordirs; Name: "{app}\网站本地服务器\app"
Type: filesandordirs; Name: "{app}\网站本地服务器\__pycache__"
Type: files; Name: "{app}\LICENSE"

[Code]
const
  PythonHint = '未检测到 Python 3.10 或更高版本。' + #13#10 +
    '本工具需要 Python 运行，请从 https://www.python.org/downloads/windows/ 安装后重新运行本安装程序。' + #13#10 + #13#10 +
    '现在要继续安装吗？（安装后仍需安装 Python 才能启动）';

var
  BootstrapError: String;

function CheckPython(): Boolean;
var
  Code: Integer;
begin
  Result := Exec('powershell.exe',
    '-NoProfile -ExecutionPolicy Bypass -Command "' +
    'if ((Get-Command py -ErrorAction SilentlyContinue) -or (Get-Command python -ErrorAction SilentlyContinue)) { exit 0 } else { exit 1 }"',
    '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

function IsUpgrade(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\网站本地服务器\server.py'));
end;

procedure InitializeWizard();
begin
  if IsUpgrade() then
    WizardForm.WelcomeLabel2.Caption :=
      '检测到已安装 {#AppName}，本程序会从 GitHub 获取最新版本并覆盖程序文件。' + #13#10 + #13#10 +
      '下载目录、缓存与下载队列会保留。';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not CheckPython() then
  begin
    if MsgBox(PythonHint, mbConfirmation, MB_YESNO) = IDNO then
      Result := '已取消安装：需要先安装 Python 3.10+。';
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Params: String;
begin
  if CurStep <> ssPostInstall then
    Exit;
  Params := '-NoProfile -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{app}\bootstrap.ps1') + '" -InstallDir "' + ExpandConstant('{app}') + '"';
  if not Exec('powershell.exe', Params, '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
  begin
    BootstrapError := '从 GitHub 获取最新版本失败（退出码 ' + IntToStr(Code) + '）。' + #13#10 +
      '请检查网络/代理后重新运行安装程序；已下载的部分不会破坏旧安装。';
    MsgBox(BootstrapError, mbError, MB_OK);
    Abort;
  end;
  if not FileExists(ExpandConstant('{app}\网站本地服务器\启动服务器.bat')) then
  begin
    MsgBox('下载完成，但没有找到启动脚本，安装可能不完整。', mbError, MB_OK);
    Abort;
  end;
end;
