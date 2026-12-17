@echo off
rem Shared by the two source launchers. Variables stay in the caller's setlocal.
if not defined LOCALAPPDATA exit /b 1
set "MINECONTROL_SOURCE_PROFILE=1"
if not defined MINECONTROL_DATA_DIR set "MINECONTROL_DATA_DIR=%LOCALAPPDATA%\MineControl-preview"
if not defined MINECONTROL_PORT set "MINECONTROL_PORT=8791"
echo [MineControl] Profil des sources "%MINECONTROL_DATA_DIR%" - port %MINECONTROL_PORT%
exit /b 0
