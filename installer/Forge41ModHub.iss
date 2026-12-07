; Forge 4.1 Mod Hub 安装包（Inno Setup 6）
; 由 scripts/build_installer.py 调用，AppVersion / SourceRoot 通过命令行传入：
;   ISCC.exe /DAppVersion=1.1.0 /DSourceRoot="D:\tkfmodtool\release\..." installer\Forge41ModHub.iss
; 安装包输出到 dist\installer，不进 git；GitHub Release 只上传更新包。

#define AppName "Forge 4.1 Mod Hub"
#define AppPublisher "rhzswlmm"
#define AppURL "https://github.com/rhzswlmm/Forge41ModHub"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceRoot
  #define SourceRoot "..\release\Forge41ModHub_v1.0_20261207"
#endif
#define ServerDir SourceRoot + "\网站本地服务器"
#define DataDir SourceRoot + "\网站快照数据"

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
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\网站本地服务器\启动服务器.bat
LicenseFile={#ServerDir}\LICENSE

[Languages]
Name: "cn"; MessagesFile: "..\dist\installer\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked
Name: "autostart"; Description: "安装完成后启动服务"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "{#DataDir}\*"; DestDir: "{app}\网站快照数据"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#ServerDir}\*"; DestDir: "{app}\网站本地服务器"; Excludes: "cache\*,downloads\*,server-restart.log,*.pyc,__pycache__"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\启动 {#AppName}"; Filename: "{app}\网站本地服务器\启动服务器.bat"; WorkingDir: "{app}\网站本地服务器"
Name: "{group}\检查更新"; Filename: "{app}\网站本地服务器\检查更新.bat"; WorkingDir: "{app}\网站本地服务器"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\网站本地服务器\启动服务器.bat"; WorkingDir: "{app}\网站本地服务器"; Tasks: desktopicon

[Run]
Filename: "{app}\网站本地服务器\启动服务器.bat"; Description: "启动 {#AppName}"; Flags: postinstall nowait shellexec skipifsilent; Tasks: autostart
