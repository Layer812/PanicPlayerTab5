@echo off
setlocal EnableExtensions
cd /d "%~dp0."
set "KIT=G:\panicCreationKit"
if not exist "%KIT%\tools\pt.py" set "KIT=%~dp0panicCreationKit"
if not exist "%KIT%\tools\pt.py" goto no_kit
set "PY=%KIT%\runtime\python\python.exe"
if not exist "%PY%" set "PY=python"
set "PYBUILD=%~dp0DENKO_R34_MASKED_CEL_FIX\tools\BUILD_R34.py"
if not exist "%PYBUILD%" goto no_script
"%PY%" "%PYBUILD%" --root "%CD%" --kit "%KIT%" --python "%PY%"
if errorlevel 1 goto fail
echo PASS: "%CD%\PAN_OUTPUT_R34\denkotrn.pan"
exit /b 0
:no_kit
echo ERROR: panicCreationKit tools\pt.py not found.
exit /b 2
:no_script
echo ERROR: R34 build script missing. Keep ZIP folder structure.
exit /b 3
:fail
echo ERROR: R34 build failed. R33 and R24 unchanged.
exit /b 4
