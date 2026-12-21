@echo off
setlocal EnableExtensions
rem Development: backend with auto-reload (new window) + Vite dev server (this window).
rem Uses a separate data directory (%LOCALAPPDATA%\MineControl-dev) unless
rem MINECONTROL_DATA_DIR is set.
cd /d "%~dp0.."
call scripts\check-tools.cmd || exit /b 1
if not defined LOCALAPPDATA exit /b 1
set "MINECONTROL_SOURCE_PROFILE=1"
if not defined MINECONTROL_DATA_DIR set "MINECONTROL_DATA_DIR=%LOCALAPPDATA%\MineControl-dev"

pushd backend
call uv sync --frozen --quiet || goto :fail
.venv\Scripts\python.exe ..\scripts\build_fk.py || echo [MineControl] Module Paper facultatif indisponible.
popd
pushd frontend
if not exist node_modules\ (
  call npm ci --no-audit --no-fund || goto :fail
)
popd

echo [MineControl] Donnees de developpement : %MINECONTROL_DATA_DIR%
start "MineControl backend (dev)" /d "%CD%\backend" cmd /k uv run --frozen minecontrol --reload
echo [MineControl] Interface : http://127.0.0.1:5173/ (Ctrl+C pour arreter)
cd frontend
call npm run dev
exit /b %ERRORLEVEL%

:fail
echo [MineControl] Echec de la preparation, voir les messages ci-dessus.
exit /b 1
