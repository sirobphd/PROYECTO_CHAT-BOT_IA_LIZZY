@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Preparando LIZZY...
where python >nul 2>nul
if errorlevel 1 (
  echo No se encontro Python. Abriendo LIZZY sin IA (solo guia de temas)...
  start "" "%~dp0index.html"
  pause
  exit /b
)
python -m pip install -q -r requirements.txt
python server.py
pause
