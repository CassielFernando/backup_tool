@echo off
cd /d "%~dp0"
echo ================================================
echo   Backup Tool - Gerando executavel (.exe)
echo ================================================
echo.

python create_icon.py

echo Compilando... (pode levar 2-4 minutos)
echo.

pyinstaller ^
  --onefile ^
  --windowed ^
  --name "BackupTool" ^
  --icon "icon.ico" ^
  --add-data "icon.ico;." ^
  --collect-data customtkinter ^
  --hidden-import PIL.Image ^
  gui.py

if errorlevel 1 (
    echo.
    echo ERRO ao gerar o executavel.
    pause
    exit /b 1
)

echo.
echo ================================================
echo   Executavel gerado em:
echo   dist\BackupTool.exe
echo ================================================
pause
