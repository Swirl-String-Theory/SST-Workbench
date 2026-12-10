@echo off
call "%~dp0run_tests.cmd"
if errorlevel 1 exit /b %ERRORLEVEL%
call "%~dp0run_kkt_closure.cmd"
if errorlevel 1 exit /b %ERRORLEVEL%
call "%~dp0run_gate_audit.cmd"
if errorlevel 1 exit /b %ERRORLEVEL%
call "%~dp0run_equidistribution.cmd"
if errorlevel 1 exit /b %ERRORLEVEL%
call "%~dp0run_hydrodynamic_repair.cmd"
if errorlevel 1 exit /b %ERRORLEVEL%
call "%~dp0build_outputs.cmd"
exit /b %ERRORLEVEL%
