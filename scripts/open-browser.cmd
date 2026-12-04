@echo off
rem Opens MineControl in the default browser as soon as the backend answers.
set "URL=http://127.0.0.1:%MINECONTROL_PORT%"
for /l %%i in (1,1,60) do (
  curl.exe -s -f -o nul "%URL%/api/v1/health" && (
    start "" "%URL%/"
    exit /b 0
  )
  ping -n 2 127.0.0.1 >nul
)
echo [MineControl] Le backend ne repond pas : ouvrez %URL%/ manuellement.
exit /b 1
