@echo off
setlocal EnableExtensions
cd /d "%~dp0"
rem Uses the active Euler/oneAPI shell environment; no automatic package installation.
python src\pipeline.py %*
exit /b %ERRORLEVEL%
