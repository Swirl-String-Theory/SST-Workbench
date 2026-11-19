# A075-v0.2.15 - Ruban Jacobian, gauge and Krylov conditioning

**Uitkomst pilot:** `DEVELOPMENT_ONLY / EQUILIBRIUM_UNRESOLVED / SPECTRUM_BLOCKED`.

Op 12 november 2026 is `N1280_KRYLOV_DIAG_001` daadwerkelijk uitgevoerd op Python/NumPy FP64 met Numba-kernels. Deze onafhankelijke v0.2.15-tranche gebruikt A007 als SHA-256-vastgepinde seed, v0.2.14's **werkelijke** `GAUSS_N1280_CANDIDATE.npz` als startvorm en dezelfde Ruban GL4-operator, met een onafhankelijke GL6-holdout. Geen invoer- of parentversie wordt overschreven.

## Belangrijkste bevindingen

- Twee fasevoorwaarden: rank **2**, orthonormaliteitsfout circa `2.22e-16`.
- Analytisch Jacobiaan-vectorproduct tegen centrale eindige verschillen: maximale relatieve afwijking circa `5.12e-8`, nog kleinere afwijking bij kleinere stap.
- Onderzochte **12D-subruimte**: singulierewaarden van `JQ` ongeveer `4075.87 ... 0.05347`, conditieverhouding `7.62e4`. **Dit is niet de minimale singuliere waarde van het volledige J.**
- GMRES zonder P, 16 stappen: ware lineaire rest `0.99879`; met v0.2.14 rechterpreconditioner en **80 stappen**: `0.97356`, `info=2`, stopcriterium niet behaald.
- Na één geaccepteerde Newton-stap: `epsilon_GL4 = 5.95888367e-7` (was `6.12091715e-7`), dus nog `> 1e-8`.
- GL4/GL6 normal-field mismatch circa `9.32e-15`. `max_edge/delta = 0.23008`; lokale geometrische samplegate PASS.
- Een grotere 80x3-proef bereikte tussentijds ongeveer `1.55e-7`, maar beëindigde niet binnen het rekenbudget. Die afgebroken run telt **niet** als afgerond onderzoeksresultaat.

## Wetenschappelijke grenzen

- Een subspace SVD (*singular value decomposition*) van `JQ` kan **geen** nulliteit of s_min van het gehele `J` vaststellen.
- De twee fasevoorwaarden zijn onafhankelijk, maar andere conservatie-/symmetrierichtingen kunnen de operator nog singulier maken.
- Het eigenlijke doel is `||J Delta y + F||/||F|| <= 0.02`, gemeten op het onvervormde systeem, plus `epsilon<=1e-8` en onafhankelijke Newton-stop, **niet** alleen een dalende vormfout.
- `G7` drie onafhankelijke roosters blijft NOT_EXECUTED tot `G4` lineair en `G6` Newton gekwalificeerd zijn op `N=1280`. Geen vals spectrum.

## Installatie

In `C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.15` of afzonderlijk naast bestaande versies, nooit eroverheen:

```bat
python -m pip install -r requirements.txt
python -m pip install "numba>=0.61,<1"
run_all.cmd SELFTEST
run_all.cmd VERIFY
set OPENBLAS_NUM_THREADS=1
set OMP_NUM_THREADS=1
set MKL_NUM_THREADS=1
run_all.cmd PILOT --n 1280 --run-id LOCAL_A075_V0215_001 --restart 80 --cycles 3 --max-newton 3 --max-krylov-seconds 45 --allow-expensive
```

Een vertraagde lineaire stap mag via `--max-krylov-seconds` stoppen. Een onvolledige stap krijgt **geen** succesvolle Newton-correctie. Elke succesvolle stap wordt in `CHECKPOINT.json` gelogd. Re-run op een **nieuwe** run-ID.

### Framework v1.1.2 RC2 - echte bron, geen valse kopie

Geselecteerde bron op Google Drive: `SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV`. Deze release is nog **RC2**, geen `CANONICAL_FROZEN`. De A075-addon bevat een `tools/framework_112_bridge.py` om de exact lokaal aanwezige Framework v1.1.2-bron en bijbehorende 1.1.2-generator te valideren. De bridge kan een **nieuwe** framework-instantie opbouwen, maar genereert daarmee **geen** wetenschappelijke 2-of-3 PASS.

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "FW=%SST_WORKBENCH_ROOT%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
run_all.cmd FRAMEWORK_PREFLIGHT "%FW%"
python tools\framework_112_bridge.py STAGE --framework-root "%FW%" --target "%TEMP%\A075_v0215_framework_instance"
```

Voordat `FREEZE/BASIC/FULL/CERTIFY` wetenschappelijk gebruikt kunnen worden, moeten de A075-gates en **echte** Python/C++ dan wel Python/Intel Arc/CUDA kernels in die nieuwe instantie worden aangesloten. Hier is geen RC2 Windows-runtime of C++/GPU-kernel uitgevoerd; deze lanes zijn **NOT_EXECUTED**.

### app_07 v0.2.0 - PDF Visualizer

De falsifier maakt eerst een schema-gevalideerd `report_contract.json`, waarna de **originele** `app07`-API `report.pdf`, `contract.pdf`, plotafbeeldingen en REPORT_ONLY.zip maakt. De reporting-service verandert geen gate-uitslagen.

```bat
set "SST_APP07_ROOT=%SST_WORKBENCH_ROOT%\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.0"
run_all.cmd APP07_REPORT "A075_Hydrodynamische_Resonante_Invanging_v0.2.15-outputs\LOCAL_A075_V0215_001"
```

Afbeeldingen: GMRES-residuen, centrale-Jv eindige verschillen, beperkte singulierewaarden, en gate-overzicht. Alle grafieken komen uit echte JSON/CSV-bronnen. De samenhang tussen framework en PDF-service is een **offline report-contract bridge**, niet een echte officiële Framework v1.1.2 `FREEZE/BASIC/FULL/CERTIFY`-publicatie.

### Nog nodig vóór drie-roostercertificatie

1. Herstructureer de rechterpreconditioner en controleer de fysieke nulrichtingen/constraints; verifieer de kleinste singuliere waarden van de *volledige* op constraints geprojecteerde Jacobiaan met een geschikte adjoint of expliciete matrixtest op kleinere N.
2. Laat `N=1280` minimaal de **werkelijke** GMRES-stop en `epsilon<=1e-8` halen op een heldout operator.
3. Alleen dan afzonderlijke Newton-oplossingen op `N=1536` en `2048`, vorm- en snelheidconvergentie, en pas daarna een volledig gauge-geprojecteerd spectrum.

## Wetenschappelijke bronnen

```latex
\begin{thebibliography}{99}
\bibitem{Ruban2018} V. P. Ruban (2018), ``Long-lived quantum vortex knots,'' JETP Letters 107, 307--311, DOI: 10.1134/S0021364018050120.
\bibitem{SaadSchultz1986} Y. Saad and M. H. Schultz (1986), ``GMRES: A generalized minimal residual algorithm for solving nonsymmetric linear systems,'' SIAM Journal on Scientific and Statistical Computing 7(3), 856--869, DOI: 10.1137/0907058.
\end{thebibliography}
```
