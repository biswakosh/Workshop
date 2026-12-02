@echo off
setlocal
set "WIN_DIR=%~dp0"

echo === Installing Workshop CMS Desktop on Windows ===
if exist "%WIN_DIR%Workshop-CMS-Setup-6.9.0-x64.exe" (
  start "" "%WIN_DIR%Workshop-CMS-Setup-6.9.0-x64.exe"
  exit /b 0
)

powershell -ExecutionPolicy Bypass -File "%WIN_DIR%install_windows.ps1"
endlocal
