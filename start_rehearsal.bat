@echo off
rem Starts u-FIR on a fresh COPY of the demo database, for practice runs.
rem Cases you register while practising go into the copy only, so the demo database, its crime numbers
rem and its audit trail stay exactly as they are. Every start makes a new copy.
title u-FIR - REHEARSAL copy (the demo database is not touched)
cd /d "%~dp0backend"
.venv\Scripts\python.exe -c "import sqlite3; a=sqlite3.connect('file:../data/ufir.db?mode=ro', uri=True); b=sqlite3.connect('../data/ufir.backup-rehearsal.db'); a.backup(b); b.close(); a.close(); print('  Copied the demo database for this practice run.')"
if errorlevel 1 (
  echo   Could not copy the demo database. Nothing was started.
  pause
  exit /b 1
)
set UFIR_DB_PATH=%~dp0data\ufir.backup-rehearsal.db
echo.
echo   u-FIR is starting on a REHEARSAL copy. The demo database is not touched.
echo   Open http://127.0.0.1:8000 in Chrome.  Close this window to stop it.
echo.
.venv\Scripts\uvicorn.exe ufir.api:app --port 8000
pause
