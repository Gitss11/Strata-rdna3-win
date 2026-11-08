@echo off
rem Strata-rdna3 (Windows, self-compiled gfx1100 engine): start UD-Q4_K_XL on one RX 7900 XTX.
rem This replaces START-HERE.bat for the rdna3 deployment: it runs the fork's measured q4-1gpu config
rem (rdna3/configs/q4-1gpu.json) through rdna3/run.py, which applies the Windows adaptations and serves
rem the OpenAI/Anthropic API on http://127.0.0.1:47831. Close this window (or Ctrl+C) to stop the server.
setlocal
rem 控制台切到 UTF-8，中文提示才不会变成乱码
chcp 65001 >nul
set "PYTHONUTF8=1"
title Strata Q4 (RDNA3, gfx1100)
cd /d "%~dp0"
set "PORT=47831"
set "API=http://127.0.0.1:%PORT%"

if not exist ".venv\Scripts\python.exe" (
  echo [Strata] .venv not found. Create it first:
  echo [Strata]   python -m venv .venv
  echo [Strata]   .venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)

rem 端口已被占用，说明已经有一个 Strata 在跑（多半是上次窗口闪退后遗留的进程）。
rem 这时再启一个实例会抢 47831 失败，还会把正在跑的引擎挤到崩溃。先在这里挡住。
set "OLDPID="
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /c:"127.0.0.1:%PORT%" ^| findstr /i "LISTENING"') do set "OLDPID=%%P"
if defined OLDPID (
  echo [Strata] %API% 上已经有一个服务在运行，PID=%OLDPID%，本次不再启动第二个实例。
  echo [Strata] 可以直接用，例如：curl %API%/health
  echo [Strata] 要重启就先结束它：taskkill /PID %OLDPID% /T /F   然后再双击本文件。
  echo.
  pause
  exit /b 0
)

echo [Strata] 正在启动 %API% ... 首次加载要 1-3 分钟，请不要关闭这个窗口。
echo [Strata] 端口被占或显存不足时，下面的报错会留在屏幕上。
".venv\Scripts\python.exe" rdna3\run.py q4-1gpu --data "O:\Strata-data" --gpus 0 --port %PORT% --log rdna3\q4-1gpu.log
set "RC=%ERRORLEVEL%"

rem 启动器/服务已经退出：把退出码说清楚，别再一闪而过。
echo.
echo [Strata] 启动器已退出，退出码 %RC%。引擎日志：rdna3\q4-1gpu.log
if not "%RC%"=="0" echo [Strata] 退出码非 0：常见原因是显存不足、端口被占用、O:\Strata-data 权重缺失。
pause
endlocal
