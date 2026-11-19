@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="DESKTOP" goto :desktop
if /I "%~1"=="VULKAN" goto :vulkan
python -m free_euler.gui --renderer auto
exit /b %ERRORLEVEL%
:desktop
python -m free_euler.gui --renderer desktop
exit /b %ERRORLEVEL%
:vulkan
python -m free_euler.gui --renderer vulkan
exit /b %ERRORLEVEL%
