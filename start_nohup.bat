@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo tg bypass starting (SERVICE MODE)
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

REM 
set LOGFILE=tgws_%DATE:~-4%%DATE:~3,2%%DATE:~0,2%_%TIME:~0,2%%TIME:~3,2%%TIME:~6,2%.log
set LOGFILE=%LOGFILE: =0%

echo Starting proxy as BACKGROUND SERVICE...

REM 
echo Set WshShell = CreateObject("Wscript.Shell") > run.vbs
echo WshShell.Run "cmd /c !PYTHON_CMD! windows.py > %LOGFILE% 2>&1", 0, False >> run.vbs
wscript.exe run.vbs
del run.vbs

echo.
echo tg bypass started as SERVICE
echo log file: %LOGFILE%
echo full path: %CD%\%LOGFILE%
echo.
echo check: netstat -ano ^| findstr :1080
echo stop: taskkill /IM python.exe /F
echo.
echo You can close this window NOW - proxy continues running
pause
exit