@echo off
rem Strata-rdna3 (Windows, self-compiled gfx1100 engine): UD-Q4_K_XL Dynamic v3.1 (2026-11-04), one RX 7900 XTX, 256K context.
rem VISION CPU mode: images encoded on the CPU. Same settings as START-Q4-CPU.bat, but reads the v3.1 model and pack
rem from O:\Strata-data-v31 (junctions to O:\Strata-data\models\unsloth-UD-Q4_K_XL.v31 and O:\Strata-data\packs\unsloth-ud-q4_k_xl.v31).
rem The old 2026-09-02 model and START-Q4-CPU.bat are left untouched for rollback.
rem Serves on http://127.0.0.1:47831. Close this window (or Ctrl+C) to stop.
setlocal
set "PYTHONUTF8=1"
title Strata Q4 v3.1 (RDNA3) - vision CPU
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The .venv is missing. Create it: python -m venv .venv ^&^& .venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" rdna3\port_check.py 47831
if errorlevel 1 (
  echo Not starting: free the port or close the other Strata window, then run this again.
  pause
  exit /b 1
)
copy /y "rdna3\configs\q4-1gpu.json.vision-cpu" "rdna3\configs\q4-1gpu.json" >nul
echo Starting Strata Q4 v3.1 [vision CPU] on http://127.0.0.1:47831 ... (first load 1-3 min; window stays open)
".venv\Scripts\python.exe" rdna3\run.py q4-1gpu --data "O:\Strata-data-v31" --gpus 0 --port 47831 --log rdna3\q4-1gpu.log
if errorlevel 1 pause
endlocal
