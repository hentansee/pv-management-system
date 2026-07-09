; Inno Setup 安装脚本 - 光伏智云管理系统 (多文件模式)
; 安装后，右键点击此文件 -> Compile 即可生成安装程序

#define MyAppName "光伏智云管理系统"
#define MyAppVersion "2.3"
#define MyAppPublisher "光伏智云"
#define MyAppExeName "光伏智云管理系统.exe"
#define MyAppIcoName "豆包.ico"

[Setup]
; 基本信息
AppId={{8A3B2C1D-5E4F-6A7B-8C9D-0E1F2A3B4C5D}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes

; 输出文件
OutputDir=.
OutputBaseFilename=光伏智云管理系统_安装程序_v{#MyAppVersion}

; 安装程序图标
SetupIconFile=豆包.ico

; 压缩
Compression=lzma2
SolidCompression=yes

; 权限
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog

; 界面
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create desktop icon"; GroupDescription: "Additional icons:"; Flags: checkedonce

[Files]
; 多文件模式 - 复制整个目录
Source: "dist\{#MyAppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; 开始菜单快捷方式
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIcoName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

; 桌面快捷方式
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIcoName}"; Tasks: desktopicon

[Run]
; 安装完成后可选运行
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时删除的程序数据
Type: filesandordirs; Name: "{app}"
