# A078-v0.2.0 — Hidden-Mode Memory & Energy Backflow

**DEVELOPMENT ONLY / MODEL SCREENING / geen fysische Euler-certificering.**

Nieuwe, zelfstandige versie naast `A078-v0.1.0`. Behoud die oude map onveranderd. De broncontracten en wetenschappelijke hypothese zijn voor deze versie opnieuw vastgezet. Gebruikt de lokaal hash-gecontroleerde, **eerder uit Drive gereconstrueerde subset** van SST Falsifier Framework **v1.1.0**: het pakket is **niet** bewezen identiek aan een volledige originele frameworkrelease. Het originele E010 v0.4.0-databestand wordt niet meegekopieerd of bewerkt.

## Nieuw in v0.2.0

1. **Strikte match van `X(0)` en `Xdot(0)`:** twee waargenomen coaxiale ringen en zeven verborgen achtergrondringen. Een gecontroleerde vier-bij-zeven circulatie-responsmatrix bepaalt een drie-dimensionale nulruimte. Twee verschillende achtergrondcirculaties veroorzaken bij aanvang identieke waargenomen radii, z-posities en ring-snelheden (tot floating-point-precisie). De ringen blijven bij aanname cirkelvormig/coaxiaal. Het model bevat geen volledig vrij vervormbare driedimensionale filaments.
2. **Echte vorige meting:** integratie naar `t=-0.4` om een binaire eerdere positiesnapshot te definiëren; vervolgens evolutie naar `t=+0.4`. De meetuitkomst wordt bepaald door de daadwerkelijk berekende vorige z-positie, niet door een vooraf gekozen willekeurig groepslabel.
3. **Reproduceerbare statistiek:** 80 trajecten (40 per circulatiegroep), Jensen–Shannon-divergentie (JS), 499 permutations, 399 bootstrap-samples, en apart identieke-verborgen-toestand nulcontrole. Uitkomst alleen **model-screening**, geen fysisch geheugenbewijs.
4. **Gescheiden numerieke controles:** tijdstap 0.04/0.02/0.01, segmentresolutie 16/32/64, core-radius 0.12/0.16/0.20 (alle waarden dimensieloos). Dezelfde dynamische eindtijd, alle resultaten in JSON.
5. **Onafhankelijke rekenroutes:** Python/NumPy FP64; native C++17/pybind11 bij beschikbare compiler; Intel Arc via PyTorch XPU of NVIDIA via CUDA wanneer werkelijk aanwezig. `tools/run_cpp_reference.py` is ook onafhankelijk als C++17-executable uit te voeren, maar telt niet automatisch als pybind11 Framework-science-run.
6. **Source-reconciliation:** de Framework `SOURCE_MANIFEST` verwijst nu naar het stabiele `E010-v0.4.0/project.json` in plaats van naar een niet-bestaande ZIP. De aparte E010-adapter controleert de **daadwerkelijke ZIP of uitgepakte atlas**, de gepinde index-SHA en een bronkwalificeerbare 3_1 seed. E010 is **slechts geometrie-intake**; de cirkelvormige ringen in de hoofdtest zijn synthetische controle-geometrieën.
7. **Gate-correctie:** G3 (modelgeheugencontrole) is onafhankelijk van E010, G5 afhankelijk van G2/G3 maar niet G4, en de uiteindelijke G8 (fysisch Euler-bewijs) vereist wél E010, convergentie, backend- en onafhankelijke-brongates.

### Conclusiebeperkingen

Een statistische G3-PASS komt uit een bewust geconstrueerd modelsysteem met **verborgen, verschillende circulatiesterktes**: dit laat projectie-afhankelijke niet-Markov-dynamica zien, maar het bewijst niet dat een fysisch medium thermodynamische werkextractie, intern geheugen, stabiele knopen, of een SST Swirl Clock veroorzaakt. De achtergrond is een stelsel van coaxiale ringen, **niet** het oorspronkelijke discrete rooster van parallelle, vrij vervormbare cores. G8 blijft onbeslist tot een echte, geconvergeerde driedimensionale Euler-berekening met onafhankelijke gegevens beschikbaar is.

## Installeren (Windows)

Pak de versie-ZIP uit in de bestaande SST-Workbench root:

```text
C:\workspace\projects\SST-Workbench\
  01_research\A_falsifiers\A078_hidden_mode_memory_backflow\
    A078-v0.1.0\  (bestaand; behouden)
    A078-v0.2.0\  (nieuw)
```

Het ZIP bevat alleen de nieuwe `A078-v0.2.0`-versiemap: **geen bestaand `FAMILY.yaml` wordt overschreven**. Voeg `v0.2.0` toe aan de al bestaande `FAMILY.yaml`/catalogusregistratie nadat de huidige repository-index is gecontroleerd. A078 is afkomstig uit het eerdere A078-project en is niet opnieuw als vrij catalogus-ID geclaimd. Niet automatisch op een bestaande directory installeren als die al aangepast is.

Benodigd: een geschikte Python-omgeving (NumPy, SciPy, pytest, pybind11, reportlab), LaTeX (MiKTeX of TeX Live) en voor C++ Visual Studio 2022 x64 Build Tools. Voor PyTorch XPU/CUDA: een aparte, met jouw Python en besturingssysteem compatibele build; sla GPU niet stilzwijgend over. Intel Arc A770 heeft beperkte hardware-FP64-capaciteit: de GPU-kernel gebruikt expliciet FP32 en wordt op tolerantie vergeleken met Python FP64.

### Vóór de run

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A078_hidden_mode_memory_backflow\A078-v0.2.0
set "SST_WORKBENCH_ROOT=C:\workspace\projects\SST-Workbench"
set "SST_PYTHON=python"
set "E010_ATLAS=C:\workspace\projects\SST-Workbench\01_research\E_pipelines\E010_pklsa_parametric_knot_link_seed_atlas\E010-v0.4.0\SST_Parametric_Knot_Link_Seed_Atlas_v0.4.0_outputs"
```

Of wijs `E010_ATLAS` naar de gepinde originele `.zip` indien die aanwezig is. De externe `PKLSA_Universal_Atlas_Adapter_v0.1.0` moet daadwerkelijk aanwezig zijn onder `04_tools\A_geometry\...`.

### Runvolgorde

Het protocol in de opgeleverde versie is **al bevroren**. Verander de JSON/science/TeX protocolbestanden niet meer; maak anders een nieuwe correct versie.

```bat
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd ATLAS_VERIFY
python -m pytest -q tests
python tools\run_cpp_reference.py
run_all.cmd BASIC
run_all.cmd FULL
run_all.cmd CERTIFY
```

`BACKEND_PREFLIGHT` bewijst geen wetenschappelijke kerneluitvoering. Controleer na FULL/CERTIFY expliciet `AUTO_BACKEND_MATRIX.json` op `scientific_execution:true` voor een echt uitgevoerde Python of C++ referentie en een **daadwerkelijk uitgevoerde XPU/CUDA GPU**, evenals de input/physical-final-time-hashes. Een CLI-C++-run telt niet voor het Framework-contract als de pybind11-module niet uitgevoerd is. Zelfs bij een 2-of-3 uitvoerings-PASS kunnen G1/G4/G5/G6/G7/G8 afzonderlijk **UNRESOLVED/FAIL** zijn. De optie `[backends.sycl].enabled=true` activeert G6 in de bestaande Framework 1.1.0 gate-remap; zij claimt geen SYCL-uitvoering. De GPU-rekenkern in dit pakket gebruikt PyTorch XPU of CUDA.

### Archieven en versies

Bij de Framework-run:

- `./hidden_mode_memory_backflow_v0.2.0-outputs/` bevat de ruwe trajecten, de uitgebreide statische en temporele diagnostiek, exact bronregister, backend-manifesten, gate-ledgers en bronhashes;
- `../hidden_mode_memory_backflow_v0.2.0-outputs__<RUN_ID>_BLIND.zip`, plus `.sha256`, en een versie/Run-ID-specifieke wetenschappelijke PDF worden naast de versiemap geschreven; bij latere toestemming kan er apart een `*_REVEALED.zip` verschijnen;
- privé-bestanden onder `private/` zijn **nooit** onderdeel van de blinde ZIP. De installatie-ZIP bevat wel commitments en revealmateriaal: niet publiek delen.

Een lokale proefrun zonder E010 of GPU blijft volgens de contractspecificatie blokkeren en levert uitsluitend een diagnostisch blind archief en PDF op. Eerdere uitvoeringen worden niet overschreven, maar met uniek RUN-ID gearchiveerd.

## Wat is nog nodig voor de volgende fysische stap?

- Full-field Euler trajecten voor een gematcht ringpaar met daadwerkelijk vrij vervormbare achtergrondkernen; onafhankelijke seeding via E010 waar fysisch toepasselijk.
- Ruimtelijke, temporele en finite-core-convergentie apart certificeren; vaste fysische eindtijd, snelheid-matchcontrole opnieuw voor elke resolutie.
- Echte GPU-uitvoering op jouw Intel Arc of NVIDIA CUDA, inclusief hardware/device-provenance.
- Energieboekhouding inclusief interactie-energie, niet alleen ringzelfenergie, en geen claim over werkextractie zonder expliciet actuatorprotocol.

## Publicaties

```latex
\bibitem{Muruga2026} L. Muruga, F. Ginot, S. A. M. Loos, C. Bechinger, ``The extraction of work from hidden degrees of freedom,'' Nature Physics (2026), https://doi.org/10.1038/s41567-026-03442-w.
\bibitem{Saffman1992} P. G. Saffman, Vortex Dynamics, Cambridge University Press (1992), https://doi.org/10.1017/CBO9780511624063.
\bibitem{Lin1991} J. Lin, ``Divergence measures based on the Shannon entropy,'' IEEE Transactions on Information Theory 37, 145--151 (1991), https://doi.org/10.1109/18.61115.
```
