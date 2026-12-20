@echo off
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
  py -3.11 -m PyInstaller Kury.spec --noconfirm --clean
  if errorlevel 1 (
    py -m PyInstaller Kury.spec --noconfirm --clean
  )
) else (
  python -m PyInstaller Kury.spec --noconfirm --clean
)

if errorlevel 1 (
  echo.
  echo *** La compilacion fallo. Revisa los mensajes de arriba. ***
) else (
  echo.
  echo Listo. El ejecutable esta en: "%~dp0dist\Kury.exe"
)
pause
