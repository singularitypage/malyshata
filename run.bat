@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "%~dp0Zaykotiki.exe" (
  start "" "%~dp0Zaykotiki.exe"
) else if exist "%~dp0release\Zaykotiki\Zaykotiki.exe" (
  start "" "%~dp0release\Zaykotiki\Zaykotiki.exe"
) else (
  start "" pythonw main.py
)
