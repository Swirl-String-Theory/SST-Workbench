@echo off
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat" intel64
cd /d "%~dp0"
icpx -fsycl -O2 -std=c++17 hello_sycl.cpp -o hello_sycl.exe
if errorlevel 1 exit /b 1
set ONEAPI_DEVICE_SELECTOR=
hello_sycl.exe
echo EXIT_DEFAULT=%ERRORLEVEL%
set ONEAPI_DEVICE_SELECTOR=level_zero:gpu
hello_sycl.exe
echo EXIT_LZGPU=%ERRORLEVEL%
set ONEAPI_DEVICE_SELECTOR=opencl:gpu
hello_sycl.exe
echo EXIT_OCLGPU=%ERRORLEVEL%
