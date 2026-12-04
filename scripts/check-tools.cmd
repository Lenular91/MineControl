@echo off
rem Verifies that the tools MineControl needs are installed.
where uv >nul 2>&1 || (
  echo [MineControl] uv est introuvable. Installation : winget install astral-sh.uv
  exit /b 1
)
where npm >nul 2>&1 || (
  echo [MineControl] Node.js est introuvable. Installation : winget install OpenJS.NodeJS.LTS
  exit /b 1
)
exit /b 0
