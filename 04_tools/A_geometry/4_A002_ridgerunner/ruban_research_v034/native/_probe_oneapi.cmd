@echo off
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat" intel64 >nul 2>&1
where icpx 2>nul
where dpcpp 2>nul
where icx 2>nul
where sycl-ls 2>nul
"C:\Program Files\Python313\python.exe" -c "import importlib.util; print('torch', bool(importlib.util.find_spec('torch'))); print('dpctl', bool(importlib.util.find_spec('dpctl'))); print('pyopencl', bool(importlib.util.find_spec('pyopencl')))"
sycl-ls
