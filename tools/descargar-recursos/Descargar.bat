@echo off
rem Doble clic para descargar los recursos (Windows). Necesita Python 3 instalado.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 descargar_recursos.py %*
) else (
  python descargar_recursos.py %*
)
echo.
pause
