# A080-v0.3.1 — Windows herstelpatch v2 (back-upfout)

Deze hotfix vervangt **uitsluitend de hersteltool**. De reparatiepayload zelf is identiek aan de eerdere hotfix en komt uit de door de gebruiker aangeleverde Framework v1.1.2-template.

## Oorzaak en correctie

De eerdere `repair_A080_v031.py` mislukte in de back-upfase bij `shutil.copy2(dst,dstbackup)` met `[WinError 2]` onder Windows/Python 3.14. Het log vermeldde niet welke van de zes bron-/doelpaden het probleem veroorzaakte. De v2-tool gebruikt daarom geen `shutil.copy2`: hij leest de zes originele bestanden als bytes en maakt een **enkele korte, geverifieerde ZIP-back-up in de familiemap** voordat hij iets wijzigt. Na reparatie voert hij `verify_selfcontained.py` uit; bij mislukking rolt hij reeds gewijzigde bestanden terug. Een eerdere mislukte back-upmap kan blijven bestaan en wordt niet gewijzigd.

## Installatie

Pak de inhoud van `A080_v0.3.1_WINDOWS_REPAIR_V2.zip` uit in de **familiemap** met `A080-v0.3.1` ernaast; overschrijf de *oude hersteltool* `repair_A080_v031.py`, maar **niet** de bestaande `A080-v0.3.1`-map.

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler
python repair_A080_v031.py --dry-run
python repair_A080_v031.py
cd A080-v0.3.1
python verify_selfcontained.py
python -m pytest -q tests_a080
run_all.cmd FREEZE
run_all.cmd BACKEND_PREFLIGHT
run_all.cmd BASIC
```

Verwacht na herstel: `runtime_verified: 165`, `source_files_verified: 35`, `status: PASS`. Een tweede uitvoer van de hersteltool toont `ALREADY_REPAIRED` zonder bestandswijzigingen. De archiefnaam is `A080-v031-before-fix-YYYYMMDDTHHMMSSZ-xxxxxx.zip`.

## Veiligheidsvoorwaarden

- De bevroren v0.3.0 wordt niet aangeraakt.
- Als `preregistration/FROZEN_PROTOCOL.json` in v0.3.1 bestaat, stopt het script zonder wijzigingen.
- Geen enkele afwijkende science- of runtime-hash wordt stilzwijgend geaccepteerd, behalve de drie expliciet gekwalificeerde te herstellen Framework-bestanden.
- `RUNTIME_SNAPSHOT_MANIFEST.json` wordt **nooit** aangepast.
- De tool kopieert geen privémateriaal in de back-up, behalve de zes specifiek te vervangen scripts/manifests; de back-up bevat wel de oude bronbytes en moet lokaal worden bewaard.
- Een herstelde `BACKEND_PREFLIGHT` is geen GPU-wetenschapsvalidatie. Intel Arc GPU-wetenschappelijke uitvoering moet op de doelmachine nog worden aangetoond; FP32 blijft `SCREENING_ONLY`.

## Getest

De hersteltool is op Linux getest met een geïsoleerde kopie van de oorspronkelijke, beschadigde v0.3.1: alle drie de runtime-hashfouten plus de drie oudere instance-bestanden werden in een enkele run hersteld. De oorspronkelijke zes bytesets waren controleerbaar in de back-up-ZIP. Idempotentie en geforceerde rollback na een gesimuleerde postcheck-fout zijn eveneens getest. Een echte Windows/Python 3.14-proef en daadwerkelijke Intel Arc-berekening zijn **niet** uitgevoerd in deze omgeving.
