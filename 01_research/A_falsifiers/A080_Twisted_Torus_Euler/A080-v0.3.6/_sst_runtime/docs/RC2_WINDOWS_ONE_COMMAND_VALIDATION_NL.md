# SST Falsifier Framework v1.1.2 RC2 - alles-in-een Windows acceptatie

Vanuit een gewone Windows Command Prompt (cmd.exe):

```bat
set "WB=C:\workspace\projects\SST-Workbench"
set "SST_CUDA_ARCH=sm_61"
cd /d "%WB%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
call run_all_windows_acceptance.cmd "%TEMP%\SST_A999_E010_trefoil_18736"
```

De opdracht controleert achtereenvolgens: CUDA Python-omgeving, volledige regressies, native CUDA FP64, native CUDA DD32, Intel Python-omgeving, volledige regressies en native Intel DD32. Elke GPU-run roept `run_a999_precision_validation.cmd` aan, zodat ook FREEZE, FULL, het normale rapport, de archivering en de onafhankelijke G10-auditor worden uitgevoerd.

De `.cmd` maakt geen aparte kopie van de E010-dataset. De gegeven map moet `DATASET_MANIFEST.json` bevatten en wordt alleen gelezen. Elke A999-run maakt zijn eigen tijdelijke instantie en outputs.

**Logging:** iedere fase wordt live naar het scherm en een eigen `.log` geschreven. Een onafhankelijke heartbeat meldt iedere 15 seconden dat de fase nog actief is, zonder een neppercentage te melden. Logs en fasebewijzen (`*.receipt.json`) komen standaard onder `SST-Workbench\10_docs\framework_release_acceptance\v1.1.2_RC2_<random>`. Zet desgewenst `SST_ACCEPTANCE_LOG_ROOT` op een bestaande schrijfbare andere opslaglocatie.

**Releasevoorwaarde:** de eindcontrole controleert de loghashes, alle 7 fasen, de drie onafhankelijke A999-audits, backendcategorieen, gekozen GPU-precisie en dat de fysische kwalificatie `NOT_EVALUATED` blijft. Bij de eerste fout worden latere fasen niet uitgevoerd; `WINDOWS_ACCEPTANCE_SUMMARY.json` wordt alsnog geschreven met `NOT_CERTIFIED`.

**Beperking:** de automatische omgevingsinstaller wordt bij `created=false` alleen in de hergebruikmodus getest. Een volledige internet-installatie van een nieuwe Intel/CUDA-venv is dan nog niet bewezen. De wetenschappelijke Euler-stabiliteit, tijds- en ruimteconvergentie en fysische SST-claims worden met deze integratietest niet beoordeeld.
