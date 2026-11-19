@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -m pytest -q tests\test_material_v014.py
exit /b %ERRORLEVEL%
