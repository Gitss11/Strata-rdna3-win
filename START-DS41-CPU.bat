@echo off
rem DeepSeek-V4.1-Flash, CPU-priority mode: no experts in VRAM, DSpark off, about 17 GiB free for other programs.
rem Prepare the pack once with PREPARE-DS41.bat. Port 47841; do not run beside the Qwen server.
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
title Strata DeepSeek V4.1 - CPU priority
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The .venv is missing. Create it: python -m venv .venv ^&^& .venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 rdna3\ds41_launch.py --mode cpu --port 47841
if errorlevel 1 pause
endlocal
