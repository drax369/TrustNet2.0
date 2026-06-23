@echo off
echo Starting TrustNet Frontend...
cd /d %~dp0frontend
npm run dev
pause