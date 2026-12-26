@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "%~dp0Malyshata.exe" (
  start "" "%~dp0Malyshata.exe"
) else if exist "%~dp0release\Malyshata\Malyshata.exe" (
  start "" "%~dp0release\Malyshata\Malyshata.exe"
) else (
  start "" pythonw main.py
)
