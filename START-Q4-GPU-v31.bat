@echo off
rem Strata-rdna3 (Windows, self-compiled gfx1100 engine): UD-Q4_K_XL Dynamic v3.1 (2026-11-04), one RX 7900 XTX, 256K context.
rem VISION GPU, LAZY (elastic): the GPU image encoder (strata-vision-hip) is NOT started with the model. The first
rem picture starts it on demand: the expert cache first gives back its VRAM (--vram-elastic, HIP segmented cache),
rem then the encoder runs; after 120 s without a picture it stops and the cache takes its VRAM back. So text runs at
rem CPU-vision speed until an image is actually sent (measured 2026-12-18: 128K/256K decode 58.6/56.5 tok/s with the
rem encoder down, 58.6 with it up; first picture 10.5 s, next pictures 0.5 s; vision.max_tokens 2048 = 2017 image
rem tokens, same recognition as 4096).
rem Reads the v3.1 model and pack from O:\Strata-data-v31 (junctions to O:\Strata-data\models\unsloth-UD-Q4_K_XL.v31
rem and O:\Strata-data\packs\unsloth-ud-q4_k_xl.v31). The old 2026-09-02 model, START-Q4-GPU.bat and the eager GPU
rem template (rdna3\configs\q4-1gpu.json.vision-gpu-v31) are left untouched for rollback.
rem Selects rdna3\configs\q4-1gpu.json.vision-gpu-elastic-v31 (spec 3, vram-reserve 3072 MiB, GPU vision, vision.elastic + vram_elastic).
rem Close this window (or Ctrl+C) to stop. For faster text decode with no images at all, use START-Q4-CPU-v31.bat.
setlocal
set "PYTHONUTF8=1"
title Strata Q4 v3.1 (RDNA3) - vision GPU lazy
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
copy /y "rdna3\configs\q4-1gpu.json.vision-gpu-elastic-v31" "rdna3\configs\q4-1gpu.json" >nul
echo Starting Strata Q4 v3.1 [vision GPU lazy] on http://127.0.0.1:47831 ... (first load 1-3 min; window stays open)
".venv\Scripts\python.exe" rdna3\run.py q4-1gpu --data "O:\Strata-data-v31" --gpus 0 --port 47831 --log rdna3\q4-1gpu.log
if errorlevel 1 pause
endlocal
