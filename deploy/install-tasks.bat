@echo off
REM Instala las tareas programadas de LumyLearn en el minipc, dentro de la carpeta \Zanarkand\LumyLearn del Programador de tareas. Ejecutar COMO ADMINISTRADOR (clic derecho).
REM   1) "\Zanarkand\LumyLearn\App"            al iniciar el equipo (bucle run_app.bat)
REM   2) "\Zanarkand\LumyLearn\Mantenimiento"  cada dia a las 05:15 (git pull, reinicio si hay cambios, health; la copia la hace LumyHome)
REM   3) "\Zanarkand\LumyLearn\Vigilante"      cada 10 minutos (si la app no responde, lanza la tarea App)
REM Se ejecutan con TU usuario (pide la contrasena de Windows) para que git use tus credenciales.
REM Si tu usuario NO tiene contrasena (solo PIN), Windows no deja crear tareas "sin sesion":
REM   ponle una contrasena a la cuenta o usa:  install-tasks.bat solo-sesion
setlocal
cd /d "%~dp0.."
set "ROOT=%CD%"
net session >nul 2>&1 || (echo Ejecuta este archivo como administrador. & pause & exit /b 1)

set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
set "WHO=%USERDOMAIN%\%USERNAME%"
set "AUTH=/RU "%WHO%" /RP *"
if /i "%~1"=="solo-sesion" set "AUTH=/IT"

echo Usuario de las tareas: %WHO%
echo.
echo [1/3] Tarea "\Zanarkand\LumyLearn\App"
REM Sin el limite de 3 dias que pone schtasks por defecto (a las 72 h Windows mataba la app): ver deploy\tarea_app.py
%PY% deploy\tarea_app.py "\Zanarkand\LumyLearn\App" "%ROOT%\deploy\run_app.bat" %~1
if errorlevel 1 goto :fail
echo.
echo [2/3] Tarea "\Zanarkand\LumyLearn\Mantenimiento"
schtasks /Create /F /TN "\Zanarkand\LumyLearn\Mantenimiento" /SC DAILY /ST 05:15 %AUTH% /RL HIGHEST /TR "\"%ROOT%\deploy\daily.bat\""
if errorlevel 1 goto :fail
echo.
echo [3/3] Tarea "\Zanarkand\LumyLearn\Vigilante"
schtasks /Create /F /TN "\Zanarkand\LumyLearn\Vigilante" /SC MINUTE /MO 10 %AUTH% /RL HIGHEST /TR "\"%ROOT%\deploy\ensure.bat\""
if errorlevel 1 goto :fail

echo.
echo Tareas creadas. Para probar ahora:
echo   schtasks /Run /TN "\Zanarkand\LumyLearn\App"
echo   schtasks /Run /TN "\Zanarkand\LumyLearn\Mantenimiento"
echo Estado: schtasks /Query /TN "\Zanarkand\LumyLearn\Mantenimiento" /V /FO LIST
pause
exit /b 0
:fail
echo.
echo ERROR al crear la tarea (codigo %errorlevel%). Copia el mensaje de schtasks que hay justo encima.
pause
exit /b 1
