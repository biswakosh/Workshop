@echo off
setlocal EnableDelayedExpansion
title Workshop CMS — Windows Installer

echo ========================================================
echo   Workshop CMS — Enterprise Desktop & Worldwide Installer
echo ========================================================
echo.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "ROOT_DIR=%%~fI"

:: 1. Verify Python 3 (bundled, standard install, or py launcher)
set "PYTHON_CMD="
if exist "%ROOT_DIR%\python\python.exe" set "PYTHON_CMD=%ROOT_DIR%\python\python.exe"
if not defined PYTHON_CMD (
    for %%P in (
        "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
        "C:\Program Files\Python312\python.exe"
        "C:\Program Files\Python311\python.exe"
    ) do (
        if not defined PYTHON_CMD if exist %%P set "PYTHON_CMD=%%~P"
    )
)
if not defined PYTHON_CMD (
    py -3 --version >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)
if not defined PYTHON_CMD (
    for /f "delims=" %%F in ('where python 2^>nul') do (
        echo %%F | findstr /I "WindowsApps" >nul
        if errorlevel 1 if not defined PYTHON_CMD set "PYTHON_CMD=%%F"
    )
)

if not defined PYTHON_CMD (
    echo [INFO] Python 3 was not found on PATH. Opening Setup Installer or installing Python...
    if exist "%SCRIPT_DIR%Workshop-CMS-Setup-6.9.0-x64.exe" (
        start "" "%SCRIPT_DIR%Workshop-CMS-Setup-6.9.0-x64.exe"
        exit /b 0
    )
    echo [ERROR] Please install Python 3.10+ from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [OK] Using Python: %PYTHON_CMD%

:: 2. Set up Installation Directory in AppData
set "DEST_DIR=%LOCALAPPDATA%\WorkshopCMS"
echo [INFO] Installing Workshop CMS to: %DEST_DIR%

if not exist "%DEST_DIR%" mkdir "%DEST_DIR%"
if not exist "%DEST_DIR%\public_html" mkdir "%DEST_DIR%\public_html"
if not exist "%DEST_DIR%\ws-content" mkdir "%DEST_DIR%\ws-content"

:: 3. Copy project files from script directory to DEST_DIR
echo [INFO] Copying application files...
robocopy "%ROOT_DIR%" "%DEST_DIR%" /E /XD .git node_modules __pycache__ build dist .pytest_cache /XF .env .env.* *.db *.db-wal *.db-shm *.sqlite *.sqlite3 *.log Workshop-CMS-Setup*.exe >nul 2>&1

:: 4. Create Desktop & Start Menu Shortcuts via PowerShell
echo [INFO] Creating Desktop and Start Menu shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$WshShell = New-Object -ComObject WScript.Shell; " ^
    "$Desktop = [Environment]::GetFolderPath('Desktop'); " ^
    "$Programs = [Environment]::GetFolderPath('Programs'); " ^
    "$LauncherExe = '%DEST_DIR%\Desktop\windows\WorkshopCMS.exe'; " ^
    "$LaunchBat = '%DEST_DIR%\Desktop\windows\Workshop-CMS-Launch.bat'; " ^
    "$Target = if (Test-Path $LauncherExe) { $LauncherExe } else { $LaunchBat }; " ^
    "$IcoPath = '%DEST_DIR%\Desktop\windows\workshop.ico'; " ^
    "foreach ($Folder in @($Desktop, $Programs)) { " ^
    "  if ($Folder) { " ^
    "    $Lnk = $WshShell.CreateShortcut((Join-Path $Folder 'Workshop CMS.lnk')); " ^
    "    $Lnk.TargetPath = $Target; " ^
    "    $Lnk.WorkingDirectory = '%DEST_DIR%'; " ^
    "    $Lnk.Description = 'Workshop CMS Desktop & Worldwide Publishing Suite'; " ^
    "    if (Test-Path $IcoPath) { $Lnk.IconLocation = $IcoPath; } " ^
    "    $Lnk.Save(); " ^
    "  } " ^
    "}"

echo.
echo ========================================================
echo   Installation Completed Successfully!
echo ========================================================
echo.

if exist "%DEST_DIR%\Desktop\windows\WorkshopCMS.exe" (
    start "" "%DEST_DIR%\Desktop\windows\WorkshopCMS.exe"
) else (
    call "%DEST_DIR%\Desktop\windows\Workshop-CMS-Launch.bat"
)
endlocal
