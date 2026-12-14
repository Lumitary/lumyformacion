@echo off
schtasks /Delete /F /TN "\Zanarkand\LumyLearn\App"
schtasks /Delete /F /TN "\Zanarkand\LumyLearn\Mantenimiento"
schtasks /Delete /F /TN "\Zanarkand\LumyLearn\Vigilante"
pause
