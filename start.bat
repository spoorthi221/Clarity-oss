@echo off
REM ============================================================================
REM Clarity - Start Backend & Frontend (Windows)
REM Usage: start.bat
REM Starts FastAPI backend and Next.js frontend in parallel
REM ============================================================================

setlocal enabledelayedexpansion

echo.
echo ============================================================================
echo                 Clarity - Start Backend and Frontend
echo ============================================================================
echo.

REM Get script directory
set "SCRIPT_DIR=%~dp0"
set "BACKEND_DIR=%SCRIPT_DIR%backend"
set "FRONTEND_DIR=%SCRIPT_DIR%frontend"

REM ============================================================================
REM Validation
REM ============================================================================

echo [*] Validating project structure...

if not exist "%BACKEND_DIR%" (
    echo [ERROR] Backend directory not found: %BACKEND_DIR%
    exit /b 1
)

if not exist "%FRONTEND_DIR%" (
    echo [ERROR] Frontend directory not found: %FRONTEND_DIR%
    exit /b 1
)

echo [OK] Project structure valid
echo.

REM ============================================================================
REM Check .env file
REM ============================================================================

if not exist "%BACKEND_DIR%\.env" (
    echo [*] .env file not found in backend/
    echo [*] Creating .env from .env.example...
    
    if not exist "%SCRIPT_DIR%.env.example" (
        echo [ERROR] .env.example not found
        exit /b 1
    )
    
    copy "%SCRIPT_DIR%.env.example" "%BACKEND_DIR%\.env" >nul
    echo [OK] .env created with placeholder values
    echo [INFO] Edit backend\.env if you have real API keys
)

echo.

REM ============================================================================
REM Setup Backend
REM ============================================================================

echo [*] Setting up backend...

if not exist "%BACKEND_DIR%\venv" (
    echo [*] Creating Python virtual environment...
    cd /d "%BACKEND_DIR%"
    python -m venv venv
    echo [OK] Virtual environment created
)

echo [*] Installing/upgrading backend dependencies...
cd /d "%BACKEND_DIR%"
call venv\Scripts\activate.bat

python -c "import fastapi" >nul 2>&1
if errorlevel 1 (
    echo [*] Installing dependencies (this may take a minute)...
    pip install --quiet -r requirements.txt
    echo [OK] Backend dependencies installed
) else (
    echo [OK] Backend dependencies already installed
)

echo.

REM ============================================================================
REM Setup Frontend
REM ============================================================================

echo [*] Setting up frontend...

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [*] Installing frontend dependencies (this may take a minute)...
    cd /d "%FRONTEND_DIR%"
    call npm install --silent
    echo [OK] Frontend dependencies installed
) else (
    echo [OK] Frontend dependencies already installed
)

echo.

REM ============================================================================
REM Start Backend
REM ============================================================================

echo [*] Starting backend...
cd /d "%BACKEND_DIR%"
call venv\Scripts\activate.bat

REM Start backend in new window
start "Clarity Backend" cmd /k "cd /d "%BACKEND_DIR%" && venv\Scripts\activate.bat && uvicorn main:app --reload --port 8000"

REM Give backend time to start
timeout /t 3 /nobreak >nul

echo [OK] Backend started
echo [INFO] API: http://localhost:8000
echo [INFO] Docs: http://localhost:8000/docs
echo.

REM ============================================================================
REM Start Frontend
REM ============================================================================

echo [*] Starting frontend...

REM Start frontend in new window
start "Clarity Frontend" cmd /k "cd /d "%FRONTEND_DIR%" && npm run dev -- --port 3000"

REM Give frontend time to start
timeout /t 4 /nobreak >nul

echo [OK] Frontend started
echo [INFO] UI: http://localhost:3000
echo.

REM ============================================================================
REM Ready!
REM ============================================================================

echo ============================================================================
echo   ✓ Both services are now running!
echo ============================================================================
echo.
echo OPEN THESE IN YOUR BROWSER:
echo   • Frontend:  http://localhost:3000
echo   • Backend:   http://localhost:8000
echo   • API Docs:  http://localhost:8000/docs
echo.
echo TIPS:
echo   • Backend will auto-reload on code changes
echo   • Frontend will hot-reload on code changes
echo   • Close the command windows to stop services
echo.
echo ============================================================================
echo.

REM Keep this window open
pause
