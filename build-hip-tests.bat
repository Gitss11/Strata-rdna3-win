@echo off
setlocal
set "SRC=D:\Strata-amd"
set "BUILD_DIR=D:\Strata-amd\build-hip-win"
set "ROCM=D:\Strata-amd\.rocm-win\Lib\site-packages\_rocm_sdk_devel"
set "VS=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "HIP_PLATFORM=amd"
set "HIP_PATH=%ROCM%"
set "ROCM_PATH=%ROCM%"
set "PATH=%ROCM%\bin;%ROCM%\lib\llvm\bin;%PATH%"
cd /d "%SRC%"
cmake -S "%SRC%" -B "%BUILD_DIR%" -DSTRATA_BUILD_TESTS=ON > "%SRC%\build-hip-tests-configure.log" 2>&1 || exit /b 1
cmake --build "%BUILD_DIR%" --target expert_cache_segmented_test graph_launcher_test vmm_test > "%SRC%\build-hip-tests.log" 2>&1
set "RC=%ERRORLEVEL%"
echo TESTS_BUILD_RC=%RC%
exit /b %RC%
