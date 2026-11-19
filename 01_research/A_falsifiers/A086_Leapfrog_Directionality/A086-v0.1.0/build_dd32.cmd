@echo off
setlocal
cd /d "%~dp0"
where icx-cl >nul 2>&1
if errorlevel 1 if exist "C:\Program Files (x86)\Intel\oneAPI\setvars.bat" call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
where icx-cl >nul 2>&1 || (echo [FAIL] Intel oneAPI icx-cl unavailable & exit /b 4)
icx-cl -fsycl /std:c++17 /O2 /EHsc /fp:precise /Inative native\a086_dd32_euler.cpp /Fe:native\a086_dd32_euler.exe
if errorlevel 1 exit /b %errorlevel%
native\a086_dd32_euler.exe --probe
exit /b %errorlevel%
