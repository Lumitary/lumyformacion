@echo off
REM Vigilante de LumyLearn (tarea "\Zanarkand\LumyLearn\Vigilante", cada 10 min): si la app no responde, la arranca.
cd /d "%~dp0.."
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
%PY% deploy\lumylearn_ctl.py ensure
exit /b %errorlevel%
