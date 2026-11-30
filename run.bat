@echo off
rem MediTrace quick start: dependencies must already be installed.
cd /d "%~dp0"

start "MediTrace chain" cmd /k "cd /d ""%~dp0blockchain"" && npx hardhat node"
echo Waiting for the blockchain node...
python backend\wait_for_port.py 127.0.0.1 8545 120

rem The Hardhat chain starts empty every time, so redeploy the contract and reload demo data.
pushd backend
python manage.py reset
popd

start "MediTrace app" cmd /k "cd /d ""%~dp0backend"" && python app.py"
start "MediTrace web" cmd /k "cd /d ""%~dp0frontend"" && npm run dev"

python backend\wait_for_port.py 127.0.0.1 5173 60
start "" http://localhost:5173
