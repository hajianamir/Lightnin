@echo off
setlocal EnableDelayedExpansion
title AegisLPS Launcher
cd /d "%~dp0"

REM ------------------------------------------------------------------
REM Usage:
REM   start.bat              install if needed, then launch the app
REM   start.bat --test       install if needed, then run the pytest suite
REM   start.bat --reinstall  delete .venv first, then do a clean install
REM   start.bat --no-web     do not start the web UI dev server window
REM ------------------------------------------------------------------
set "RUN_TESTS=0"
set "DO_REINSTALL=0"
set "FORCE_INSTALL=0"
set "NO_WEB=0"
for %%a in (%*) do (
    if /I "%%a"=="--test"      set "RUN_TESTS=1"
    if /I "%%a"=="--reinstall" ( set "DO_REINSTALL=1" & set "FORCE_INSTALL=1" )
    if /I "%%a"=="--no-web"    set "NO_WEB=1"
)

echo ============================================================
echo  AegisLPS - Advanced Lightning Protection Engineering Suite
echo  Version: 1.0.0-alpha.1 ^| Standards: IEC 62305:2024 Suite
echo ============================================================
echo.

REM ------------------------------------------------------------
REM 1. Locate a WORKING Python 3.12+ interpreter
REM ------------------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py"
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
    echo [ERROR] Python was not found on PATH.
    echo         Install Python 3.12+ from https://www.python.org/downloads/
    echo         and tick "Add python.exe to PATH", then re-run this file.
    pause
    exit /b 1
)

%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)" >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.12 or newer is required. Detected:
    %PY% --version
    echo         Install a full CPython build from https://www.python.org/downloads/
    pause
    exit /b 1
)

REM Functional health check - the standard library must import and "venv" must work.
REM Behaviour test, not a folder-layout test (some builds have unusual layouts yet work fine).
%PY% -c "import sys,os,json,math,ssl,sqlite3,subprocess,venv" >nul 2>nul
if errorlevel 1 (
    echo [ERROR] This Python installation cannot import its standard library.
    echo         Detected interpreter:
    %PY% -c "import sys; print('  ' + sys.executable)"
    echo         FIX: reinstall Python 3.12+ from https://www.python.org/downloads/
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('%PY% --version') do echo [OK] Using %%v

REM ------------------------------------------------------------
REM 2. Create / reuse an isolated virtual environment
REM ------------------------------------------------------------
if "%DO_REINSTALL%"=="1" if exist ".venv" (
    echo [..] --reinstall requested: removing existing .venv ...
    rmdir /s /q ".venv"
)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys,os,json,ssl; import pip" >nul 2>nul
    if errorlevel 1 (
        echo [WARN] Existing .venv is broken or lacks pip - rebuilding it ...
        rmdir /s /q ".venv"
        set "FORCE_INSTALL=1"
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [..] Creating virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create the virtual environment.
        pause
        exit /b 1
    )
    set "FORCE_INSTALL=1"
)
set "VPY=.venv\Scripts\python.exe"
echo [OK] Virtual environment ready.

REM Remove '~'-prefixed leftovers from any interrupted pip run.
for /d %%d in (".venv\Lib\site-packages\~*") do (
    echo [..] Removing pip leftover: %%~nxd
    rmdir /s /q "%%d" 2>nul
)

REM ------------------------------------------------------------
REM 3. Decide whether the requirements are already installed.
REM    If every required package is importable, skip the network step.
REM ------------------------------------------------------------
if "%FORCE_INSTALL%"=="0" (
    %VPY% -c "import fastapi,pydantic,uvicorn,sqlalchemy,alembic,reportlab,networkx,scipy,pint,shapely,ezdxf,httpx,pytest,docx,lxml; import aegislps_engine,aegislps_geometry,aegislps_reporting,aegislps_api,aegislps_standards" >nul 2>nul
    if not errorlevel 1 (
        echo [OK] All Python dependencies already installed - skipping download.
        goto deps_done
    )
)

echo [..] Upgrading pip ...
%VPY% -m pip install --upgrade pip --quiet --disable-pip-version-check
if errorlevel 1 echo [WARN] pip upgrade failed - continuing with the bundled pip.

echo [..] Installing Python requirements - the first run can take a few minutes ...
%VPY% -m pip install --upgrade --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install Python requirements.
    echo         Check your internet connection and try again.
    pause
    exit /b 1
)

echo [..] Installing internal AegisLPS packages in editable mode ...
%VPY% -m pip install --upgrade --disable-pip-version-check -e packages/standards-data ^
    -e packages/domain-model ^
    -e packages/geometry ^
    -e packages/reporting ^
    -e services/calculation-engine ^
    -e services/api
if errorlevel 1 (
    echo [ERROR] Failed to install internal packages.
    pause
    exit /b 1
)

:deps_done
echo [OK] Python environment is ready.

REM ------------------------------------------------------------
REM 4. Optional web frontend tooling (only if Node.js is present)
REM ------------------------------------------------------------
where node >nul 2>nul
if errorlevel 1 (
    echo [INFO] Node.js not found - the web UI will not be started.
    echo        Install Node.js 18+ from https://nodejs.org/ if you need it.
) else (
    if not exist "node_modules" (
        echo [..] Installing web frontend dependencies ...
        call npm install
        echo [OK] Web frontend dependencies installed.
    ) else (
        echo [OK] Web frontend dependencies already present.
    )
)

REM ------------------------------------------------------------
REM 4b. Start the web UI dev server in its own window
REM     (skipped with --no-web, or in --test mode)
REM ------------------------------------------------------------
if "%RUN_TESTS%"=="0" if "%NO_WEB%"=="0" (
    where node >nul 2>nul
    if not errorlevel 1 (
        echo [OK] Starting web UI dev server in a separate window ...
        start "AegisLPS Web UI" cmd /k "npm run dev --workspace=apps/web"
    )
)

REM ------------------------------------------------------------
REM 5a. Optional: run the test suite
REM ------------------------------------------------------------
if "%RUN_TESTS%"=="1" (
    echo.
    echo ============================================================
    echo  Running the AegisLPS test suite ...
    echo ============================================================
    %VPY% -m pytest tests/ -q
    echo.
    echo Test suite finished with exit code %ERRORLEVEL%.
    pause
    exit /b 0
)

REM ------------------------------------------------------------
REM 5b. Launch the application
REM ------------------------------------------------------------
echo.
echo ============================================================
echo  Starting AegisLPS backend on http://127.0.0.1:8000 ...
echo  Press Ctrl+C in this window to stop the server.
echo ============================================================
echo.
%VPY% run_aegislps.py
set "EXITCODE=%ERRORLEVEL%"

echo.
if not "%EXITCODE%"=="0" (
    echo [ERROR] The application exited with code %EXITCODE%.
) else (
    echo AegisLPS stopped.
)
pause
exit /b %EXITCODE%
