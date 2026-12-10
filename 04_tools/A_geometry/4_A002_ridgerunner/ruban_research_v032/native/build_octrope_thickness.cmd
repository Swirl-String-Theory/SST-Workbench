@echo off
"C:\msys64\mingw64\bin\gcc.exe" -O2 -fopenmp -IC:\workspace\projects\ridge_plcurve\src ^
  C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner\ruban_research_v032\native\octrope_thickness.c ^
  C:\workspace\projects\ridge_plcurve\build-mingw\libplCurve.a ^
  C:\workspace\projects\ridge_plcurve\build-mingw\libJudy.a ^
  -lgsl -lgslcblas -lm ^
  -o C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner\ruban_research_v032\native\octrope_thickness.exe
echo EXIT:%ERRORLEVEL%
