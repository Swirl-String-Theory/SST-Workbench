@echo off
REM Only smoke + reference preflight; GPU requires explicit user selection to avoid surprises.
call "%~dp0run_smoke.cmd"
