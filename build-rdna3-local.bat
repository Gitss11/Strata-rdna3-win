@echo off
rem Local launcher: build the rdna3 fork engine (gfx1100) with the WMMA / MMQ K-quant kernels.
setlocal
set "PYTHONUTF8=1"
set "STRATA_HIP_ARCHS=gfx1100"
set "STRATA_ROCM_VERSION=10.2.0a20260930"
set "STRATA_ROCM_INDEX=https://nightly.repo.amd.com/rocm/core/whl-next/"
set "STRATA_ROCWMMA_INCLUDE_DIR=D:\Strata-amd\third_party\rocwmma\library\include"
set "STRATA_GGML_DIR=D:\Strata-amd\third_party\llama.cpp"
set "PATH=D:\Strata-amd\.venv\Scripts;%PATH%"
cd /d "D:\Strata-amd"
echo === build_windows.bat start %DATE% %TIME% ===
call "tools\hip\build_windows.bat" > "D:\Strata-amd\build-rdna3.log" 2>&1
set "RC=%ERRORLEVEL%"
echo === build_windows.bat exit=%RC% %DATE% %TIME% ===
exit /b %RC%