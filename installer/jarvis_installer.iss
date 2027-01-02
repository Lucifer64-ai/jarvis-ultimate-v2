; JARVIS Ultimate Installer Script
; Inno Setup Configuration
; Encoding: UTF-8
; Build: requires Inno Setup 6+ (https://jrsoftware.org/)

#define MyAppName "JARVIS Ultimate"
#define MyAppVersion "2.4.0"
#define MyAppPublisher "JARVIS Team"
#define MyAppURL "https://github.com/Lucifer64-ai/jarvis-ultimate"
#define MyAppExeName "JARVIS"
#define MyAppIcon "..\assets\jarvis.ico"


[Setup]
; App Identity
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}

; Default Installation Directory
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}

; Output Settings
OutputDir=output
OutputBaseFilename=JARVIS_Ultimate_Setup_{#MyAppVersion}
Compression=lzma2/fast
; Setup.exe > 4.2 GB требует disk spanning (Inno Setup limit): крупные файлы (LLM 4.7 ГБ)
; выносятся в Setup-1.bin рядом с Setup.exe — оба файла кладутся в одну папку
DiskSpanning=yes
DiskSliceSize=2000000000
SlicesPerDisk=1
; GGUF уже сжат — не тратим время на solid-компрессию гигабайтной модели
SolidCompression=no
WizardStyle=modern
SetupIconFile={#MyAppIcon}
UninstallDisplayIcon={app}\{#MyAppExeName}.exe

; Privilege & Architecture
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64

; License & Info
InfoBeforeFile=install_notes.txt

; Language
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=auto

; Disable "Finish" page launch checkbox (we handle it in [Run])
DisableFinishedPage=yes

; Allow changes to install directory
AllowNoIcons=yes

; Установка/переустановка поверх: не удалять пользовательские данные и не
; откатывать всё при единичной ошибке — приложение и модель остаются на диске
; (кроме случая, когда пользователь сам нажал Cancel).
CloseApplications=force
RestartApplications=no
UsePreviousAppDir=yes
UsePreviousGroup=yes
DisableDirPage=auto

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1; Check: not IsAdminInstallMode
Name: "autostart"; Description: "Запуск JARVIS автоматически при включении Windows"; GroupDescription: "Автозапуск"; Flags: unchecked
Name: "cleanmode"; Description: "Включить режим чистого рабочего стола по умолчанию"; GroupDescription: "Настройки"; Flags: unchecked
Name: "associatefiles"; Description: "Ассоциировать .jarvis файлы с JARVIS"; GroupDescription: "Файлы"; Flags: unchecked

[Files]
; ===== Основное приложение =====
Source: "package\JARVIS.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "package\config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "package\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "package\.env.example"; DestDir: "{app}"; Flags: ignoreversion

; ===== Компоненты приложения (PyInstaller _internal) — офлайн, всё внутри установщика =====
Source: "package\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

; ===== Папки приложения (создаются пустыми) =====

[InstallDelete]
; При переустановке убираем старую _internal целиком, чтобы не оставалось
; битых/устаревших файлов. Пользовательские данные не трогаем.
Type: filesandordirs; Name: "{app}\_internal"

[Dirs]
Name: "{app}\_internal"
Name: "{app}\data"
Name: "{app}\logs"
Name: "{app}\plugins"
Name: "{app}\models"
Name: "{app}\backups"
Name: "{app}\assets"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}.exe"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}.exe"; WorkingDir: "{app}"; Tasks: quicklaunchicon

[Run]
Filename: "{app}\{#MyAppExeName}.exe"; Description: "Запустить JARVIS Ultimate"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\README.md"; Description: "Прочитать документацию JARVIS Ultimate"; WorkingDir: "{app}"; Flags: shellexec skipifsilent

[UninstallRun]
; Очистка данных только при штатной деинсталляции (после подтверждения).
; При переустановке/обновлении этот блок не выполняется.
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""{app}\data"""; Flags: runhidden; RunOnceId: "DelData"
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""{app}\logs"""; Flags: runhidden; RunOnceId: "DelLogs"
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""{app}\_internal"""; Flags: runhidden; RunOnceId: "DelInternal"

[Registry]
; Auto-start registry entry
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JARVIS Ultimate"; ValueData: """{app}\{#MyAppExeName}.exe"""; Tasks: autostart

; Application settings
Root: HKCU; Subkey: "Software\{#MyAppName}"; ValueType: none; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\{#MyAppName}\Settings"; ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"
Root: HKCU; Subkey: "Software\{#MyAppName}\Settings"; ValueType: string; ValueName: "Version"; ValueData: "{#MyAppVersion}"
Root: HKCU; Subkey: "Software\{#MyAppName}\Settings"; ValueType: dword; ValueName: "CleanMode"; ValueData: "1"; Tasks: cleanmode

; File association for .jarvis files — per-user (HKCU\Software\Classes), без прав администратора
Root: HKCU; Subkey: "Software\Classes\JARVIS.File"; ValueType: string; ValueName: ""; ValueData: "JARVIS Ultimate Project File"; Flags: uninsdeletekey; Tasks: associatefiles
Root: HKCU; Subkey: "Software\Classes\JARVIS.File\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName}.exe,0"; Tasks: associatefiles
Root: HKCU; Subkey: "Software\Classes\JARVIS.File\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}.exe"" ""%1"""; Tasks: associatefiles
Root: HKCU; Subkey: "Software\Classes\.jarvis"; ValueType: string; ValueName: ""; ValueData: "JARVIS.File"; Flags: uninsdeletekey; Tasks: associatefiles

[Code]
function InitializeSetup(): Boolean;
begin
  // Повторная установка разрешена всегда: Inno обновит файлы поверх существующих,
  // пользовательские данные в %LOCALAPPDATA%\JARVIS Ultimate не затрагиваются.
  Result := True;
end;

function InitializeUninstall(): Boolean;
begin
  Result := MsgBox('Удалить JARVIS Ultimate?' + #13#10 + #13#10 +
                   'Пользовательские данные (%LOCALAPPDATA%\JARVIS Ultimate) сохранятся —' + #13#10 +
                   'после переустановки всё останется на месте.' + #13#10 + #13#10 +
                   'Удалить программу?',
                   mbConfirmation, MB_YESNO) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'JARVIS Ultimate');
    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\JARVIS.File');
    RegDeleteValue(HKCU, 'Software\Classes\.jarvis', '');
    RegDeleteKeyIfEmpty(HKCU, 'Software\Classes\.jarvis');
  end;
end;

