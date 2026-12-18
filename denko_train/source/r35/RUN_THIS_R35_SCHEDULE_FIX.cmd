@echo off
setlocal EnableExtensions
cd /d "%~dp0."
set "KIT=G:\panicCreationKit"
if not exist "%KIT%\tools\pt.py" set "KIT=%~dp0panicCreationKit"
if not exist "%KIT%\tools\pt.py" goto no_kit
set "PY=%KIT%\runtime\python\python.exe"
if not exist "%PY%" set "PY=python"
set "BUILD=%~dp0DENKO_R35_FIX_SCHEDULE_NATIVE\BUILD_R35.py"
if not exist "%BUILD%" goto no_script
"%PY%" "%BUILD%" --root "%CD%" --kit "%KIT%" --python "%PY%"
if errorlevel 1 goto fail
echo.
echo PASS: %CD%\PAN_OUTPUT_R35\denkotrn.pan
exit /b 0
:no_kit
echo ERROR: panicCreationKit missing. Check G:\panicCreationKit\tools\pt.py
exit /b 2
:no_script
echo ERROR: BUILD_R35.py missing. Extract the ZIP including its folder.
exit /b 3
:fail
echo ERROR: R35 build failed. R34 was not modified.
exit /b 4
