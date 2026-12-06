@echo off
setlocal enabledelayedexpansion
echo ========================================================
echo   Iniciando DermaGuard AI (Backend FastAPI + Frontend)
echo ========================================================

if not exist "%~dp0backend\.venv\Scripts\python.exe" (
    echo [ERROR] No se encontro el entorno virtual en backend\.venv
    echo Ejecuta primero: cd backend ^&^& python -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "%~dp0frontend\node_modules" (
    echo [ERROR] No se encontro frontend\node_modules
    echo Ejecuta primero: cd frontend ^&^& npm install
    pause
    exit /b 1
)

if not exist "%~dp0backend\.env" (
    echo [AVISO] No existe backend\.env. El sistema operara en contingencia local/matematica.
    echo Puedes crear uno copiando backend\.env.example a backend\.env
)

REM Iniciar Backend en una nueva ventana
start "DermaGuard AI - Backend (FastAPI :8000)" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000"

REM Iniciar Frontend en una nueva ventana
start "DermaGuard AI - Frontend (Vite :5173)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

REM Esperar 3 segundos y abrir el navegador en localhost:5173
timeout /t 3 /nobreak >nul
start http://localhost:5173

echo ========================================================
echo   Servicios lanzados:
echo   - Backend:  http://127.0.0.1:8000/health
echo   - Frontend: http://localhost:5173
echo ========================================================
