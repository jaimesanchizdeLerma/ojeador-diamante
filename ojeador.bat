@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo No encuentro el entorno virtual. Ejecuta primero instalar.bat
    pause
    exit /b 1
)
call ".venv\Scripts\activate.bat"

rem Sin argumentos: muestra la ayuda
if "%~1"=="" (
    python -m ojeador --help
) else (
    python -m ojeador %*
)
