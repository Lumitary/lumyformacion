@echo off
REM Arranca LumyLearn a mano (para pruebas). En el servidor lo hace la tarea "\Zanarkand\LumyLearn\App".
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
if not exist ".env" copy ".env.example" ".env" >nul & echo Creado .env: revisalo antes de seguir. & pause
%PY% -m lumylearn
pause
