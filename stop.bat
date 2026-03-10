@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo tg bypass service stopping
echo.

set KILLED=0

REM 
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :1080') do (
    if not "%%a"=="0" (
        echo Found process PID: %%a
        taskkill /F /PID %%a >nul 2>&1
        if !errorlevel! equ 0 (
            echo killed process %%a
            set KILLED=1
        )
    )
)

REM 
if %KILLED%==0 (
    echo No process found on port 1080
)

echo.
echo stopping...
taskkill /F /IM python.exe >nul 2>&1

echo.
echo service stopped
echo.
pause