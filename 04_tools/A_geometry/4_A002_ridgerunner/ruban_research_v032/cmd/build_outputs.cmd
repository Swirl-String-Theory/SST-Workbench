@echo off
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat" intel64
set "PATH=C:\Program Files\Python313;%PATH%"
cd /d C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner
"C:\Program Files\Python313\python.exe" -m ruban_research_v032.build_decision
"C:\Program Files\Python313\python.exe" Outputs_Ruban\build_app07_report_contract_v032.py
"C:\Program Files\Python313\python.exe" -m ruban_research_v032.build_outputs
