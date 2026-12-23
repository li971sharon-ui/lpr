@echo off
cd /d "%~dp0"
set "PLATEWISE_DATA=%LOCALAPPDATA%\Platewise"
set "PLATEWISE_ORIGIN="
set "PLATEWISE_ADMINS="
echo Keep this window open. Press Ctrl+C to stop Platewise.
start "" /b ".venv\python.exe" -X utf8 -B open_local.py
".venv\python.exe" -X utf8 -B server.py
if errorlevel 1 pause
