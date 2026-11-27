@echo off
rem Strata-rdna3 (Windows, self-compiled gfx1100 engine): UD-Q4_K_XL, one RX 7900 XTX, 256K context.
rem VISION GPU mode: images encoded on the GPU (strata-vision-hip). Lower image latency; text decode a bit slower
rem (~50 tok/s at 256K) because the GPU encoder reserves VRAM that would otherwise go to the expert cache.
rem Selects the vision-GPU config (rdna3/configs/q4-1gpu.json.vision-gpu) then serves on http://127.0.0.1:47831.
rem Close this window (or Ctrl+C) to stop. For faster text decode instead, use START-Q4-CPU.bat.
setlocal
set "PYTHONUTF8=1"
title Strata Q4 (RDNA3) - vision GPU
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
copy /y "rdna3\configs\q4-1gpu.json.vision-gpu" "rdna3\configs\q4-1gpu.json" >nul
echo Starting Strata Q4 [vision GPU] on http://127.0.0.1:47831 ... (first load 1-3 min; window stays open)
".venv\Scripts\python.exe" rdna3\run.py q4-1gpu --data "O:\Strata-data" --gpus 0 --port 47831 --log rdna3\q4-1gpu.log
if errorlevel 1 pause
endlocal