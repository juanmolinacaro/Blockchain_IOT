@echo off
REM Guarda el token de GitHub (solo lectura) para que la escucha se actualice con el repositorio privado.
REM El token se guarda en %USERPROFILE%\.escucha_github.txt: nunca en el repositorio ni en el chat.
chcp 65001 >nul
cd /d "%~dp0.."
".venv\Scripts\python.exe" -c "import getpass,pathlib;t=getpass.getpass('Pega el token de GitHub (no se vera) y pulsa Enter: ').strip();p=pathlib.Path.home()/'.escucha_github.txt';t and p.write_text(t,encoding='utf-8');print('Guardado en',p if t else '(vacio: no se guardo nada)')"
".venv\Scripts\python.exe" -m copytrading.actualizar
pause
