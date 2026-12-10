@echo off
call "%~dp0_env.cmd"
"%PY%" -m ruban_research_v031.run_phase_b_gates
exit /b %ERRORLEVEL%
