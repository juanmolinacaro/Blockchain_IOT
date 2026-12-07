@echo off
REM Crea un tema NUEVO y privado de ntfy para los avisos (se guarda fuera del repositorio).
chcp 65001 >nul
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m copytrading.tema_ntfy
echo.
echo Ahora cierra la ventana de la escucha y abrela de nuevo (escuchar_hft.bat).
pause
