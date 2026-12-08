@echo off
setlocal EnableExtensions
rem MineControl: build the Windows installer (dist\MineControl-Setup-<version>.exe).
rem Needs uv, Node.js and Inno Setup (winget install JRSoftware.InnoSetup).
rem Option: --skip-installer to stop after installer\build\MineControl.
cd /d "%~dp0.."
uv run --frozen --project backend python installer\build_installer.py %*
exit /b %ERRORLEVEL%
