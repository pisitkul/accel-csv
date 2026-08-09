@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.."

echo == ruff check ==
python -m ruff check . || goto :fail
echo == ruff format --check ==
python -m ruff format --check . || goto :fail
echo == compileall ==
python -m compileall -q parser.py model.py app.py gui.py tests || goto :fail
echo == pytest ==
if not exist reports mkdir reports
python -m pytest -q --junitxml=reports\junit.xml --cov=parser --cov=model --cov-report=term-missing --cov-report=html:reports\coverage_html --html=reports\test_report.html || goto :fail
echo.
echo ALL GOOD - see reports\test_report.html and reports\coverage_html
exit /b 0

:fail
echo.
echo FAILED
exit /b 1