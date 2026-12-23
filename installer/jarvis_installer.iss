; JARVIS Ultimate Installer Script
; Inno Setup Configuration
; Encoding: UTF-8
; Build: requires Inno Setup 6+ (https://jrsoftware.org/)

#define MyAppName "JARVIS Ultimate"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "JARVIS Team"
#define MyAppURL "https://github.com/Lucifer64-ai/jarvis-ultimate"
#define MyAppExeName "JARVIS"
#define MyAppIcon "assets\jarvis.ico"

; URL для скачивания _internal.zip (обновите при каждом релизе)
#define InternalDownloadURL "https://github.com/Lucifer64-ai/jarvis-ultimate/releases/download/v{#MyAppVersion}/JARVIS_internal.zip"
; Локальный fallback путь (если архив лежит рядом с установщиком)
#define InternalLocalPath "JARVIS_internal.zip"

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
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}

; Output Settings
OutputDir=output
OutputBaseFilename=JARVIS_Ultimate_Setup_{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern

; Privilege & Architecture
PrivilegesRequired=admin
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
Source: "package\config.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "package\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "package\.env.example"; DestDir: "{app}"; Flags: ignoreversion

; ===== Папки приложения (создаются пустыми) =====
; _internal загружается отдельно (см. [Code])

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
; Очистка данных при деинсталляции
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""{app}\data"""; Flags: runhidden
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""{app}\logs"""; Flags: runhidden
Filename: "{cmd}"; Parameters: "/c rmdir /s /q ""{app}\_internal"""; Flags: runhidden

[Registry]
; Auto-start registry entry
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JARVIS Ultimate"; ValueData: """{app}\{#MyAppExeName}.exe"""; Tasks: autostart

; Application settings
Root: HKCU; Subkey: "Software\{#MyAppName}"; ValueType: none; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\{#MyAppName}\Settings"; ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"
Root: HKCU; Subkey: "Software\{#MyAppName}\Settings"; ValueType: string; ValueName: "Version"; ValueData: "{#MyAppVersion}"
Root: HKCU; Subkey: "Software\{#MyAppName}\Settings"; ValueType: dword; ValueName: "CleanMode"; ValueData: "1"; Tasks: cleanmode

; File association for .jarvis files
Root: HKCR; Subkey: "JARVIS.File"; ValueType: string; ValueName: ""; ValueData: "JARVIS Ultimate Project File"; Tasks: associatefiles
Root: HKCR; Subkey: "JARVIS.File\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName}.exe,0"; Tasks: associatefiles
Root: HKCR; Subkey: "JARVIS.File\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}.exe"" ""%1"""; Tasks: associatefiles
Root: HKCR; Subkey: ".jarvis"; ValueType: string; ValueName: ""; ValueData: "JARVIS.File"; Tasks: associatefiles

[Code]
var
  DownloadPage: TWizardPage;
  DownloadLabel: TLabel;
  ProgressBar: TNewProgressBar;
  StatusLabel: TLabel;
  DownloadURL: String;
  DownloadPath: String;
  ExtractPath: String;
  DownloadComplete: Boolean;
  DownloadError: String;
  TotalBytes: Int64;
  DownloadedBytes: Int64;
  LastProgressUpdate: Integer;
  CancelDownload: Boolean;

{ External declarations for URLDownloadToFile }
function URLDownloadToFile(pCaller: LongWord; szURL: String; szFileName: String; dwReserved: LongWord; lpfnCB: LongWord): LongWord;
  external 'URLDownloadToFileA@urlmon.dll stdcall';

{ External declarations for GetTickCount }
function GetTickCount: LongWord;
  external 'GetTickCount@kernel32.dll stdcall';

function InitializeSetup(): Boolean;
begin
  { Проверяем наличие локального архива _internal }
  if FileExists(ExpandConstant('{#InternalLocalPath}')) then
    DownloadPath := ExpandConstant('{#InternalLocalPath}')
  else
    DownloadPath := ExpandConstant('{tmp}\JARVIS_internal.zip');
   
  ExtractPath := ExpandConstant('{app}\_internal');
  DownloadURL := '{#InternalDownloadURL}';
  Result := True;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { Показываем страницу загрузки только если _internal не встроен в пакет }
  Result := (PageID = DownloadPage.ID) and DownloadComplete;
end;

procedure CreateDownloadPage;
begin
  DownloadPage := CreateCustomPage(wpReady, 
    ExpandConstant('{cm:DownloadPageTitle}'), 
    ExpandConstant('{cm:DownloadPageDescription}'));
   
  DownloadLabel := TLabel.Create(DownloadPage);
  DownloadLabel.Parent := DownloadPage.Surface;
  DownloadLabel.SetBounds(0, 0, DownloadPage.Surface.Width, 30);
  DownloadLabel.Caption := ExpandConstant('{cm:DownloadPagePreparing}');
  DownloadLabel.AutoSize := False;
  DownloadLabel.WordWrap := True;
   
  ProgressBar := TNewProgressBar.Create(DownloadPage);
  ProgressBar.Parent := DownloadPage.Surface;
  ProgressBar.SetBounds(0, 40, DownloadPage.Surface.Width, 25);
  ProgressBar.Min := 0;
  ProgressBar.Max := 100;
  ProgressBar.Position := 0;
   
  StatusLabel := TLabel.Create(DownloadPage);
  StatusLabel.Parent := DownloadPage.Surface;
  StatusLabel.SetBounds(0, 70, DownloadPage.Surface.Width, 30);
  StatusLabel.Caption := '';
  StatusLabel.AutoSize := False;
  StatusLabel.WordWrap := True;
end;

procedure InitializeWizard();
begin
  CreateDownloadPage;
end;

function DownloadFile(const URL, DestPath: String): Boolean;
var
  ResultCode: LongWord;
begin
  Result := False;
  DownloadComplete := False;
  DownloadError := '';
  LastProgressUpdate := GetTickCount;
  CancelDownload := False;
   
  try
    ResultCode := URLDownloadToFile(0, URL, DestPath, 0, 0);
    if ResultCode = 0 then
      Result := True
    else begin
      DownloadError := Format('{cm:DownloadPageError} (Код: %d)', [ResultCode]);
      Result := False;
    end;
  except
    DownloadError := ExpandConstant('{cm:DownloadPageException}');
    Result := False;
  end;
   
  DownloadComplete := Result;
end;

function ExtractZip(const ZipPath, DestDir: String): Boolean;
var
  ResultCode: Integer;
  ExecSucceeded: Boolean;
begin
  Result := False;
  try
    ForceDirectories(DestDir);
    
    { Используем PowerShell для распаковки (доступно на Win10+) }
    ExecSucceeded := Exec('powershell.exe',
      '-NoProfile -Command "Expand-Archive -Force -LiteralPath ''' + ZipPath + ''' -DestinationPath ''' + DestDir + ''' "',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    
    if ExecSucceeded and (ResultCode = 0) then
      Result := True
    else begin
      { Fallback: tar (Win10 1803+) }
      ExecSucceeded := Exec('cmd.exe',
        '/c tar -xf "' + ZipPath + '" -C "' + DestDir + '"',
        '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Result := ExecSucceeded and (ResultCode = 0);
    end;
  except
    Result := False;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = DownloadPage.ID then begin
    WizardForm.NextButton.Enabled := False;
    WizardForm.BackButton.Enabled := False;
    WizardForm.CancelButton.Enabled := False;
    
    DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageStarting}');
    ProgressBar.Position := 0;
    StatusLabel.Caption := '';
    
    Application.ProcessMessages();
    
    if FileExists(DownloadPath) then begin
      DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageFoundLocal}');
      ProgressBar.Position := 50;
      Application.ProcessMessages();
    end else begin
      DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageDownloading} 0%');
      if not DownloadFile(DownloadURL, DownloadPath) then begin
        MsgBox(DownloadError, mbError, MB_OK);
        CancelDownload := True;
        WizardForm.Close();
        Exit;
      end;
    end;
    
    DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageExtracting}');
    ProgressBar.Position := 70;
    Application.ProcessMessages();
    
    if not ExtractZip(DownloadPath, ExtractPath) then begin
      MsgBox(ExpandConstant('{cm:DownloadPageExtractError}'), mbError, MB_OK);
      CancelDownload := True;
      WizardForm.Close();
      Exit;
    end;
    
    if (DownloadPath <> ExpandConstant('{#InternalLocalPath}')) and FileExists(DownloadPath) then
      DeleteFile(DownloadPath);
    
    ProgressBar.Position := 100;
    DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageComplete}');
    StatusLabel.Caption := '';
    DownloadComplete := True;
    
    WizardForm.NextButton.Enabled := True;
    WizardForm.BackButton.Enabled := True;
    WizardForm.CancelButton.Enabled := True;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = DownloadPage.ID) and not DownloadComplete then
    Result := False;
end;

function InitializeUninstall(): Boolean;
begin
  Result := MsgBox('Вы уверены, что хотите удалить JARVIS Ultimate?' + #13#10 + #13#10 +
                   'Все пользовательские данные в папках data/, logs/ и _internal/ будут удалены.', 
                   mbConfirmation, MB_YESNO) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'JARVIS Ultimate');
    RegDeleteKey(HKCR, 'JARVIS.File');
    RegDeleteKey(HKCR, '.jarvis');
  end;
end;

{ Custom messages for Russian language }
[CustomMessages]
russian.DownloadPageTitle=Загрузка компонентов JARVIS
russian.DownloadPageDescription=Для работы JARVIS Ultimate необходимо загрузить дополнительные компоненты.
russian.DownloadPagePreparing=Подготовка к загрузке...
russian.DownloadPageDownloading=Загрузка компонентов: %d%%
russian.DownloadPageExtracting=Распаковка компонентов...
russian.DownloadPageComplete=Загрузка завершена успешно!
russian.DownloadPageSpeed=Скорость: %.1f KB/s
russian.DownloadPageETA=Осталось: %d с
russian.DownloadPageError=Ошибка загрузки (Код: %d)
russian.DownloadPageException=Исключение: %s
russian.DownloadPageExtractError=Ошибка распаковки архива
russian.DownloadPageFoundLocal=Найден локальный архив компонентов
russian.DownloadPageStarting=Начинаем загрузку...

english.DownloadPageTitle=Downloading JARVIS Components
english.DownloadPageDescription=To run JARVIS Ultimate, additional components must be downloaded.
english.DownloadPagePreparing=Preparing download...
english.DownloadPageDownloading=Downloading components: %d%%
english.DownloadPageExtracting=Extracting components...
english.DownloadPageComplete=Download completed successfully!
english.DownloadPageSpeed=Speed: %.1f KB/s
english.DownloadPageETA=ETA: %d s
english.DownloadPageError=Download error (Code: %d)
english.DownloadPageException=Exception: %s
english.DownloadPageExtractError=Failed to extract archive
english.DownloadPageFoundLocal=Found local components archive
english.DownloadPageStarting=Starting download...
