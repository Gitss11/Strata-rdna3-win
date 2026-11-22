@echo off
rem Build strata-dsv41 for gfx1100 with the ROCm toolchain the rdna3 engine already uses.
rem Reuses build-hip-win (only adds the DSV41 target); does not rebuild or replace engine\strata.exe.
setlocal
set "PYTHONUTF8=1"
set "SRC=D:\Strata-amd"
set "ROCM=%SRC%\.rocm-win\Lib\site-packages\_rocm_sdk_devel"
set "ROCM_F=%ROCM:\=/%"
set "BITCODE=%ROCM_F%/lib/llvm/amdgcn/bitcode"
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 ( echo vcvars64 failed & exit /b 1 )
set "HIP_PLATFORM=amd"
set "HIP_PATH=%ROCM%"
set "ROCM_PATH=%ROCM%"
set "PATH=%ROCM%\bin;%ROCM%\lib\llvm\bin;%PATH%"
echo === configure ===
cmake -S "%SRC%" -B "%SRC%\build-hip-win" -DSTRATA_BUILD_DSV41=ON "-DCMAKE_HIP_FLAGS=--rocm-path=%ROCM_F% --rocm-device-lib-path=%BITCODE%"
if errorlevel 1 ( echo configure failed & exit /b 1 )
echo === build strata-dsv41 ===
cmake --build "%SRC%\build-hip-win" --target strata-dsv41 -j 14
if errorlevel 1 ( echo build failed & exit /b 1 )
if not exist "%SRC%\build-hip-win\strata-dsv41.exe" ( echo no strata-dsv41.exe & exit /b 1 )
if not exist "%SRC%\engine-dsv41" mkdir "%SRC%\engine-dsv41"
copy /y "%SRC%\build-hip-win\strata-dsv41.exe" "%SRC%\engine-dsv41\strata-dsv41.exe" >nul
echo === built engine-dsv41\strata-dsv41.exe ===
exit /b 0
