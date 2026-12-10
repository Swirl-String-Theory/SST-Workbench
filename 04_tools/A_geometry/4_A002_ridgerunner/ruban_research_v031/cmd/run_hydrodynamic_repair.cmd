@echo off
call "%~dp0_env.cmd"
"%PY%" -m ruban_research_v031.hydro_repair
exit /b %ERRORLEVEL%
