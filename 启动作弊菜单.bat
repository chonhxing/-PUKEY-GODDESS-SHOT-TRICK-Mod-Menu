@echo off
cd /d "%~dp0"
if exist "dist\PUKEY_CheatMenu.exe" (
    start "" "dist\PUKEY_CheatMenu.exe"
    exit /b
)
pythonw.exe "pukey_cheat.py"
