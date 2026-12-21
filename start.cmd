@echo off
setlocal EnableExtensions
rem MineControl: build the interface, start the backend, open the browser.
rem Ctrl+C stops MineControl (running servers are stopped cleanly first).
rem Options (environment): MINECONTROL_PORT (8791), MINECONTROL_DATA_DIR,
rem MINECONTROL_NO_BROWSER=1 to not open the browser.
cd /d "%~dp0"
call scripts\check-tools.cmd || exit /b 1
call scripts\source-profile.cmd || exit /b 1

echo [MineControl] Preparation du backend...
pushd backend
call uv sync --frozen --quiet || goto :fail
.venv\Scripts\python.exe ..\scripts\build_fk.py || echo [MineControl] Module Paper facultatif indisponible.
popd

echo [MineControl] Construction de l'interface...
pushd frontend
if not exist node_modules\ (
  call npm ci --no-audit --no-fund || goto :fail
)
call npm run --silent build:app || goto :fail
popd

if not defined MINECONTROL_NO_BROWSER start "" /b cmd /c scripts\open-browser.cmd
echo [MineControl] Demarrage sur http://127.0.0.1:%MINECONTROL_PORT%/ (Ctrl+C pour arreter)
cd backend
uv run --frozen minecontrol
exit /b %ERRORLEVEL%

:fail
echo [MineControl] Echec de la preparation, voir les messages ci-dessus.
exit /b 1
