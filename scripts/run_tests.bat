@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.."

rem Usage:
rem   scripts\run_tests.bat                     - pytest ใช้ temp default ของ OS (พฤติกรรมเดิม)
rem   scripts\run_tests.bat D:\tmp\pt           - เพิ่ม --basetemp=D:\tmp\pt ให้ pytest
rem   scripts\run_tests.bat "C:\Temp\pytest base" - path มีช่องว่างให้ใส่ quote
rem   set "PYTEST_BASETEMP=D:\tmp\pt" แล้วรัน    - เหมือนใส่ argument (ถ้าใส่ทั้งคู่ argument ชนะ)
rem ใส่ --basetemp เมื่อ temp ปกติเขียนไม่ได้ (เช่น sandbox) ซึ่งจะล้มด้วย
rem PermissionError ที่ Temp\pytest-of-<user>
rem ระวัง: pytest จะล้างและสร้างโฟลเดอร์ basetemp ใหม่ ห้ามชี้ไปที่ที่มีไฟล์สำคัญ

set "BASETEMP=%~1"
if not defined BASETEMP set "BASETEMP=%PYTEST_BASETEMP%"
rem normalize: ตัด backslash ท้าย (ไม่งั้นจะกลายเป็น \" ปิด quote ผิด) แล้วทำเป็น absolute
rem เติม "." ท้ายก่อน ~f เพื่อให้ path ที่ลงท้ายด้วย \ ยัง normalize ได้ (C:\ คงเดิม)
if defined BASETEMP for %%I in ("%BASETEMP%.") do set "BASETEMP=%%~fI"

set "PYTEST_BASE_ARG="
if defined BASETEMP set PYTEST_BASE_ARG=--basetemp="%BASETEMP%"

echo == ruff check ==
python -m ruff check . || goto :fail
echo == ruff format --check ==
python -m ruff format --check . || goto :fail
echo == compileall ==
python -m compileall -q parser.py model.py app.py gui.py tests || goto :fail
echo == pytest ==
if defined BASETEMP echo pytest basetemp: "%BASETEMP%"
if not exist reports mkdir reports
python -m pytest -q %PYTEST_BASE_ARG% --junitxml=reports\junit.xml --cov=parser --cov=model --cov-report=term-missing --cov-report=html:reports\coverage_html --html=reports\test_report.html || goto :fail
echo.
echo ALL GOOD - see reports\test_report.html and reports\coverage_html
exit /b 0

:fail
echo.
echo FAILED
exit /b 1
