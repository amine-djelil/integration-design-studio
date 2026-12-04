@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel% equ 0 (
  py -3 -m iaf app --root "%USERPROFILE%\IAF-projects" --open
) else (
  python -m iaf app --root "%USERPROFILE%\IAF-projects" --open
)
if errorlevel 1 pause
