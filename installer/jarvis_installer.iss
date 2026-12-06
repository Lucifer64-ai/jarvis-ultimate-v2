; JARVIS Ultimate Installer Script
; Inno Setup Configuration
; Encoding: UTF-8

#define MyAppName "JARVIS Ultimate"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Lucifer64-ai"
#define MyAppURL "https://github.com/Lucifer64-ai/jarvis-ultimate"
#define MyAppExeName "JARVIS"

; URL для скачивания _internal.zip (обновите при релизе)
#define InternalDownloadURL "https://github.com/Lucifer64-ai/jarvis-ultimate/releases/download/v{#MyAppVersion}/JARVIS_internal.zip"
; Локальный fallback путь (если файл уже есть рядом с установщиком)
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

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1; Check: not IsAdminInstallMode
Name: "autostart"; Description: "Launch JARVIS automatically on Windows startup"; GroupDescription: "Startup"; Flags: unchecked
Name: "cleanmode"; Description: "Enable Clean Desktop mode by default"; GroupDescription: "Preferences"; Flags: unchecked

[Files]
; Main Application - launcher + minimal files only
Source: "package\JARVIS.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "package\config.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "package\README.md"; DestDir: "{app}"; Flags: ignoreversion
; _internal будет скачан и распакован отдельно

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}.exe"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}.exe"; Tasks: desktopicon
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}.exe"; Tasks: quicklaunchicon

[Run]
Filename: "{app}\{#MyAppExeName}.exe"; Description: "Launch JARVIS Ultimate"; Flags: nowait postinstall skipifsilent
Filename: "{app}\README.md"; Description: "Read JARVIS Ultimate documentation"; Flags: shellexec skipifsilent

[UninstallRun]
; Cleanup on uninstall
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

[Dirs]
Name: "{app}\data"
Name: "{app}\logs"
Name: "{app}\plugins"
Name: "{app}\models"
Name: "{app}\backups"

[Code]
var
  DownloadPage: TWizardPage;
  DownloadLabel: TLabel;
  ProgressBar: TGauge;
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
  Binding: LongWord;

// External declarations for URLDownloadToFile
function URLDownloadToFile(pCaller: LongWord; szURL: String; szFileName: String; dwReserved: LongWord; lpfnCB: LongWord): LongWord;
  external 'URLDownloadToFileA@urlmon.dll stdcall';

function CreateURLMonikerEx(pctx: LongWord; szURL: String; ppmk: LongWord; dwReserved: LongWord): LongWord;
  external 'CreateURLMonikerEx@urlmon.dll stdcall';

function InitializeSetup(): Boolean;
begin
  // Проверяем наличие локального архива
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
  // Показываем страницу загрузки только если _internal нет в пакете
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
  
  ProgressBar := TGauge.Create(DownloadPage);
  ProgressBar.Parent := DownloadPage.Surface;
  ProgressBar.SetBounds(0, 40, DownloadPage.Surface.Width, 25);
  ProgressBar.Kind := gkNormal;
  ProgressBar.MinValue := 0;
  ProgressBar.MaxValue := 100;
  ProgressBar.Progress := 0;
  
  StatusLabel := TLabel.Create(DownloadPage);
  StatusLabel.Parent := DownloadPage.Surface;
  StatusLabel.SetBounds(0, 70, DownloadPage.Surface.Width, 30);
  StatusLabel.Caption := '';
  StatusLabel.AutoSize := False;
  StatusLabel.WordWrap := True;
end;

// InitializeWizard - создаем страницу загрузки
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
    // Используем URLDownloadToFile из urlmon.dll
    ResultCode := URLDownloadToFile(0, URL, DestPath, 0, 0);
    if ResultCode = 0 then
      Result := True
    else begin
      DownloadError := Format('{cm:DownloadPageError} (Code: %d)', [ResultCode]);
      Result := False;
    end;
  except
    on E: Exception do begin
      DownloadError := Format('{cm:DownloadPageException}: %s', [E.Message]);
      Result := False;
    end;
  end;
  
  DownloadComplete := Result;
end;

function ExtractZip(const ZipPath, DestDir: String): Boolean;
var
  ResultCode: Integer;
begin
  Result := False;
  try
    // Создаем директорию если нет
    ForceDirectories(DestDir);
    
    // Используем PowerShell для распаковки (доступно на Win10+)
    ResultCode := Exec('powershell.exe', 
      '-NoProfile -Command "Expand-Archive -Force -LiteralPath ''' + ZipPath + ''' -DestinationPath ''' + DestDir + ''' "',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    
    if ResultCode = 0 then
      Result := True
    else begin
      // Fallback: используем cmd с tar (Win10 1803+)
      ResultCode := Exec('cmd.exe', 
        '/c tar -xf "' + ZipPath + '" -C "' + DestDir + '"',
        '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Result := (ResultCode = 0);
    end;
  except
    Result := False;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = DownloadPage.ID then begin
    // Запускаем загрузку и распаковку
    WizardForm.NextButton.Enabled := False;
    WizardForm.BackButton.Enabled := False;
    WizardForm.CancelButton.Enabled := False;
    
    DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageStarting}');
    ProgressBar.Progress := 0;
    StatusLabel.Caption := '';
    
    Application.ProcessMessages();
    
    // Проверяем локальный файл
    if FileExists(DownloadPath) then begin
      DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageFoundLocal}');
      ProgressBar.Progress := 50;
      Application.ProcessMessages();
    end else begin
      // Скачиваем
      DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageDownloading} 0%');
      if not DownloadFile(DownloadURL, DownloadPath) then begin
        MsgBox(DownloadError, mbError, MB_OK);
        CancelDownload := True;
        WizardForm.Close();
        Exit;
      end;
    end;
    
    // Распаковываем
    DownloadLabel.Caption := ExpandConstant('{cm:DownloadPageExtracting}');
    ProgressBar.Progress := 70;
    Application.ProcessMessages();
    
    if not ExtractZip(DownloadPath, ExtractPath) then begin
      MsgBox(ExpandConstant('{cm:DownloadPageExtractError}'), mbError, MB_OK);
      CancelDownload := True;
      WizardForm.Close();
      Exit;
    end;
    
    // Удаляем временный архив
    if (DownloadPath <> ExpandConstant('{#InternalLocalPath}')) and FileExists(DownloadPath) then
      DeleteFile(DownloadPath);
    
    ProgressBar.Progress := 100;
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
  Result := MsgBox('Are you sure you want to uninstall JARVIS Ultimate?' + #13#10 + #13#10 +
                   'All user data in the data/, logs/ and _internal/ folders will be removed.', 
                   mbConfirmation, MB_YESNO) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'JARVIS Ultimate');
  end;
end;

// Добавляем кастомные строки для языков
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