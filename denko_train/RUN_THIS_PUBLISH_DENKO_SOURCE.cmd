@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
set "REPO=%ROOT%PanicPlayerTab5"
if exist "%REPO%\.git" goto already_cloned
git clone --recurse-submodules https://github.com/Layer812/PanicPlayerTab5.git "%REPO%"
if errorlevel 1 goto fail
:already_cloned
python "%ROOT%PUBLISH_DENKO_SOURCE.py" --repo "%REPO%"
if errorlevel 1 goto fail
echo PASS: Denko source was committed and pushed to GitHub main.
exit /b 0
:fail
echo ERROR: Source Git publication failed. No force push or flash was attempted.
exit /b 2
