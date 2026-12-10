@echo off
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat" intel64
cd /d "%~dp0"
icpx -fsycl -O3 -std=c++17 hydro_bs_sycl.cpp -o hydro_bs_sycl.exe
if errorlevel 1 exit /b 1
set ONEAPI_DEVICE_SELECTOR=
"C:\Program Files\Python313\python.exe" -c "import numpy as np; n=8; t=np.linspace(0,2*np.pi,n,endpoint=False); p=np.stack([np.cos(t),np.sin(t),0.1*np.sin(2*t)],1); p.astype(np.float32).tofile('smoke_pts.bin'); print('wrote',3*n)"
hydro_bs_sycl.exe 8 0.05 smoke_pts.bin smoke_out.bin
echo EXIT=%ERRORLEVEL%
dir smoke_out.bin
