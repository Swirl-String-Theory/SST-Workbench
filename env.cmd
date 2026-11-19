@echo off
echo ----Install add this file to Register: ----
; reg add "HKCU\Software\Microsoft\Command Processor" /v AutoRun /t REG_SZ /d "call \"C:\workspace\projects\SST-Workbench\env.cmd\"" /f
echo env: euler, oneAPI
doskey euler=call "C:\workspace\projects\SST-Workbench\run.cmd" shell --profile euler
doskey oneAPI=call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"