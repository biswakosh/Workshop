@echo off
setlocal EnableDelayedExpansion
title Workshop CMS Desktop

set "WIN_DIR=%~dp0"
for %%I in ("%WIN_DIR%..\..") do set "ROOT_DIR=%%~fI"

if not exist "%ROOT_DIR%\Desktop\workshop_desktop.py" (
    set "ROOT_DIR=%LOCALAPPDATA%\WorkshopCMS"
)

echo Starting Workshop CMS Desktop...
cd /d "%ROOT_DIR%"

:: 1. Prefer bundled embeddable Python if installed via Setup.exe
if exist "%ROOT_DIR%\python\python.exe" (
    "%ROOT_DIR%\python\python.exe" "%ROOT_DIR%\Desktop\workshop_desktop.py" %*
    exit /b %errorlevel%
)

:: 2. Search system Python (skipping Microsoft Store WindowsApps stub)
for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "C:\Program Files\Python313\python.exe"
    "C:\Program Files\Python312\python.exe"
    "C:\Program Files\Python311\python.exe"
) do (
    if exist %%P (
        %%P "%ROOT_DIR%\Desktop\workshop_desktop.py" %*
        exit /b %errorlevel%
    )
)

py -3 --version >nul 2>&1
if not errorlevel 1 (
    py -3 "%ROOT_DIR%\Desktop\workshop_desktop.py" %*
    exit /b %errorlevel%
)

for /f "delims=" %%F in ('where python 2^>nul') do (
    echo %%F | findstr /I "WindowsApps" >nul
    if errorlevel 1 (
        "%%F" "%ROOT_DIR%\Desktop\workshop_desktop.py" %*
        exit /b %errorlevel%
    )
)

echo [ERROR] Python 3 was not found. Please run Workshop-CMS-Setup-6.9.0-x64.exe (which includes Python) or install Python from https://www.python.org/downloads/
pause
endlocal
