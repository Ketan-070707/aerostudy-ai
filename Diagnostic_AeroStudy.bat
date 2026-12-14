@echo off
title AeroStudy AI - diagnostic
set "VENV=%LOCALAPPDATA%\AeroStudy\venv"
if not exist "%VENV%\Scripts\python.exe" (
  echo Environnement absent : lance Installer_AeroStudy.bat.
  echo Environment missing: run Installer_AeroStudy.bat.
  pause
  exit /b 1
)
"%VENV%\Scripts\python.exe" -m aerostudy.app.doctor
pause
