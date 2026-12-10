@echo off
call "%~dp0_env.cmd"
"%PY%" -m unittest ruban_research_v031.tests.test_minrad ruban_research_v031.tests.test_hydro_and_gates -v
exit /b %ERRORLEVEL%
