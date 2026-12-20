@echo off
rem Entra en la carpeta del proyecto, incluso si cambia la unidad de disco.
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto direct
py -3 launch.py %*
exit /b %errorlevel%

:direct
python launch.py %*
exit /b %errorlevel%
