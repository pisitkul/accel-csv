@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem `call` is required when python is a .bat shim (pyenv-win), otherwise cmd
rem never returns here and the pause below never runs.
call python gui.py
if errorlevel 1 (
  echo.
  echo run_gui.bat: gui.py exited with code %errorlevel% -- see the messages above.
)
pause