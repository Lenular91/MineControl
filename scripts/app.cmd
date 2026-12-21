@echo off
setlocal EnableExtensions
rem MineControl in its own window, from the sources (as installed, ADR 0030).
rem Same isolated preview profile as start.cmd. "Quitter" stops the app.
cd /d "%~dp0.."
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

echo [MineControl] Ouverture de la fenetre MineControl...
start "" "%CD%\backend\.venv\Scripts\pythonw.exe" -m minecontrol.tray
exit /b 0

:fail
echo [MineControl] Echec de la preparation, voir les messages ci-dessus.
exit /b 1
