@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.."
if defined PYTHONPATH set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
if not defined PYTHONPATH set "PYTHONPATH=%CD%\src"

rem ต้องมี "call" เพราะถ้า python เป็น batch shim (เช่น pyenv-win มี python.bat)
rem การเรียก .bat ซ้อนโดยไม่มี call จะ transfer control ไปเลย แล้ว pause ด้านล่าง
rem ไม่เคยทำงาน (หน้าต่างปิดทันที และ traceback ของ trb_converter.gui หายไปด้วย)
rem เก็บ exit code ใส่ RC ทันทีหลัง call เพราะ %errorlevel% ในบล็อก if ถูก expand
rem ตอน parse — ถ้าย้าย echo ไปอยู่บรรทัดเดียวกับ call ค่าจะเพี้ยน
call python -m trb_converter.gui
set "RC=%errorlevel%"
if not "%RC%"=="0" (
  echo.
  echo run_gui.bat: trb_converter.gui exited with code %RC% -- see the messages above.
)
pause
