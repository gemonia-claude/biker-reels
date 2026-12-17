@echo off
rem One-time setup for Windows. Run by double-clicking this file.
cd /d "%~dp0"
echo === 1/4 Python packages ===
python -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo === 2/4 Node packages ===
cd web
call npm install
if errorlevel 1 goto fail
echo === 3/4 Browser for rendering ===
call npx playwright install chromium
if errorlevel 1 goto fail
cd ..
echo === 4/4 Voice model ===
python scripts\download_models.py
if errorlevel 1 goto fail
echo.
echo ALL DONE. You can close this window.
pause
exit /b 0
:fail
echo.
echo Something went wrong. Copy the red text above and send it to Claude.
pause
exit /b 1
