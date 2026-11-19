# Centrale ENV-registratie — SST-Workbench

Dit document wordt onderhouden **samen met** `config/env_registry.toml` en `.env.example`. `doctor` leest de TOML-definities; dit document is de menselijke toelichting.

| Variabele | Type | Profiel | Standaard/beleid |
|---|---|---|---|
| `SST_WORKBENCH_ROOT` | directory | base | Automatisch via `.sst-workbench-root` |
| `SST_PYTHON` | commando | base | `python` (voor child processes) |
| `SST_NATIVE_THREADS` | geheel getal | base | `12` |
| `SST_EULER_GENERATOR_ROOT` | directory | euler | Exact vast pad voor v0.4.0 |
| `SST_EULER_GENERATOR` | alias | — | Alias van `_ROOT` |
| `SST_CANONICAL_FRAMEWORK` | directory | framework | Framework v1.1.2 RC2 GPU AUTOENV, rootrelatief; met `.env=AUTO` niet afhankelijk van parent-env |
| `SST_FRAMEWORK_ROOT` | alias | — | Alias van `SST_CANONICAL_FRAMEWORK` |
| `E010_ATLAS` | directory | e010 | E010 v0.4.0 outputdirectory |
| `SST_A075_ROOT` | directory | a075, a075_version | `A075-v0.2.9` (exacte gekozen werkmap) |
| `SST_A075_SOURCE_ROOT` | directory | a075 | Exact originele A075-bron **nog invullen** |
| `SST_APP07_PROJECT_ROOT` | directory | app07 | `05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer` (projecthoofdmap) |
| `SST_APP07_ROOT` | directory | app07 | `05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.0` (exacte versie) |
| `SST_VORTEXSIM_ARC_ROOT` | directory | vortexsim_arc | `05_apps/05_006_VortexSim_ArcA770/Euler3D_FreeSpace_Simulator_v0.2.5` |
| `SST_PKLSA_ATLAS_ADAPTER_ROOT` | directory | pklsa_adapter | `04_tools/A_geometry/4_A003_Atlas_Adapters/PKLSA_Universal_Atlas_Adapter_v0.1.0` |
| `SST_RIDGERUNNER_ROOT` | directory | ridgerunner | `04_tools/A_geometry/4_A002_ridgerunner` |
| `SST_KNOTPLOT_ROOT` | directory | knotplot | `04_tools/A_geometry/4_A001_knotplot` |
| `SST_FVI_IDEAL_JS` | bestand | fvi | `ideal_knots_data.js` **nog invullen** |
| `SST_A065_FREMLIN_PATH` | bestand | a065 | `knot.3_1u.short` |
| `SST_V048_DIR` | directory | v048 | v0.4.8 directory **nog invullen** |
| `SST_ATLAS_ROOT` | directory | atlas | Algemene atlas-root **nog invullen**; verschilt mogelijk van E010_ATLAS |
| `SST_KNOTS_DIR` | directory | knots | Externe knopenmap **nog controleren** |
| `SST_OUTPUT_BASE` | uitvoerdirectory | — | Alleen als expliciet opgegeven; kan nog niet bestaan |
| `SST_BACKEND` | enum | — | `python`, `cpp`, `arc` of `cuda` |

## Kwaliteitsregels

1. Registry definieert paden en required-profiles; `.env` bevat uitsluitend lokale overrides. Committable `.env.example` is de template; `.env` is git-ignored.
2. `AUTO` is onze bootstrap-conventie. Zonder geregistreerde default resulteert dit in `UNSET`, niet in willekeurige directory-scans.
3. Sommige aangeleverde waarden bevatten letterlijke placeholders (`C:\path\to`, `v0.x.y`) of control characters (`SST_V048_DIR`, `SST_ATLAS_ROOT`). Deze zijn daarom **niet** overgenomen als echte waarden.
4. De eerste `SST_CANONICAL_FRAMEWORK` verwees foutief naar Euler; de Windows-doctor-log bevestigde later het afzonderlijke frameworkpad `06_templates/SST_Falsifier_Framework/SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV`. Dit is vanaf v0.1.4 de vastgezette rootrelatieve default. Existentiestatus is geen certificering.
5. `SST_A075_ROOT` is vastgezet op `A075-v0.2.9`; `SST_A075_SOURCE_ROOT` blijft UNSET, omdat een gekozen werkversie niet noodzakelijk de originele bron is.
6. Path-existence en versienaamcontrole kwalificeren de ENV, niet de wetenschappelijke validatie. Framework-, seed- en broninhoud hebben voor productiecertificering nog eigen SHA-256-manifests en gates nodig.
7. Gebruik nooit een niet-uitgevoerde Python/C++- of Arc/CUDA-backend als `PASS`.

## Toevoegen van een nieuwe falsifier-variabele

1. Voeg `[variables.SST_XXX_ROOT]` toe aan `config/env_registry.toml`, met `type`, `description` en zo nodig `required_for`.
2. Voeg aan `.env.example` een commentaarregel toe of, bij bekend stabiel pad, `KEY=AUTO`.
3. Documenteer de variabele in deze tabel.
4. Laat de falsifier via de centrale `run.cmd exec --profile ... -- ...` starten; geef bronversies expliciet door.
5. Voeg een test toe voor ontbrekende/ongeldige afhankelijkheid; markeer niet-uitgevoerde backends als niet-gevalideerd.

## Nieuwe vaste projectpaden (v0.1.1)

Deze vijf directories zijn als **rootrelatieve defaults** opgenomen. Wie de Workbench naar een andere schijf verplaatst, hoeft de `.env` niet aan te passen zolang de interne structuur gelijk blijft. Een al bestaande `.env` blijft bruikbaar; registry-defaults worden ook zonder expliciete nieuwe regels toegepast.

| Profiel | Controle |
|---|---|
| `app07` | Bestaan zowel de APP07-projectmap als de vastgezette `app_07-v0.2.0`? |
| `vortexsim_arc` | Bestaat Euler3D FreeSpace Simulator v0.2.5? Geen claim dat Arc A770 backend draait. |
| `pklsa_adapter` | Bestaat de Universal Atlas Adapter v0.1.0? Geen alias van algemene atlas. |
| `ridgerunner` | Bestaat de Ridgerunner-map? Uitvoerbaarheid vereist aparte test. |
| `knotplot` | Bestaat de KnotPlot-map? Uitvoerbaarheid en licentiestatus niet getest. |

Bijvoorbeeld: `run.cmd doctor --profile app07 --profile vortexsim_arc --profile pklsa_adapter --profile ridgerunner --profile knotplot`.

**Niet verward:** `SST_ATLAS_ROOT` (algemene data-atlas), `E010_ATLAS` (E010 uitvoer) en `SST_PKLSA_ATLAS_ADAPTER_ROOT` (adapter-code) zijn drie verschillende dependencies. De onafhankelijke Python/C++- en Intel Arc/CUDA-validatiepaden blijven ongewijzigd; mapbestaan levert geen validatie-PASS.

## Update v0.1.2: exacte A075- en APP07-versies

Twee extra exacte locaties aangeleverd: `A075-v0.2.9` en `app_07-v0.2.0`.

- `SST_A075_ROOT` heeft een rootrelatieve default met versiebewaking `v0.2.9`.
- `SST_APP07_ROOT` wijst voortaan naar de **versiemap** `app_07-v0.2.0`; `SST_APP07_PROJECT_ROOT` bewaart de bovenliggende projectmap. Dit is een bewust gewijzigde betekenis ten opzichte van v0.1.1.
- `SST_A075_SOURCE_ROOT` blijft **UNSET** totdat de originele bron ondubbelzinnig is vastgesteld. `a075` controleert beide; `a075_version` controleert alleen de gekozen werkversie.
- Een bestaande `.env` met `SST_APP07_ROOT=AUTO` pakt automatisch de nieuwe versiedefault op. Een expliciet ouder projectrootpad in `.env` moet worden verwijderd of naar `SST_APP07_PROJECT_ROOT` worden verplaatst; de versiecontrole op `SST_APP07_ROOT` maakt dat zichtbaar.

```cmd
run.cmd doctor --profile a075_version --profile app07
run.cmd doctor --profile a075
```

Werkelijke directoryaanwezigheid is alleen te controleren op de lokale Windows-computer.

## Compatibiliteit met originele Workbench-catalogus (v0.1.3)

De rootmarker `.sst-workbench-root` blijft in beheer van de originele repository.
Het bootstrap-pakket bevat geen kopie ervan en controleert alleen of het bestand
bestaat. Het oorspronkelijke `catalog_schema: 1`, waar dat in de originele
catalogus is vastgelegd, wordt niet geïnterpreteerd of gewijzigd. Catalogus-
resolutie vergt een aparte adapter gebaseerd op de geverifieerde originele
`catalog_index.json` en `family_hierarchy.json`.

## v0.1.4: Bestaande .env bijwerken zonder handmatige `set`

`run.cmd init --sync` vult alléén templatekeys aan die nog niet in `.env` bestaan; bestaande waarden, commentaar en handmatige overrides blijven ongewijzigd. Hierdoor wordt `SST_CANONICAL_FRAMEWORK=AUTO` automatisch toegevoegd aan oudere `.env`-bestanden en verdwijnt de afhankelijkheid van een geërfde terminalinstelling voor dit pad. Bij een al aanwezige canonieke key verandert niets. Gebruik daarna `run.cmd doctor --profile framework`.

`SST_A075_SOURCE_ROOT` blijft afzonderlijk verplicht voor profiel `a075` en is niet automatisch gelijkgesteld aan `SST_A075_ROOT`. Andere optionele UNSET-variabelen worden alleen geblokkeerd als het relevante profiel expliciet wordt gekozen.
