@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT_DIR=%%~fI"
if "%WORKSHOP_LOCAL_PORT%"=="" set "WORKSHOP_LOCAL_PORT=3000"

echo === Workshop CMS - Starting Local Server + Worldwide Tunnel ===
cd /d "%ROOT_DIR%"
start "Workshop CMS Server" /B python manage.py runserver 127.0.0.1:%WORKSHOP_LOCAL_PORT%
timeout /t 2 /nobreak >nul

echo Local Workshop CMS running at http://127.0.0.1:%WORKSHOP_LOCAL_PORT%/
python "%SCRIPT_DIR%tunnel_manager.py" --port %WORKSHOP_LOCAL_PORT%
endlocal
