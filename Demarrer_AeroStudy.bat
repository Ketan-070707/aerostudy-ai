@echo off
set "VENV=%LOCALAPPDATA%\AeroStudy\venv"
if not exist "%VENV%\Scripts\pythonw.exe" (
  echo AeroStudy n est pas encore installe : lance Installer_AeroStudy.bat d abord.
  echo AeroStudy is not installed yet: run Installer_AeroStudy.bat first.
  pause
  exit /b 1
)
start "" "%VENV%\Scripts\pythonw.exe" -m aerostudy
