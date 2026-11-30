@echo off
setlocal EnableExtensions
title MediTrace launcher
cd /d "%~dp0"

echo ==========================================================
echo   MediTrace - one-click start (no Docker)
echo ==========================================================
echo.

rem ---------- prerequisites ----------
where python >nul 2>nul || (echo [X] Python not found on PATH. Install Python 3.11+ and tick "Add to PATH". & goto :fail)
where node   >nul 2>nul || (echo [X] Node.js not found on PATH. Install Node 20+ from nodejs.org. & goto :fail)
where npm    >nul 2>nul || (echo [X] npm not found on PATH. & goto :fail)

python backend\wait_for_port.py 127.0.0.1 3306 3 || (
  echo [X] MySQL is not running on port 3306.
  echo     Start it: Win+R ^> services.msc ^> "MySQL80" ^> Start   ^(or run: net start MySQL80 as admin^)
  goto :fail
)
python backend\wait_for_port.py 127.0.0.1 27017 3 || (
  echo [X] MongoDB is not running on port 27017.
  echo     Start it: Win+R ^> services.msc ^> "MongoDB" ^> Start   ^(or run: net start MongoDB as admin^)
  goto :fail
)
echo [OK] Python, Node, MySQL and MongoDB found.

rem ---------- MySQL root password (asked once, saved in backend\.env) ----------
if not exist "backend\.env" (
  echo.
  set /p "MT_ROOTPW=Enter your MySQL root password (saved to backend\.env): "
  call :writeenv
)

rem ---------- first-time installs ----------
if not exist "backend\.deps_installed" (
  echo.
  echo [..] Installing Python packages ^(first run only^)...
  python -m pip install -r backend\requirements.txt || goto :fail
  echo done> "backend\.deps_installed"
)
if not exist "blockchain\node_modules" (
  echo [..] Installing blockchain packages ^(first run only^)...
  pushd blockchain & call npm install --no-audit --no-fund & popd
  if not exist "blockchain\node_modules" goto :fail
)
if not exist "frontend\node_modules" (
  echo [..] Installing frontend packages ^(first run only^)...
  pushd frontend & call npm install --no-audit --no-fund & popd
  if not exist "frontend\node_modules" goto :fail
)
if not exist "frontend\dist\index.html" (
  echo [..] Building the web interface...
  pushd frontend & call npm run build & popd
  if not exist "frontend\dist\index.html" goto :fail
)

rem ---------- stop old windows from a previous run ----------
taskkill /FI "WINDOWTITLE eq MediTrace chain*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq MediTrace app*" /T /F >nul 2>nul

rem ---------- blockchain node ----------
echo.
echo [..] Starting the local blockchain (Hardhat) in a new window...
start "MediTrace chain" /min cmd /k "cd /d ""%~dp0blockchain"" && npx hardhat node"
python backend\wait_for_port.py 127.0.0.1 8545 120 || (echo [X] Blockchain node did not start. See the "MediTrace chain" window. & goto :fail)
echo [OK] Blockchain node running on port 8545.

rem ---------- database + contract + demo data ----------
rem The Hardhat chain lives in memory, so MySQL/MongoDB are reset with it on every start.
echo.
echo [..] Creating database, deploying contract and loading demo data...
pushd backend
python manage.py reset
if errorlevel 1 (
  popd
  echo.
  echo [X] Setup failed. If MySQL said "Access denied for user 'root'", your password is wrong:
  echo     delete backend\.env and run start.bat again.
  goto :fail
)
popd

rem ---------- application ----------
echo.
echo [..] Starting MediTrace in a new window...
start "MediTrace app" cmd /k "cd /d ""%~dp0backend"" && python app.py"
python backend\wait_for_port.py 127.0.0.1 5000 60 || (echo [X] App did not start. See the "MediTrace app" window. & goto :fail)
start "" http://localhost:5000

echo.
echo ==========================================================
echo   MediTrace is running at  http://localhost:5000
echo   Log in as careplus / sunrise / seva / inspector
echo   Password: Meditrace@123
echo   Keep the "MediTrace chain" and "MediTrace app" windows open.
echo   To stop everything, run stop.bat
echo ==========================================================
pause
exit /b 0

:writeenv
python -c "import sys; open(r'backend\.env','w').write('MYSQL_ROOT_PASSWORD='+sys.argv[1]+'\n')" "%MT_ROOTPW%"
exit /b 0

:fail
echo.
echo Start-up stopped. Fix the problem above and run start.bat again.
pause
exit /b 1
