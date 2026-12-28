@echo off
rem Starts MySQL, the backend and the website. Close the opened windows to stop them.
cd /d "%~dp0"
if not exist backend\.env (
  echo Run the setup steps in README.md first.
  pause
  exit /b 1
)
call start_mysql.bat
if errorlevel 1 (
  pause
  exit /b 1
)
start "ResolveIQ backend" cmd /k "cd backend && .venv\Scripts\python -m uvicorn app.main:app --port 8000"
start "ResolveIQ frontend" cmd /k "cd frontend && npm run dev -- --open"
