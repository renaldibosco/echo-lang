@echo off
setlocal
title my language - Echo
set "EC=%~dp0echolang.exe"
if not exist "%EC%" (
  echo Cannot find echolang.exe at:
  echo   %EC%
  echo Move this folder or tell Claude the new place.
  pause
  exit /b
)
:menu
cls
echo ==========================================
echo    MY LANGUAGE  -  Echo
echo ==========================================
echo   1  Type Echo code yourself   (echo^> prompt)
echo   2  Calculator
echo   3  Guessing game
echo   4  Rock Paper Scissors
echo   5  Quiz game
echo   6  To-do list
echo   7  Password checker
echo   P  PRIMER CHECKER  (biology lab tool)
echo   8  Run a LESSON  (1 to 14)
echo   9  Run a DEMO    (list)
echo   V  Open this folder in VS Code
echo   M  Open the MANUAL
echo   Q  Quit
echo ------------------------------------------
set "pick="
set /p "pick=Choose: "
if /i "%pick%"=="1" "%EC%"
if /i "%pick%"=="2" "%EC%" "%~dp0programs\calculator.echo"
if /i "%pick%"=="3" "%EC%" "%~dp0programs\guessing_game.echo"
if /i "%pick%"=="4" "%EC%" "%~dp0programs\rock_paper_scissors.echo"
if /i "%pick%"=="5" "%EC%" "%~dp0programs\quiz_game.echo"
if /i "%pick%"=="6" "%EC%" "%~dp0programs\todo_list.echo"
if /i "%pick%"=="7" "%EC%" "%~dp0programs\password_checker.echo"
if /i "%pick%"=="P" pushd "%~dp0programs" & "%EC%" "%~dp0programs\primer_checker.echo" & popd
if /i "%pick%"=="8" goto lesson
if /i "%pick%"=="9" goto demo
if /i "%pick%"=="V" ( start "" code "%~dp0" & goto menu )
if /i "%pick%"=="M" ( start "" "%~dp0MANUAL.md" & goto menu )
if /i "%pick%"=="Q" exit /b
echo.
pause
goto menu

:lesson
echo.
dir /b "%~dp0lessons\*.echo"
echo.
set "n="
set /p "n=Lesson number as two digits (01 to 14): "
for %%f in ("%~dp0lessons\%n%_*.echo") do "%EC%" "%%f"
echo.
pause
goto menu

:demo
echo.
dir /b "%~dp0demos\*.echo"
echo.
set "d="
set /p "d=Type the demo name (like primes): "
if exist "%~dp0demos\%d%.echo" ( "%EC%" "%~dp0demos\%d%.echo" ) else ( echo No demo with that name. )
echo.
pause
goto menu
