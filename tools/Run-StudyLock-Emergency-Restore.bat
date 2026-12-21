@echo off
setlocal
set "SCRIPT=%~dp0StudyLock-Emergency-Restore.ps1"
if not exist "%SCRIPT%" (
  echo Could not find StudyLock-Emergency-Restore.ps1 beside this BAT file.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%"
endlocal
