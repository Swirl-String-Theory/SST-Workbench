@echo off
setlocal
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat" intel64
if errorlevel 1 exit /b 1
cd /d "%~dp0"
icpx -fsycl -O3 -std=c++17 hydro_bs_sycl.cpp -o hydro_bs_sycl.exe
if errorlevel 1 exit /b 1
echo Built hydro_bs_sycl.exe
sycl-ls
exit /b 0
