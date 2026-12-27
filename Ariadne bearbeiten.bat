@echo off
title Ariadne Datenbank bearbeiten
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
set PY=
py -3 --version >nul 2>&1 && set PY=py -3
if not defined PY python --version >nul 2>&1 && set PY=python
if not defined PY (
  echo Python fehlt. Bitte von https://www.python.org/downloads/ installieren
  echo und dabei "Add python.exe to PATH" ankreuzen. Danach diese Datei neu starten.
  pause
  exit /b 1
)
%PY% werkzeuge\bearbeiten.py %*
if errorlevel 1 pause
