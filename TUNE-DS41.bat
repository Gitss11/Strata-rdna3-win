@echo off
setlocal
chcp 65001 >nul
title Strata DeepSeek V4.1 - tuning notes
cd /d "%~dp0"
echo The GPU and CPU configs are already tuned and measured on this PC:
echo   GPU  32.8 tok/s  (2 GiB VRAM reserve, 48 GB RAM store)
echo   CPU  13.55 tok/s (frees about 14.5 GiB of VRAM)
echo.
echo The official tools\dsv41\tune.py is NOT run here. It compared a cold first run
echo with warmer later runs and attributed the gain to DSpark; this Coder pack has
echo no DSpark drafter. Its 11 -^> 33 tok/s result is a cold-cache effect.
echo.
echo To re-measure without changing the configs:
echo   .venv\Scripts\python.exe -X utf8 rdna3\ds41_server_test.py
pause
endlocal
