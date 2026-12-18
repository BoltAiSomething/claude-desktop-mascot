@echo off
rem Starts the mascot without a console window.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m mascot
