@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
) else (
    echo No encuentro el entorno virtual. Ejecuta primero instalar.bat
    pause
    exit /b 1
)

echo ==========================================
echo   Ojeador AI - panel
echo   http://localhost:8000
echo   Ctrl+C para parar
echo ==========================================
echo.
start "" "http://localhost:8000"
python -m ojeador serve --port 8000
pause
