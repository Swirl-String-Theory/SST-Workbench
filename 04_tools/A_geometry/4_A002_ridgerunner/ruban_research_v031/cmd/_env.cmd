@echo off
set "ROOT=%~dp0..\.."
set "SETVARS=C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
set "AUDIT=%ROOT%\Outputs_Ruban\Ruban_R0154_Ridgerunner_Research_v0.3.1\audit"
if not exist "%AUDIT%" mkdir "%AUDIT%"
if exist "%SETVARS%" (
  call "%SETVARS%" intel64 > "%AUDIT%\setvars.log" 2>&1
) else (
  echo ONEAPI_SETVARS_MISSING>"%AUDIT%\setvars.log"
)
set "PY=C:\Program Files\Python313\python.exe"
if not exist "%PY%" set "PY=python"
set "PATH=C:\workspace\projects\ridge-prefix\bin;C:\msys64\mingw64\bin;%PATH%"
set "RIDGERUNNER_PREFIX=C:\workspace\projects\ridge-prefix"
set "RIDGERUNNER_EXE=C:\workspace\projects\ridge-prefix\bin\ridgerunner_multithread.exe"
cd /d "%ROOT%"
