@echo off
rem Makes one reel. Usage: run_reel.bat scripts\story_001.json
cd /d "%~dp0"
if "%~1"=="" (set SCRIPT=scripts\story_001.json) else (set SCRIPT=%~1)
python make_reel.py %SCRIPT%
if errorlevel 1 (echo. & echo Something went wrong. Copy the text above and send it to Claude.)
pause
