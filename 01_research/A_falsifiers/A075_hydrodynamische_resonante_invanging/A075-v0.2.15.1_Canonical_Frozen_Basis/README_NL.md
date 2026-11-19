# A075-v0.2.15.1 — Canonical Frozen migratie / strikt gescheiden validatiepaden

**Releasecategorie:** *SOURCE-MIGRATED / DEVELOPMENT-ONLY / EQUILIBRIUM_UNRESOLVED / SPECTRUM_BLOCKED*.
Deze versie behoudt de werkende A075-v0.2.15 Newton–Krylov-diagnostiek, maar wijzigt de standaardbasis. De oorspronkelijke A075-v0.2.15-release is byte-voor-byte aanwezig onder `provenance/A075-v0.2.15_PARENT_SOURCE.zip`.

## Normatieve standaard voor volgende SST-falsifiers

| Onderdeel | Exacte vastgepinde basis |
|---|---|
| Falsifier Framework | **v1.1.2-CANONICAL_FROZEN**, 163/163 geverifieerde bronbestanden |
| Euler Trajectory Generator | **v0.4.0**, 208 bronhashes; lokaal uit te voeren instantie apart controleren |
| Geometrie | **Ruban T(2,3) Trefoil**, A007 equal-arclength 2048 punten |
| Seed SHA-256 | `127de915c8eaae59325b8bd2697a0ab50c71eb1c5cf0a91fc55ed44de70fcc89` |
| Oorspronkelijke A075 Eq.9-bron | `27cad14f87262d496b1f3b3cb0d13b63fff0163e8face210d3463f053f860411` |
| Validatiepad 1 | **Python FP64** of **C++ FP64**, werkelijk zelfstandig uitgevoerd |
| Validatiepad 2 | **Intel Arc DD32** of **NVIDIA CUDA native FP64**, werkelijk GPU uitgevoerd |
| Bronafwijking | Direct BLOCKED; geen fallback of substitutie |

**Belangrijk:** Euler Generator v0.4.0 beschrijft *3D-Euler-dynamiek*. Het is niet gelijk aan de regulariseerde Ruban-filamentvergelijking. De A075-v0.2.15.1 Newton–Krylov-solver blijft een **filamentdiagnose**; generator-integratie is een **separate wetenschappelijke validatielaag**, niet de fictieve bron van de bestaande filamentresultaten.

## Waarom blijft de wetenschap UNRESOLVED?

De parent-pilot op N=1280 behaalde in A075-v0.2.15 een Jacobiaan-vectorconsistentie van ongeveer `5.12e-8`, maar het werkelijke rechtergepreconditioneerde GMRES-residu was circa `0.97356`, bij een vooraf vastgelegde limiet `0.02`. Het evenwichtsresidu blijft groter dan `1e-8`. Deze migratie voert geen nieuwe 3D-Euler-, Arc-, CUDA- of volledige Framework-sciencerun uit en verandert geen eerdere resultaten.

## Windows installatie

Plaats de map **naast** v0.2.15, niet eroverheen, bijvoorbeeld:

```bat
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
cd /d "C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A075_hydrodynamische_resonante_invanging\A075-v0.2.15.1_Canonical_Frozen_Basis"
python -m pip install -r requirements.txt
python -m pip install "numba>=0.61,<1"
run_all.cmd SELFTEST
run_all.cmd VERIFY
run_all.cmd BASIS_VERIFY
```

De basiscontrole leest de embedded Canonical-bron en de geëxporteerde externe freeze-verklaring. De oorspronkelijke Frameworkbron behoudt om byte-identiteit te garanderen historisch de interne naam `...RC2_GPU_AUTOENV`; dat is **niet** een reden om de externe freezeverklaring te negeren of de historische interne bestanden te herschrijven.

### Euler Generator v0.4.0 controleren

```bat
set "SST_EULER_GENERATOR_ROOT=C:\...\EulerTrajectoryResolutionGenerator_v0.4.0"
run_all.cmd EULER_VERIFY "%SST_EULER_GENERATOR_ROOT%"
```

Zonder lokaal pad wordt enkel de **208-entry bronhashlijst** gecontroleerd; dat levert `PINNED_SOURCE_MANIFEST_ONLY`, niet `PASS_SOURCE_INTEGRITY` voor de geïnstalleerde generator. De generator zelf is niet bijgeleverd als vervangende nepimplementatie.

### Echte Framework-instance voorbereiden (CREATE-ONLY)

```bat
run_all.cmd FRAMEWORK_STAGE "%TEMP%\A075-v02151_framework_instance"
```

De ongewijzigde Canonical generator staat uitsluitend een 3-delige versie `vX.Y.Z` toe. Het gegenereerde framework-**basissjabloon** gebruikt daarom `v0.2.15`, terwijl `A075_v02151_VERSION_MAPPING.json` expliciet de onderzoeksrelease `v0.2.15.1` vastlegt. De volledig geverifieerde A075-code staat onder `vendor/A075-v0.2.15.1/` in die instantie. Het sjabloon is **STAGED_NOT_FROZEN_NOT_CERTIFIED**: de wetenschappelijke GATE-implementaties, Python/C++ of Intel/CUDA-berekening, 2-of-3 en FREEZE/FULL zijn **niet stilzwijgend voltooid**.

### Bestaande diagnostische solver

```bat
set OPENBLAS_NUM_THREADS=1
set OMP_NUM_THREADS=1
set MKL_NUM_THREADS=1
run_all.cmd PILOT --n 1280 --restart 80 --cycles 3 --max-newton 3 --max-krylov-seconds 45 --allow-expensive --run-id LOCAL_V02151_N1280_001
```

`PILOT` voert echte Python FP64-berekeningen uit; uitkomsten moeten afzonderlijk gecontroleerd worden. Deze migratierelease bevat geen nieuwe pilotoutput.

### NVIDIA CUDA FP64 (veldpariteit; geen volledige Newton-GPU-solver)

```bat
run_all.cmd GPU_CUDA_FP64 --n 128 --out "C:\TEMP\A075_V02151_CUDA_FP64_PARITY.json"
```

Verifieert GL4-vorticiteitssnelheid volledig via native CUDA `torch.float64`/`complex128`. De referentie gebruikt de onafhankelijke NumPy FP64 GL4-route. Zonder NVIDIA CUDA weigert deze opdracht te draaien; **nooit** een CUDA-PASS door CPU-fallback. Een succesvolle pariteit is **uitsluitend een veldkernelcontrole**: nog geen aparte Euler- of Newton–Krylov-wetenschappelijke validatie. Intel Arc DD32 is als verplichte alternatieve validatielane geregistreerd maar de specifieke A075-GL4-kernel is nog **NOT_IMPLEMENTED/NOT_EXECUTED**. DD32 is niet gelijk aan FP32.

### PDF Visualizer

De echte `app_07-v0.2.0` werkt via een schema-geverifieerd `report_contract.json`; de bestaande adapter blijft behouden. Na een eigen nieuwe pilot:

```bat
set "SST_APP07_ROOT=%SST_WORKBENCH_ROOT%\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.0"
run_all.cmd APP07_REPORT "A075_Hydrodynamische_Resonante_Invanging_v0.2.15.1-outputs\LOCAL_V02151_N1280_001"
```

Rapporten tonen de werkelijke resultaten; app_07 mag geen science status verhogen. Voor volledige Framework v1.1.2 `FREEZE/BASIC/FULL/CERTIFY` moeten de A075-implementatie en beide wetenschappelijke lanes eerst verbonden en gevalideerd worden.

## Nog noodzakelijke gates

`BASIS_SOURCE` = geverifieerd; `EULER_LOCAL` = niet uitgevoerd totdat generator aanwezig en geverifieerd; `PYTHON_SCIENCE` = parent-evidence, in v0.2.15.1 niet opnieuw uitgevoerd; `CPP_SCIENCE` = NOT_EXECUTED; `GPU_INTEL_DD32` = NOT_EXECUTED; `GPU_CUDA_FP64` = NOT_EXECUTED; `FRAMEWORK_CERTIFY` = NOT_EXECUTED; `EQUILIBRIUM` = UNRESOLVED; `SPECTRUM` = BLOCKED.

Een succes op een generieke framework-selftest of de GPU-veldpariteit kan de A075 science gates niet vrijgeven.

## Literatuur

```latex
\begin{thebibliography}{99}
\bibitem{Ruban2018} V. P. Ruban (2018), ``Long-lived quantum vortex knots,'' \emph{JETP Letters} 107, 307--311, DOI: \url{https://doi.org/10.1134/S0021364018050120}.
\bibitem{SaadSchultz1986} Y. Saad and M. H. Schultz (1986), ``GMRES: A generalized minimal residual algorithm for solving nonsymmetric linear systems,'' \emph{SIAM J. Sci. Stat. Comput.} 7(3), 856--869. DOI: \url{https://doi.org/10.1137/0907058}.
\end{thebibliography}
```

## A075-v0.2.15.1 rapportage

`reports/app07_canonical_basis/report.pdf` (14 pagina's) en `contract.pdf` (9 pagina's) zijn werkelijk geproduceerd met **app_07 v0.2.0**. De bijbehorende exacte JSON-contractbytes, vier meetplots van de *geërfde* v0.2.15-pilot, `REPORT_RESULT.json`, SHA-256-manifest en REPORT_ONLY.zip zijn bewaard. `physics_computation_performed=false`, `framework_certification_performed=false`. De rapportage promoveert geen status.

Gebruik `python tools/build_release_report.py --app07-root "%SST_APP07_ROOT%" --out "C:\TEMP\A075_v02151_contract.json" --render-dir "C:\TEMP\A075_v02151_report"` met **nieuwe** outputpaden om het rapport te reconstrueren.
