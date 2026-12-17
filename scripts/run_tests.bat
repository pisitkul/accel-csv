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
rem เติม "." ท้ายก่อน ~f เพื่อให้ path ที่ลงท้ายด้วย \ ยัง normalize ได้
if defined BASETEMP for %%I in ("%BASETEMP%.") do set "BASETEMP=%%~fI"

rem ยังลงท้ายด้วย \ = root ของไดรฟ์ (C:\) หรือ root ของแชร์ (\\srv\share\)
rem ซึ่งจะกลายเป็น --basetemp="C:\" แล้ว \" กลืน argument ที่เหลือ และ pytest
rem จะล้างโฟลเดอร์ root ทิ้ง — ปฏิเสธไปเลยดีกว่าปล่อยให้พังเงียบ ๆ
rem เทียบด้วย "...%:~-1%." กับ "\." เพราะถ้าเขียน "\" ตรง ๆ cmd จะนับ quote เพี้ยน
rem แล้วกลืนบรรทัดที่เหลือของไฟล์ทั้งไฟล์ (สคริปต์จบเงียบ ๆ ด้วย exit 0)
if defined BASETEMP if "%BASETEMP:~-1%."=="\." (
  echo ERROR: basetemp must be a subfolder, not a drive or share root: "%BASETEMP%"
  echo        e.g. scripts\run_tests.bat "C:\Temp\pytest"
  exit /b 2
)

set "PYTEST_BASE_ARG="
if defined BASETEMP set PYTEST_BASE_ARG=--basetemp="%BASETEMP%"

rem เรียก python ผ่าน "call" เพราะถ้า python เป็น batch shim (เช่น pyenv-win
rem มี python.bat) การเรียก .bat ซ้อนโดยไม่มี call จะ transfer control ไปเลย
rem แล้วสคริปต์นี้จบเงียบ ๆ หลังคำสั่งแรกด้วย exit 0 (pytest ไม่เคยรัน)
echo == ruff check ==
call python -m ruff check . || goto :fail
echo == ruff format --check ==
call python -m ruff format --check . || goto :fail
echo == compileall ==
call python -m compileall -q src tests || goto :fail
echo == pytest ==
if defined BASETEMP echo pytest basetemp: "%BASETEMP%"
if not exist reports mkdir reports
rem coverage วัดเฉพาะ trb_converter.parser + trb_converter.model แบบ branch coverage
rem ไม่มี --cov=trb_converter.cli: CLI ถูกลบไปแล้ว (issue #34) ถ้ามี CLI ใหม่ต้องวัดด้วย coverage
rem แบบ subprocess (เช่น COVERAGE_PROCESS_START) เพราะ subprocess ไม่ถูกนับใน coverage ปกติ
call python -m pytest -q %PYTEST_BASE_ARG% --junitxml=reports\junit.xml --cov=trb_converter.parser --cov=trb_converter.model --cov-branch --cov-report=term-missing --cov-report=html:reports\coverage_html --html=reports\test_report.html || goto :fail
echo.
echo ALL GOOD - see reports\test_report.html and reports\coverage_html
exit /b 0

:fail
echo.
echo FAILED
exit /b 1
