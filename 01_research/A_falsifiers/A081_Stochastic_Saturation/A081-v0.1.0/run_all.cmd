@echo off
setlocal
cd /d "%~dp0"
python -m pytest -q tests
if errorlevel 1 exit /b 1
python src\falsifier.py --n 96 --n-fine 144 --output SST_Stochastic_Saturation_v0.1.0-outputs\pilot_N96
if errorlevel 1 exit /b 1
python src\make_report.py
if errorlevel 1 exit /b 1
python src\manifest.py
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "$f='SST_Stochastic_Saturation_v0.1.0-outputs'; $zip='SST_Stochastic_Saturation_v0.1.0_outputs.zip'; if(Test-Path $zip){Remove-Item $zip}; Compress-Archive -Path "$f\*" -DestinationPath $zip; (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()+'  '+$zip | Set-Content ($zip+'.sha256')"
if errorlevel 1 exit /b 1
endlocal
