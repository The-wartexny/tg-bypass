@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo tg bypass starting
echo.

REM 
ver | find "6.1" >nul
if %errorlevel% equ 0 (
    set WIN7=true
    echo Windows 7 detected
) else (
    set WIN7=false
    echo Windows 10/11 detected
)

REM 
set PYTHON_CMD=
for %%v in (3.13 3.12 3.11 3.10 3.9 3.8) do (
    where py -%%v >nul 2>&1
    if !errorlevel! equ 0 (
        set PYTHON_CMD=py -%%v
        echo python found %%v
        goto :found
    )
)

REM
where python >nul 2>&1
if !errorlevel! equ 0 (
    set PYTHON_CMD=python
    echo find python in path
    goto :found
)

echo python not found
echo install python version 3.8+
pause
exit /b 1

:found
echo.

REM
if "%WIN7%"=="true" (
    echo Windows 7 - using requirements-win7.txt
    !PYTHON_CMD! -m pip install -r requirements-win7.txt >nul 2>&1
) else (
    echo Windows 10/11 - using requirements.txt
    !PYTHON_CMD! -m pip install -r requirements.txt >nul 2>&1
)

if %errorlevel% neq 0 (
    echo failed install requirements
    if "%WIN7%"=="true" (
        !PYTHON_CMD! -m pip install -r requirements-win7.txt
    ) else (
        !PYTHON_CMD! -m pip install -r requirements.txt
    )
) else (
    echo requirements installed
)

echo.
start /B !PYTHON_CMD! windows.py

timeout /t 2 /nobreak >nul
pause