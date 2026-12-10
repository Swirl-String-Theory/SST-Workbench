@echo off
call "%~dp0_env.cmd"
"%PY%" -c "import json,sys; from pathlib import Path; p=Path(r'Outputs_Ruban/Ruban_R0154_Ridgerunner_Research_v0.3.1/certification/resolution_convergence.json'); print(p.read_text(encoding='utf-8') if p.is_file() else 'NOT_EXECUTED'); print('Resolution ladder stays BLOCKED until a joint local candidate exists.'); sys.exit(0)"
exit /b %ERRORLEVEL%
