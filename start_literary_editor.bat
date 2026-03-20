@echo off
chcp 65001 >nul 2>&1
title Literary Editor Agent Launcher

set BACKEND_PORT=8000
set FRONTEND_PORT=5173

:: Check if backend is already running
netstat -ano | findstr ":%BACKEND_PORT% " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    set BACKEND_RUNNING=1
) else (
    set BACKEND_RUNNING=0
)

:: Check if frontend is already running
netstat -ano | findstr ":%FRONTEND_PORT% " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    set FRONTEND_RUNNING=1
) else (
    set FRONTEND_RUNNING=0
)

:: If both running, show popup and open browser
if %BACKEND_RUNNING%==1 if %FRONTEND_RUNNING%==1 (
    echo [INFO] Backend :%BACKEND_PORT% and Frontend :%FRONTEND_PORT% are already running.
    powershell -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('Literary Editor is already running!`n`nBackend: http://localhost:%BACKEND_PORT%`nFrontend: http://localhost:%FRONTEND_PORT%', 'Literary Editor Agent', 'OK', 'Information')"
    start http://localhost:%FRONTEND_PORT%
    exit /b 0
)

echo ============================================
echo   Literary Editor Agent - Starting...
echo ============================================
echo.

:: Start backend in a new window
if %BACKEND_RUNNING%==0 (
    echo [START] Backend on port %BACKEND_PORT%...
    start "Literary Editor - Backend" cmd /k "cd /d E:\openviking && uv run uvicorn literary_editor.backend.app.main:app --reload --port %BACKEND_PORT%"
) else (
    echo [SKIP] Backend already running on port %BACKEND_PORT%
)

:: Start frontend in a new window
if %FRONTEND_RUNNING%==0 (
    echo [START] Frontend on port %FRONTEND_PORT%...
    start "Literary Editor - Frontend" cmd /k "cd /d E:\openviking\literary_editor\frontend && npm run dev"
) else (
    echo [SKIP] Frontend already running on port %FRONTEND_PORT%
)

:: Wait for frontend to be ready then open browser
echo.
echo Waiting for services to start...
set /a TRIES=0
:wait_loop
if %TRIES% geq 30 (
    echo [WARN] Timeout waiting for frontend. Please open http://localhost:%FRONTEND_PORT% manually.
    goto :done
)
timeout /t 1 /nobreak >nul
netstat -ano | findstr ":%FRONTEND_PORT% " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [OK] Services are up!
    timeout /t 1 /nobreak >nul
    start http://localhost:%FRONTEND_PORT%
    goto :done
)
set /a TRIES+=1
goto :wait_loop

:done
echo.
echo ============================================
echo   Backend:  http://localhost:%BACKEND_PORT%
echo   Frontend: http://localhost:%FRONTEND_PORT%
echo   API Docs: http://localhost:%BACKEND_PORT%/docs
echo ============================================
