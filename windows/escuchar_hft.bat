@echo off
REM Escucha 24/7 de la alta frecuencia en Hyperliquid. Doble clic para empezar; cerrar la ventana para parar.
REM Al abrir, se actualiza solo desde GitHub (sin tocar la carpeta data).
chcp 65001 >nul
cd /d "%~dp0.."
title Escucha alta frecuencia - Hyperliquid

where python >nul 2>nul
if errorlevel 1 (
  echo No encuentro Python. Instalalo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Primera vez: preparando el entorno, tarda un minuto...
  python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
)

echo Buscando actualizaciones...
".venv\Scripts\python.exe" -m copytrading.actualizar
".venv\Scripts\python.exe" -m pip install --quiet -r requirements-escucha.txt

REM El tema de ntfy NO va aqui (el repositorio es publico): se guarda en %USERPROFILE%\.escucha_ntfy.txt
if not exist "%USERPROFILE%\.escucha_ntfy.txt" (
  echo Falta el tema de ntfy para los avisos. Se crea ahora:
  ".venv\Scripts\python.exe" -m copytrading.tema_ntfy
)

:loop
".venv\Scripts\python.exe" -m copytrading.escucha
echo La escucha se detuvo. Reiniciando en 30 segundos (cierra la ventana para salir)...
timeout /t 30 >nul
goto loop
