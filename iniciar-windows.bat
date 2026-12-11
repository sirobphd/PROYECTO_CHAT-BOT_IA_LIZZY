@echo off
chcp 65001 >nul
title LIZZY
cd /d "%~dp0"
where py >nul 2>nul && (py -3 server.py & goto fin)
where python >nul 2>nul && (python server.py & goto fin)
echo.
echo No se encontro Python en esta computadora.
echo Instalalo gratis desde https://www.python.org/downloads/
echo (marca la casilla "Add python.exe to PATH" al instalar) y vuelve a abrir este archivo.
echo.
:fin
pause
