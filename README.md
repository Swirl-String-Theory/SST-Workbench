# SST-Workbench Environment Bootstrap v0.1.4

Doel: één ENV-register, geen handmatige `set`-opdrachten, geen wijzigingen aan permanente Windows-variabelen, geen foutieve stilzwijgende padfallbacks.

## Installatie

1. Maak eerst een backup of commit. Kopieer **de inhoud** van deze pakketmap naar `C:\workspace\projects\SST-Workbench`, zonder bestaande gelijknamige bestanden blind te overschrijven. Merge `.gitignore.additions` handmatig met de bestaande `.gitignore`.
2. Start vanuit de root `run.cmd init` (maakt alleen indien afwezig `.env` aan). **Bij een bestaande installatie:** `run.cmd init --sync` voegt uitsluitend ontbrekende templatekeys toe, zonder bestaande waarden te wijzigen.
3. Start `run.cmd doctor` voor basiscontroles; dit werkt zonder extra terminal-`set`.
4. Voeg ontbrekende *echte* bronlocaties toe aan `.env` en controleer de afhankelijkheidsprofielen.

> `run.cmd` gebruikt Python 3.11+ via `python` of `py -3` op het Windows PATH om de bootstrap te laden. `SST_PYTHON` bepaalt de interpreter voor *uitgevoerde scripts*, niet de eerste bootstrapstap. Eenmalige Python-installatie/PATH-configuratie is dus nog wel nodig.

## Opdrachten

```cmd
run.cmd init
run.cmd init --sync
run.cmd doctor
run.cmd doctor --profile euler --profile e010
run.cmd doctor --profile euler --profile framework --profile a075_version
run.cmd doctor --profile a075
run.cmd doctor --profile app07 --profile vortexsim_arc
run.cmd doctor --profile pklsa_adapter --profile ridgerunner --profile knotplot
run.cmd doctor --json
run.cmd get SST_EULER_GENERATOR_ROOT
run.cmd exec --profile euler -- python -c "import os; print(os.environ['SST_EULER_GENERATOR_ROOT'])"
run.cmd shell --profile euler
```

`run.cmd shell` opent een **nieuwe** CMD-subshell met geladen ENV, zonder de bestaande terminal aan te passen. `exec` voert één child-proces uit; onderliggende C++- en Intel Arc/NVIDIA CUDA-processen erven die omgeving. De backend moet zelf nog worden gecompileerd/uitgevoerd/gevalideerd.

Voor een falsifier kun je het template `templates\falsifier\run.cmd` in zijn projectmap kopiëren en desgewenst het profiel aanpassen. Een shellscript zonder eigen `run.cmd` kan direct via `run.cmd exec --profile <profiel> -- <commando>` worden gestart.

## Automatische bronlocaties

`config/env_registry.toml` bevat de bekende **exacte** Euler v0.4.0-, E010 v0.4.0-, A065/Fremlin-, APP07 v0.2.0-, A075 v0.2.9-, VortexSim Arc v0.2.5-, PKLSA Adapter v0.1.0-, Ridgerunner- en KnotPlot-paden relatief ten opzichte van de rootmarker. Die defaults zijn `READY` als de bestanden echt bestaan. Eventuele lokale overrides staan in `.env`, syntax `KEY=VALUE` (geen `set`, geen backslash-escaping). `AUTO` kiest uitsluitend een gedefinieerde default. De Workbench-root wordt via `.sst-workbench-root` gevonden, onafhankelijk van de directory waarin je de terminal opent.

`SST_CANONICAL_FRAMEWORK` heeft vanaf v0.1.4 de uit de Windows-doctor-log bevestigde standaarddirectory `06_templates/SST_Falsifier_Framework/SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV`, los van de Euler Generator. Deze padvalidatie bewijst geen frameworkcertificering. Een expliciete parent-env blijft ondersteund maar `.env` kan de stabiele centrale instelling afdwingen met `SST_CANONICAL_FRAMEWORK=AUTO`. De optie `init --sync` voegt deze regel automatisch toe aan een bestaande `.env` als deze ontbreekt.

`SST_EULER_GENERATOR` is een compatibiliteitsalias van `SST_EULER_GENERATOR_ROOT`. `SST_CANONICAL_FRAMEWORK` is **een afzonderlijke dependency** v1.1.2, nooit een alias van Euler v0.4.0. `SST_APP07_ROOT` is de exacte versie `app_07-v0.2.0`; `SST_APP07_PROJECT_ROOT` is de bovenliggende projectmap. `SST_A075_ROOT` is exact `A075-v0.2.9`, maar `SST_A075_SOURCE_ROOT` blijft een afzonderlijke, nog onopgeloste oorspronkelijke bron.

Dit pakket leest nog **geen** `catalog_index.json`, omdat de feitelijke velden/locaties niet in de aangeleverde gegevens staan. De vaste versiepaden zijn expliciet; onbekende locaties krijgen `UNSET`/`BLOCKED`, niet `latest`. Een latere catalogusadapter kan uitsluitend worden toegevoegd op basis van de geverifieerde catalogusstructuur.

## Provenance

Elke via `exec` of `shell` gestarte actie schrijft een JSON-snapshot naar `.sst/env_runs/` met de effectieve geregistreerde ENV, registry-SHA-256, eventuele file-SHA-256, geselecteerde profielen, opdracht en exitcode. Die snapshots worden niet automatisch gecommit en bevatten lokale paden. Een exitcode 0 is **geen** wetenschappelijke gate-PASS. Geen hash van een directory/volledige bronboom wordt geclaimd.

## Prioriteit en afhandeling van fouten

De prioriteit is `.env` > geërfde procesomgeving > registry-default; root komt altijd van de rootmarker. Een conflicterende root of een conflicterende legacy-alias wordt gemarkeerd als `CONFLICT`. Een pad met `<placeholder>`, tab of andere control characters wordt `INVALID`. Een niet-bestaand pad wordt `MISSING`. Benodigde afhankelijkheden met status anders dan `READY` blokkeren de uitvoering voor dat profiel.

## Tests

```cmd
python -m unittest discover -s tests -v
```

Zie `docs/ENVIRONMENT.md` voor het volledige register.

## Update v0.1.1 (vijf doorgegeven locaties)

Geregistreerd: APP07, VortexSim Arc A770 (`Euler3D_FreeSpace_Simulator_v0.2.5`), PKLSA Universal Atlas Adapter v0.1.0, Ridgerunner en KnotPlot. Alle defaults zijn relatief aan `SST_WORKBENCH_ROOT`; er zijn geen lokale hardcoded `C:\...`-paden toegevoegd.

Een reeds aanwezige `.env` wordt **niet** vervangen; de nieuwe registry-defaults worden automatisch gebruikt. Alleen wanneer je een locatie op jouw machine wilt overschrijven voeg je de variabele aan `.env` toe. `doctor` kan op een andere computer `MISSING` melden; de aangeboden paden zijn doorgegeven door de gebruiker, niet hier op de Windows-machine geverifieerd.

## Update v0.1.2 (A075 en APP07 exacte versies)

Nieuwe rootrelatieve defaults:

```dotenv
SST_A075_ROOT=AUTO
SST_APP07_PROJECT_ROOT=AUTO
SST_APP07_ROOT=AUTO
```

Deze resolver exporteert `SST_A075_ROOT` als de exacte map `A075-v0.2.9` en `SST_APP07_ROOT` als de exacte map `app_07-v0.2.0`. De APP07-hoofdmap blijft apart beschikbaar als `SST_APP07_PROJECT_ROOT`. De oorspronkelijke bron `SST_A075_SOURCE_ROOT` is **niet bewezen gelijk** aan `SST_A075_ROOT` en wordt daarom niet ingevuld.

**Compatibiliteit:** v0.1.1 gebruikte `SST_APP07_ROOT` voor de projecthoofdmap. Vanaf v0.1.2 betekent dit de versiemap, overeenkomstig de initiële ENV-variabele. Bestaande `.env`-bestanden blijven onaangeroerd. Controleer expliciete overrides in `.env` wanneer doctor een versieconflict meldt.

```cmd
run.cmd doctor --profile a075_version --profile app07
run.cmd doctor --profile a075
```

De eerste controle vereist de gekozen A075-versiemap en de twee APP07-directories. De tweede vereist bovendien de nog onbekende originele A075-bron en kan daarom terecht `BLOCKED` tonen.

## Update v0.1.3 — behoud van originele marker en catalogusschema

**Belangrijk:** het pakket levert bewust **geen** `.sst-workbench-root` meer mee.
Dat bestand is eigendom van de oorspronkelijke SST-Workbench en mag bij
installatie/uitpakken niet worden vervangen. De gebruiker heeft een marker
meegestuurd met de tekst `SST-Workbench root marker; version 1`; daarnaast
meldt hij dat in de oorspronkelijke catalogus `catalog_schema: 1` wordt gebruikt.
Deze twee gegevens worden niet gelijkgesteld: de exacte locatie en volledige
structuur van het oorspronkelijke catalogusschema zijn niet geverifieerd.

De bootstrap gebruikt de bestaande `.sst-workbench-root` uitsluitend als
**bestandsmarkering** voor de projectroot, zonder diens inhoud te inspecteren,
aan te passen, te migreren of een nieuwe schemaversie te vereisen. Een marker
met de inhoud `catalog_schema: 1` en een marker met de aangeleverde versie-1-tekst
werken allebei. Het oorspronkelijke `catalog_index.json` en
`family_hierarchy.json` worden nergens aangemaakt of gewijzigd.

De huidige ENV-configuratie in `config/env_registry.toml` is onafhankelijk
van het catalogusschema; de bootstrap **claimt niet** de catalogus al te lezen.
Bewaar het oorspronkelijke rootmarkerbestand en de catalogusbestanden.

**Bestaande installatie:** v0.1.3 kan zonder het meegeleverde markerbestand
worden overgenomen in een bestaande SST-Workbench. Niet handmatig een nieuwe
marker plaatsen als de originele al bestaat. Als het oorspronkelijke bestand
ontbreekt, herstel het eerst uit de repository/back-up voordat `run.cmd`
wordt uitgevoerd.

## Update v0.1.4 — gevalideerde Windows-log van 12 november 2026

De Windows-log bevestigt dat de originele rootmarker `SST-Workbench root marker; version 1` ongewijzigd werkt. De bootstrap meldt READY voor de bekende basis-, Euler-, framework-, APP07- en A075-versiepaden. Alleen het A075-profiel dat ook de originele bron vereist meldt BLOCKED op `SST_A075_SOURCE_ROOT`. Dit blijft bewust UNSET.

Nieuwe framework-default: `06_templates/SST_Falsifier_Framework/SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV`. Gebruik `run.cmd init --sync` om aan een bestaande lokale `.env` automatisch ontbrekende `AUTO`-sleutels toe te voegen (zonder bestaande waarden, commentaar of paden te herschrijven). Daarna: `run.cmd doctor --profile euler --profile framework --profile a075_version --profile app07`.

Een geërfde legacy-alias voor Euler geeft niet langer een waarschuwing als deze dezelfde effectief opgeloste directory aanwijst. Een **afwijkende** legacy-alias blijft zichtbaar als waarschuwing en wordt bij een canonieke `.env`-keuze niet overgenomen.

Geen wijzigingen aan `.sst-workbench-root`, `catalog_schema: 1`, catalogusbestanden of bestaande falsifiers. Run- en backendvalidatie worden niet als PASS geclaimd.
