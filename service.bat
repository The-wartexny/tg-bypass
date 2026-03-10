@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

:MENU
cls
echo     __            __
echo    / /_____ _    / /_  __  ______  ____ ___________
echo   / __/ __ `/   / __ \/ / / / __ \/ __ `/ ___/ ___/
echo  / /_/ /_/ /   / /_/ / /_/ / /_/ / /_/ (__  ^|__  )
echo  \__/\__, /   /_.___/\__, / .___/\__,_/____/____/
echo     /____/          /____/_/
echo.
echo fork by wartexny
echo.
echo ===========================================
echo.
echo [1] start service
echo [2] start service [nohup]
echo [3] stop service
echo [4] autostart service
echo [5] check status
echo [6] view logs
echo [7] delete log file
echo.
echo ===========================================
echo.

set /p choice="select option: "

if "%choice%"=="1" goto start
if "%choice%"=="2" goto start_nohup
if "%choice%"=="3" goto stop
if "%choice%"=="4" goto autostart
if "%choice%"=="5" goto status
if "%choice%"=="6" goto logs
if "%choice%"=="7" goto delete_logs

echo invalid option
timeout /t 2 /nobreak >nul
goto menu

:start
cls
echo starting service...
call start.bat
goto menu

:start_nohup
cls
echo starting service [nohup]...
call start_nohup.bat
goto menu

:stop
cls
echo stopping service...

set killed=0
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :1080') do (
    if not "%%a"=="0" (
        echo found process pid: %%a
        taskkill /f /pid %%a >nul 2>&1
        if !errorlevel! equ 0 (
            echo killed process %%a
            set killed=1
        )
    )
)

taskkill /f /im python.exe >nul 2>&1
echo service stopped
pause
goto menu

:autostart
cls
echo creating autostart task...

schtasks /query /tn "tgwsproxy" >nul 2>&1
if %errorlevel% equ 0 (
    schtasks /delete /tn "tgwsproxy" /f >nul 2>&1
)

schtasks /create /tn "tgwsproxy" /tr "'%cd%\start_nohup.bat'" /sc onlogon /rl highest /f >nul 2>&1

if %errorlevel% equ 0 (
    echo autostart created successfully
) else (
    echo failed to create autostart
)
pause
goto menu

:status
cls
echo checking service status...
echo.

netstat -ano | findstr :1080 >nul 2>&1
if %errorlevel% equ 0 (
    echo service is running
    echo.
    echo active connections:
    netstat -ano | findstr :1080
) else (
    echo service is stopped
)

echo.
pause
goto menu

:logs
cls
echo available log files:
echo ====================
dir tgws_*.log 2>nul

echo.
set /p logfile="enter log filename (or press enter for latest): "

if "%logfile%"=="" (
    for /f "delims=" %%a in ('dir /b /od tgws_*.log 2^>nul') do set latest=%%a
    if defined latest (
        echo.
        echo displaying latest log: %latest%
        echo ===========================================
        type "%latest%"
    ) else (
        echo no log files found
    )
) else (
    if exist "%logfile%" (
        echo.
        echo displaying %logfile%
        echo ===========================================
        type "%logfile%"
    ) else (
        echo file not found
    )
)

echo.
pause
goto menu

:delete_logs
cls
echo log files:
dir tgws_*.log 2>nul

echo.
set /p confirm="delete all log files? (y/n): "

if "%confirm%"=="y" (
    del tgws_*.log >nul 2>&1
    echo log files deleted
) else (
    echo cancelled
)

pause
goto menu