@echo off
REM Mantenimiento diario de LumyLearn (lo lanza la tarea programada "\Zanarkand\LumyLearn\Mantenimiento").
cd /d "%~dp0.."
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
%PY% deploy\lumylearn_ctl.py daily
exit /b %errorlevel%
