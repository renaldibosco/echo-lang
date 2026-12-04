@echo off
title Building echolang.exe
set "SRC=%USERPROFILE%\OneDrive\Documents\GitHub\css class tvm\echo-lang"
set "OUT=%USERPROFILE%\OneDrive\Desktop\my language"
set "LOG=%USERPROFILE%\OneDrive\Desktop\my language\build_echo_log.txt"
echo Build started %date% %time% > "%LOG%"
if not exist "%SRC%\ec.py" (
  echo ENGINE NOT FOUND at %SRC% >> "%LOG%"
  dir "%SRC%" >> "%LOG%" 2>&1
  echo Engine not found. See build_echo_log.txt
  pause
  exit /b
)
cd /d "%SRC%"
echo Installing PyInstaller...
python -m pip install --upgrade pyinstaller >> "%LOG%" 2>&1
echo Building echolang.exe (this takes 1-2 minutes)...
python -m PyInstaller --onefile --console --name echolang --distpath "%OUT%" --workpath "%TEMP%\echo_build" --specpath "%TEMP%\echo_build" ec.py >> "%LOG%" 2>&1
if exist "%OUT%\echolang.exe" (
  echo BUILD OK >> "%LOG%"
  echo.
  echo DONE! echolang.exe is in "my language" on your Desktop.
) else (
  echo BUILD FAILED >> "%LOG%"
  echo Build failed. See build_echo_log.txt in my language.
)
dir "%SRC%" >> "%LOG%" 2>&1
timeout /t 10
