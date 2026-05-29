@echo off
echo ========================================
echo P2P Agent System - Windows Setup
echo ========================================
echo.

REM Check if PostgreSQL is installed
where psql >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] PostgreSQL is not installed or not in PATH
    echo.
    echo Please install PostgreSQL from: https://www.postgresql.org/download/windows/
    echo After installation, add PostgreSQL bin directory to PATH
    echo Example: C:\Program Files\PostgreSQL\15\bin
    echo.
    pause
    exit /b 1
)

echo [OK] PostgreSQL found
echo.

REM Check Python
python --version >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in PATH
    echo Please install Python 3.10+ from: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [OK] Python found
python --version
echo.

REM Create directories
echo Creating directories...
if not exist "uploads" mkdir uploads
if not exist "logs" mkdir logs
echo [OK] Directories created
echo.

REM Create .env file
if not exist ".env" (
    echo Creating .env file...
    copy .env.example .env
    echo [OK] .env file created
    echo [IMPORTANT] Please edit .env file with your credentials!
    echo.
) else (
    echo [OK] .env file already exists
    echo.
)

REM Install Python dependencies
echo.
set /p install_deps="Install Python dependencies? (y/n): "
if /i "%install_deps%"=="y" (
    echo Installing dependencies...
    pip install -r requirements.txt
    if %ERRORLEVEL% EQU 0 (
        echo [OK] Dependencies installed
    ) else (
        echo [ERROR] Failed to install dependencies
        pause
        exit /b 1
    )
) else (
    echo [SKIP] Skipping dependency installation
)
echo.

REM Database setup
echo ========================================
echo Database Setup
echo ========================================
echo.
echo Please enter your PostgreSQL credentials:
set /p PGUSER="PostgreSQL username (default: postgres): "
if "%PGUSER%"=="" set PGUSER=postgres

set /p PGPASSWORD="PostgreSQL password: "
if "%PGPASSWORD%"=="" (
    echo [ERROR] Password is required
    pause
    exit /b 1
)

set /p PGHOST="PostgreSQL host (default: localhost): "
if "%PGHOST%"=="" set PGHOST=localhost

set /p PGPORT="PostgreSQL port (default: 5432): "
if "%PGPORT%"=="" set PGPORT=5432

echo.
echo Creating database 'p2p_erp'...
set PGPASSWORD=%PGPASSWORD%
psql -U %PGUSER% -h %PGHOST% -p %PGPORT% -c "CREATE DATABASE p2p_erp;" 2>nul
if %ERRORLEVEL% EQU 0 (
    echo [OK] Database created
) else (
    echo [INFO] Database might already exist, continuing...
)
echo.

echo Running schema.sql...
psql -U %PGUSER% -h %PGHOST% -p %PGPORT% -d p2p_erp -f db\schema.sql
if %ERRORLEVEL% EQU 0 (
    echo [OK] Schema created
) else (
    echo [ERROR] Failed to create schema
    pause
    exit /b 1
)
echo.

echo Loading seed data...
psql -U %PGUSER% -h %PGHOST% -p %PGPORT% -d p2p_erp -f db\seed_data.sql
if %ERRORLEVEL% EQU 0 (
    echo [OK] Seed data loaded
) else (
    echo [ERROR] Failed to load seed data
    pause
    exit /b 1
)
echo.

REM Update .env with database URL
echo Updating .env with database connection...
powershell -Command "(Get-Content .env) -replace 'DATABASE_URL=.*', 'DATABASE_URL=postgresql://%PGUSER%:%PGPASSWORD%@%PGHOST%:%PGPORT%/p2p_erp' | Set-Content .env"
echo [OK] .env updated
echo.

echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo Next steps:
echo 1. Edit .env file and add your GROQ_API_KEY
echo    Get free key from: https://console.groq.com
echo.
echo 2. Start the application:
echo    python main.py
echo.
echo 3. Open the dashboard:
echo    Open frontend\dashboard.html in your browser
echo.
echo 4. Test the API:
echo    curl http://localhost:8000/health
echo.
pause

@REM Made with Bob
