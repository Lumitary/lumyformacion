@echo off
REM Arranca LumyLearn y lo relanza si se cae o si el mantenimiento diario lo reinicia.
REM Lo lanza la tarea programada "\Zanarkand\LumyLearn\App" al iniciar el equipo.
setlocal
cd /d "%~dp0.."
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
if not exist ".env" echo Falta .env ^(copia .env.example^). & exit /b 1
for /f "usebackq delims=" %%L in (`%PY% deploy\lumylearn_ctl.py log-dir`) do set "LOGDIR=%%L"
if not defined LOGDIR set "LOGDIR=%CD%\logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
:loop
%PY% deploy\lumylearn_ctl.py rotate-logs
echo [%date% %time%] Arrancando LumyLearn >> "%LOGDIR%\app.log"
%PY% -m lumylearn >> "%LOGDIR%\app.log" 2>&1
echo [%date% %time%] LumyLearn se ha detenido; reintento en 10 s >> "%LOGDIR%\app.log"
timeout /t 10 /nobreak >nul
goto loop
