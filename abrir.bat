@echo off
cd /d "%~dp0"
python gui.py
if errorlevel 1 (
    echo.
    echo Erro ao iniciar. Verifique se rodou instalar.bat primeiro.
    pause
)
