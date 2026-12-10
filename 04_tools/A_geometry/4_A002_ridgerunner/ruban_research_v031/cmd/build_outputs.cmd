@echo off
call "%~dp0_env.cmd"
"%PY%" -m ruban_research_v031.build_outputs
if errorlevel 1 exit /b %ERRORLEVEL%
"%PY%" "%A002%\Outputs_Ruban\build_app07_report_contract_v031.py"
exit /b %ERRORLEVEL%
