@echo off
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
 echo Run deploy\install.ps1 first.
 exit /b 1
)
set "PLATEWISE_DATA=%LOCALAPPDATA%\Platewise"
.venv\Scripts\python.exe server.py
