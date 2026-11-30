@echo off
echo Stopping MediTrace...
taskkill /FI "WINDOWTITLE eq MediTrace chain*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq MediTrace app*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq MediTrace web*" /T /F >nul 2>nul
echo Done. (MySQL and MongoDB services are left running.)
timeout /t 2 >nul
