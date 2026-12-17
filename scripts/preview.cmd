@echo off
setlocal EnableExtensions
rem Run a production build against a separate, persistent preview profile.
if not defined LOCALAPPDATA exit /b 1
set "MINECONTROL_DATA_DIR=%LOCALAPPDATA%\MineControl-preview"
set "MINECONTROL_PORT=8791"
echo [MineControl] Donnees de test : %MINECONTROL_DATA_DIR%
call "%~dp0..\start.cmd"
exit /b %ERRORLEVEL%
