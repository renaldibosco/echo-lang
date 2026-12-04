@echo off
rem Drag any .echo file and drop it on this file to run it.
set "EC=%~dp0echolang.exe"
if "%~1"=="" (
  echo Drag an .echo file onto this icon to run it.
  pause
  exit /b
)
"%EC%" "%~1"
echo.
pause
