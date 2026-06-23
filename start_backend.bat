@echo off
echo Starting TrustNet Backend...
cd /d %~dp0backend
call venv\Scripts\activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
pause