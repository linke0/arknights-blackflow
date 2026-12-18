@echo off
chcp 65001 >nul
cd /d "%~dp0backend"

echo.
echo  ============================================
echo   HeiLiu Backend (FastAPI + SQLite)
echo  ============================================
echo   Local : http://127.0.0.1:8000/
echo   LAN   : http://YOUR-LAN-IP:8000/   (run ipconfig)
echo   API   : http://127.0.0.1:8000/docs
echo.
echo   Listening on 0.0.0.0 so phones on the same
echo   Wi-Fi can connect. Windows Firewall may ask
echo   for permission the first time - allow it on
echo   private networks.
echo.
echo   Close this window to stop the server.
echo.

REM 0.0.0.0 = reachable from LAN. Use 127.0.0.1 if you want local-only.
python -m uvicorn app:app --host 0.0.0.0 --port 8000

if errorlevel 1 (
  echo.
  echo  [ERROR] Start failed. Run this first:
  echo     pip install -r requirements.txt
  pause
)
