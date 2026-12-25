@echo off
REM Build JARVIS Ultimate Installer
REM Requires: Inno Setup 6+ installed in PATH or default location

setlocal enabledelayedexpansion

echo ========================================
echo JARVIS Ultimate Installer Builder
echo ========================================
echo.

REM Check if Inno Setup is installed
set ISCC_PATH=
where iscc >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set ISCC_PATH=iscc
) else (
    REM Try default installation paths
    if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
        set ISCC_PATH="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    ) else if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
        set ISCC_PATH="C:\Program Files\Inno Setup 6\ISCC.exe"
    ) else if exist "C:\Program Files (x86)\Inno Setup 5\ISCC.exe" (
        set ISCC_PATH="C:\Program Files (x86)\Inno Setup 5\ISCC.exe"
    )
)

if not defined ISCC_PATH (
    echo ERROR: Inno Setup not found!
    echo.
    echo Please install Inno Setup from:
    echo https://jrsoftware.org/isdl.php
    echo.
    pause
    exit /b 1
)

echo Found Inno Setup: %ISCC_PATH%
echo.

REM Check if dist folder exists
if not exist "..\dist\JARVIS" (
    echo ERROR: dist\JARVIS folder not found!
    echo.
    echo Please build the application first:
    echo   python build.py
    echo.
    pause
    exit /b 1
)

REM Create package directory for installer
echo Preparing installer package...
if exist "package" rmdir /s /q "package"
mkdir "package"

REM Copy all files from dist\JARVIS to package
xcopy /E /I /Y "..\dist\JARVIS\*" "package\"

REM Copy root-level config/doc files required by installer
for %%f in (config.json .env.example README.md) do (
    if exist "..\%%f" copy /Y "..\%%f" "package\%%f" >nul
)

REM Ensure required directories exist
for %%d in (data logs plugins models backups) do (
    if not exist "package\%%d" mkdir "package\%%d"
)

echo Package prepared successfully.
echo.

REM Create output directory
if not exist "output" mkdir output

REM Build installer
echo Building installer...
echo.

%ISCC_PATH% "jarvis_installer.iss"

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo SUCCESS! Installer created:
    echo ========================================
    echo.
    dir /b output\*.exe 2>nul
    echo.
) else (
    echo.
    echo ========================================
    echo ERROR: Installer build failed!
    echo ========================================
    echo.
)

pause