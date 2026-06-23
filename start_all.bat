@echo off
echo ============================================
echo     TrustNet - AI Fraud Detection System
echo ============================================
echo.
echo Starting Backend...
start "TrustNet Backend" cmd /k "cd /d %~dp0backend && call venv\Scripts\activate && uvicorn app.main:app --host 0.0.0.0 --port 8000"

timeout /t 5 /nobreak >nul

echo Starting Frontend...
start "TrustNet Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 3 /nobreak >nul

echo.
echo ============================================
echo  TrustNet is running!
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:5173
echo  API Docs: http://localhost:8000/docs
echo ============================================
echo.
pause