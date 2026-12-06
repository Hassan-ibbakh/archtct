@echo off
rem Lance l'API (port 8000) et l'interface (port 5173) en mode developpement.
cd /d "%~dp0"
if not exist backend\.venv\Scripts\python.exe (
  echo Environnement Python absent : voir README.md, section Installation.
  pause
  exit /b 1
)
if not exist frontend\node_modules (
  echo Installation des dependances de l'interface...
  pushd frontend
  call npm install
  popd
)
start "API Metre (8000)" cmd /k "cd /d backend && set "PYTHONUTF8=1" && .venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
start "Interface Metre (5173)" cmd /k "cd /d frontend && npm run dev"
timeout /t 5 /nobreak >nul
start "" http://localhost:5173
