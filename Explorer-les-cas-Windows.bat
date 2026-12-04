@echo off
cd /d "%~dp0"
set "iaf_python=python"
where py >nul 2>nul
if not errorlevel 1 set "iaf_python=py -3"
if not exist "%USERPROFILE%\IAF-exemples-1.2\gallery.json" (
  %iaf_python% tools/seed_cases.py --output "%USERPROFILE%\IAF-exemples-1.2"
  if errorlevel 1 goto failed
)
%iaf_python% -m iaf app --root "%USERPROFILE%\IAF-exemples-1.2" --demo --open
if errorlevel 1 goto failed
exit /b 0
:failed
pause
exit /b 1
