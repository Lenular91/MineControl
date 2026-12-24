@echo off
setlocal EnableExtensions
rem MineControl: build the Linux package (dist\MineControl-linux-<version>.tar.gz).
rem Needs uv and Node.js. Installed as explained in docs\LINUX.md.
cd /d "%~dp0.."
uv run --frozen --project backend python installer\build_linux.py %*
exit /b %ERRORLEVEL%
