# A080-v0.3.1 Windows-reparatie v3

Herstelt beschadigde **of ontbrekende** embedded runtimebestanden na een onderbroken v1/v2-herstel.
De drie vertrouwde framework-bestanden komen uit de oorspronkelijke aangeleverde Framework v1.1.2-ZIP; de originele RUNTIME_SNAPSHOT_MANIFEST.json wordt nooit opnieuw berekend.

1. Pak deze ZIP uit in de **A080-familiemap**, naast A080-v0.3.1. Kies vervangen voor `repair_A080_v031.py`.
2. Voer uit vanuit de familiemap: `python repair_A080_v031.py --dry-run`; daarna `python repair_A080_v031.py`.
3. Het script archiveert bestaande originelen in een uniek `A080-v031-before-fix-*.zip` in de familiemap, inclusief expliciete markers voor aanvankelijk ontbrekende bestanden.
4. `cd A080-v0.3.1`; `python verify_selfcontained.py`; `python -m pytest -q tests_a080`; daarna `run_all.cmd FREEZE` en `run_all.cmd BACKEND_PREFLIGHT`.

Het script weigert wijzigingen als `preregistration/FROZEN_PROTOCOL.json` aanwezig is, als onverwachte hashes afwijken of als overige runtimebestanden gewijzigd zijn. Het raakt v0.3.0 niet aan.

LET OP: er is lokaal geen Windows/Intel Arc-test uitgevoerd. Deze reparatie kwalificeert geen GPU-science backend.
