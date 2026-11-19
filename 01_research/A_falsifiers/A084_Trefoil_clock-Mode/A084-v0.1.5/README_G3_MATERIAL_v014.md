# A084-v0.1.4 — geheugenbegrensde materiële Ruban-tracker

**DEVELOPMENT ONLY — G3 UNRESOLVED, G4 BLOCKED.** De nieuwe module volgt een materiële gesloten Ruban T(2,3)-curve plus dwarsdoorsnede-ringen in hetzelfde niet-lineaire, ongedwongen, incompressibele, periodieke Euler-snelheidsveld. Er worden geen volledige 3D-tijdreeksen opgeslagen. De module **bewijst nog geen materiële vortexbuis**: het is een tracer-model met een Gaussisch geregulariseerd vorticiteitsveld. Het CPU-resultaat is niet automatisch GPU-gevalideerd.

## Installatie (naast v0.1.3, nooit daaroverheen)

Pak `A084-v0.1.4_SOURCE.zip` uit onder `01_research\A_falsifiers\A084_Trefoil_clock-Mode\`, zodat beide folders `A084-v0.1.3` en `A084-v0.1.4` bestaan. Installeer bestaande `requirements.txt` in de gekozen omgeving.

```bat
cd /d "C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A084_Trefoil_clock-Mode\A084-v0.1.4"
run_all.cmd
run_g3_material_tests.cmd
run_g3_material_cpu.cmd
```

`run_g3_material_cpu.cmd` genereert automatisch een nieuwe UTC-run-ID in `..\A084-v0.1.4-outputs\material_g3_YYYYMMDDTHHMMSSffffffZ`. Bestaande runfolders worden nooit overschreven. Voor een eigen run:

```bat
python scripts\g3_material_tracker.py --config configs\g3_material_cpu_n16.json --output "..\A084-v0.1.4-outputs\my_unique_run_01"
```

Een bestaand outputpad resulteert in `CREATE_ONLY_OUTPUT_EXISTS` vóór de berekening.

## Meetbaar en fysisch begrensd

* **Materieel transport**: Euler + positie-integrator delen dezelfde Runge–Kutta-vierstap-tijdstippen. De Euler-basis en de vortex-plus-achtergrondvelden evolueren *samen*; er is geen star geforceerde achtergrond. Trilineaire veldinterpolatie vergt onafhankelijke interpolatie-/tijdstapconvergentie.
* **Geometrische knot-test**: per meettijd worden meerdere projecties geëvalueerd; knotdeterminant `|Delta(-1)|=3` is noodzakelijk voor de nominale trefoil, maar geen volledige knotidentificatie en geen continue-tijd-isotopiebewijs.
* **Naderings-/contactscherm**: minimale afstand van niet-buursegmenten, inclusief beperkte periodieke beeldcontrole, vergeleken met de *actueel* waargenomen maximale ringafstand tot het centrum. Lokale kromming, niet-bemonsterde contactmomenten en de volledige materiaaloppervlakte worden niet gecertificeerd.
* **Kelvin-diagnostiek**: circulatie rond elke meegevoerde gesloten ring via midpoint-lijnintegraal. Kleinschalige discretisatie, circulatieflux en trajectintegratie vereisen onafhankelijke convergentie.
* **Vorticiteitsuitlijning**: gemeten |cos| tussen geometrische materiële tangent en geïnterpoleerde vorticiteit. De Gaussische seed is niet gegarandeerd een afzonderlijke vortexlijn. Slechte uitlijning verhindert een materiële vortexbuiskwalificatie.
* **Relatieve geometrie**: Kabsch-rotatie/translatie voor corresponderende materiaalmarkers, plus optionele cyclische relabeling voor **vorm**. Rotatie is geen continue symmetrie van een kubisch periodiek Euler-domein; deze fit is diagnostisch, niet G3-bewijs.
* **Echte terugkeerkandidaat**: vereist een strikt **interieur lokaal minimum**, een *voorafgaande* excursie boven vooraf geregistreerde drempel, én een vooraf bepaalde minimale tijd. Eindpunten of direct na t=0 kleine afstanden zijn geen cycli. Zelfs een kandidaat is geen periodieke Euler-baan.
* **Geheugenstrategie**: één actueel 3D-Euler-veld plus tijdelijk benodigde Runge–Kutta/FFT-arrays, actuele materiële markers en online JSONL-metingen. Geen volveldsnapshotgeschiedenis, geen dense Jacobiaan en geen continue groeiende minima-lijst. O(N^3) veldgeheugen, O(P*R) tracers, O(P^2) contactcontroles per meettijd; niet voldoende voor grote N zonder aanvullende GPU-herstructurering.

## Gate-status

| Gate | v0.1.4 toestand | Vereiste voor vrijgave |
|---|---|---|
| G0 | BLOCKED | Werkelijk lokale A075 / Euler Trajectory Generator v0.4.0 en Framework v1.1.2 bronhashes verifiëren |
| G1 | BLOCKED | a/dx >= 4, onafhankelijke kern-/rooster-/boxcontrole plus materiële vortexbuis |
| G2 | SCREENING | Energie, heliciteit, divergentie en Kelvin-circulatie convergent |
| G3 | UNRESOLVED | Relatief stationair of periodiek **volledig** Euler-basisveld; materiaal/veldterugkeer, topologie, echte orbit en onafhankelijke ladders |
| G4 | BLOCKED_G3 | Tijdafhankelijke tangent-/Floquet-operator ná G3-certificatie |
| G6 | BLOCKED | Same-mode M/K/G na geïsoleerde mode |
| G7 | NOT_EXECUTED | GPU-materiaaltracer en volledig veld tegen onafhankelijk CPU-pad valideren |
| G8 | BLOCKED | Zelfstandige N, dt, a, L, interpolatie- en aantal-tracers-ladders |
| G9 | NOT_EVALUATED | Universele klokschaling pas na meerdere onafhankelijke modi |

**GPU-beperking:** native A080 Intel Arc SYCL/DD32-worker blijft ongewijzigd en evolueert twee Euler-paden. Hij heeft geen nieuwe v0.1.4-materiaaltracers. Zijn oude N256-geheugenraming is circa 25.31 GiB tegenover een GPU-budget van 10 GiB en blijft geblokkeerd. GPU is niet stiekem als PASS aangemerkt.

## Echte data uit de meegeleverde N16-screening

`A084-v0.1.4-outputs/material_g3_cpu_n16_DEVELOPMENT` bevat een eigen `G3_MATERIAL.json`, `G3_MATERIAL.sha256` en `material_stream.jsonl` (7 regels), zonder 3D snapshots. De code is onafhankelijk van doelwaarden van α, c, m_e en de SST-klokfactor; de tests kunnen geen klokhypothese fitten.

## Wetenschappelijke stopregels

Een constant blijvende knotdeterminant of gesloten tracerpolygonen zijn **geen** bewijs van een complete materiële vortexbuis. Zelfs een exacte Lagrangiaanse curve kan langs een niet-vortexlijn bewegen, als de initiële tangent niet evenwijdig is aan vorticiteit. Een slechte fysische uitkomst op onopgeloste kernroosters falsifieert de hypothese niet. G4 Ritz van v0.1.3 blijft uitsluitend een bevroren-operator-diagnostiek; v0.1.4 claimt geen eigenfrequentie of Swirl Clock.
