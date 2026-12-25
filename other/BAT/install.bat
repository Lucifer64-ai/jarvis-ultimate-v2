@echo off
REM ============================================================================
REM JARVIS Ultimate - Инсталятор для Windows (установка из исходников)
REM ============================================================================
REM Этот скрипт устанавливает JARVIS Ultimate на Windows из исходного кода.
REM Требования: Python 3.10+, права администратора (для установки в Program Files)
REM ============================================================================

setlocal enabledelayedexpansion

chcp 65001 >nul
title JARVIS Ultimate Installer

echo.
echo ============================================================================
echo   JARVIS Ultimate v2.0.0 - Инсталятор для Windows
echo   AI-ассистент с агентами, памятью и контролем системы
echo ============================================================================
echo.

REM Проверка прав администратора
net session >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo [INFO] Права администратора: подтвеждены
) else (
    echo [WARNING] Права администратора не найдены.
    echo           Некоторые функции (автозапуск, ассоциации файлов) могут не работать.
    echo.
)

REM Проверка Python
where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    where py >nul 2>&1
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] Python не найден в PATH!
        echo           Установите Python 3.10+ с https://python.org
        echo           и добавьте его в PATH при установке.
        echo.
        pause
        exit /b 1
    ) else (
        set PYTHON_CMD=py
    )
) else (
    set PYTHON_CMD=python
)

echo [INFO] Используется Python: %PYTHON_CMD%
%PYTHON_CMD% --version
echo.

REM Определение директории установки
if "%PROGRAMFILES%"=="" set PROGRAMFILES=C:\Program Files
set INSTALL_DIR=%PROGRAMFILES%\JARVIS Ultimate

echo [INFO] Директория установки: %INSTALL_DIR%
echo.

REM Создание директории установки
if not exist "%INSTALL_DIR%" (
    echo [INFO] Создание директории...
    mkdir "%INSTALL_DIR%"
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] Не удалось создать директорию! Запустите от имени администратора.
        pause
        exit /b 1
    )
)

REM Копирование файлов
echo [INFO] Копирование файлов...
xcopy /E /I /Y /Q "%CD%\*" "%INSTALL_DIR%\*" 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Некоторые файлы не скопированы (возможно, занущены)
)

REM Установка Python зависимостей
echo.
echo [INFO] Установка Python зависимостей...
echo          Это может занять несколько минут...
%PYTHON_CMD% -m pip install --upgrade pip >nul 2>&1
%PYTHON_CMD% -m pip install -r "%INSTALL_DIR%\requirements.txt"
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Не все зависимости установлены. Проверьте подключение к интернету.
    echo           Вы можете установить их вручную: pip install -r requirements.txt
    echo.
)

REM Создание .env из .env.example
if not exist "%INSTALL_DIR%\.env" (
    echo [INFO] Создание файла .env...
    copy "%INSTALL_DIR%\.env.example" "%INSTALL_DIR%\.env" >nul 2>&1
    echo [INFO] Отредактируйте %INSTALL_DIR%\.env и добавьте ваши API ключи
) else (
    echo [INFO] Файл .env уже существует, пропускаем создание
)

REM Создание ярлыка в меню Пуск
echo [INFO] Создание ярлыка в меню Пуск...
powershell -Command "$WshShell = New-Object -comObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%APPDATA%\Microsoft\Windows\Start Menu\Programs\JARVIS Ultimate.lnk'); $Shortcut.TargetPath = '%INSTALL_DIR%\main.py'; $Shortcut.WorkingDirectory = '%INSTALL_DIR%'; $Shortcut.Description = 'JARVIS Ultimate AI Assistant'; $Shortcut.Save()" >nul 2>&1

REM Создание ярлыка на рабочем столе (опционально)
echo [INFO] Создание ярлыка на рабочем столе...
powershell -Command "$WshShell = New-Object -comObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%USERPROFILE%\Desktop\JARVIS Ultimate.lnk'); $Shortcut.TargetPath = '%INSTALL_DIR%\main.py'; $Shortcut.WorkingDirectory = '%INSTALL_DIR%'; $Shortcut.Description = 'JARVIS Ultimate AI Assistant'; $Shortcut.Save()" >nul 2>&1

REM Автозапуск (опционально)
echo [INFO] Настройка автозапуска...
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "JARVIS Ultimate" /t REG_SZ /d "\"%INSTALL_DIR%\main.py\"" /f >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo [INFO] Автозапуск включен
) else (
    echo [WARNING] Не удалось включить автозапуск
)

REM Создание директорий данных
echo [INFO] Создание директорий данных...
for %%d in (data logs plugins models backups assets) do (
    if not exist "%INSTALL_DIR%\%%d" mkdir "%INSTALL_DIR%\%%d"
)

echo.
echo ============================================================================
echo   [OK] Установка завершена!
echo ============================================================================
echo.
echo   Директория установки: %INSTALL_DIR%
echo   Запуск:              python main.py (из директории установки)
echo   Ярлык:               Рабочий стол или Меню Пуск
echo   Конфигурация:        %INSTALL_DIR%\.env
echo.
echo   ВАЖНО: Перед первым запуском отредактируйте файл .env
echo          и добавьте ваши API ключи (OPENAI_API_KEY и т.д.)
echo.
echo   Документация:        %INSTALL_DIR%\README.md
echo ============================================================================
echo.

pause
endlocal