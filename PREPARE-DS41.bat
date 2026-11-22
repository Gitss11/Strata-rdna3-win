@echo off
rem Build the DeepSeek-V4.1-Flash pack and the two launch configs from files already on this PC.
rem Options: --set coder|2.00|2.25|1.75, --accept-engram, --check-only, --skip-smoke, --rebuild
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
title Strata DeepSeek V4.1 - prepare
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The .venv is missing. Create it: python -m venv .venv ^&^& .venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 rdna3\ds41_prepare.py %*
if errorlevel 1 pause
endlocal
