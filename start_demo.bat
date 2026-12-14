@echo off
rem Starts u-FIR on the demo database (data\ufir.db). Use this on the day.
rem For practice runs use start_rehearsal.bat, which works on a copy and leaves the demo database as it is.
title u-FIR - DEMO database
cd /d "%~dp0backend"
echo.
echo   u-FIR is starting on the DEMO database.
echo   Open http://127.0.0.1:8000 in Chrome.  Close this window to stop it.
echo.
.venv\Scripts\uvicorn.exe ufir.api:app --port 8000
pause
