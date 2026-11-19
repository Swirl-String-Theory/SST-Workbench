# A076-v0.3.0 — aanbevolen vervolgstappen

**Doel:** herstel de ontbrekende Intel Arc XPU-uitvoering (G19), behoud de ongewijzigde FREEZE en auditeer eerder geproduceerde BLIND-archieven. **Geen nieuwe wetenschappelijke versie of broncodepatch.**

Plaats alle drie bestanden in dezelfde aparte map, bijvoorbeeld `C:\workspace\projects\SST-Workbench\10_docs\A076_next_actions\`. Open een Windows-opdrachtprompt (CMD) in die map.

## 1. Controleer huidige Python-omgevingen

```cmd
A076_NEXT_STEPS.cmd DIAG
```

Dit controleert de bestaande Workbench `.venv`, Python 3.13 en Python 3.14 (indien geïnstalleerd) en voert een **echte tensoroperatie** op Intel Arc uit. Een `xpu_test = PASS` bewijst alleen apparaatuitvoering, nog niet het Ruban-traject.

## 2. Auditeer bestaande resultaten zonder te rekenen

```cmd
A076_NEXT_STEPS.cmd AUDIT
```

Of voor één specifiek ZIP-bestand:

```cmd
A076_NEXT_STEPS.cmd AUDIT "C:\pad\naar\finite_core_spectral_abc_v0.3.0-outputs__..._BLIND.zip"
```

Het script vergelijkt de SHA-256-sidecar, de ZIP-bestandscontrole, beide interne manifests en toont de gate-ledger, A/B/C en G19. De automatische zoekmodus zoekt alleen in de A076-versiemap en haar bovenliggende map.

## 3. Herhaal FULL alleen bij werkende Intel XPU

Kies **uit de DIAG-uitvoer** een interpreter met `xpu_test = PASS` en de vereiste numpy/pybind11/setuptools. Als de oude Python 3.13 werkt:

```cmd
set "SST_PYTHON=C:\Program Files\Python313\python.exe"
A076_NEXT_STEPS.cmd FULL_GPU
```

De batch weigert FULL als de GPU niet echt werkt. Na een geslaagde XPU-controle voert hij `run_all.cmd BACKEND_PREFLIGHT`, `run_all.cmd FULL` en een archiefaudit uit. De framework-run archiveert de vorige outputs onder een unieke naam. De Python-ABI kan een aparte `_sst_native.cp313...pyd` vereisen; de preflight bouwt die indien mogelijk. Gebruik nooit een `.pyd` van een andere Python-ABI.

**Niet doen:** `FREEZE` of configuraties wijzigen om een ontbrekende GPU als PASS te forceren. Installeer PyTorch niet blind in de bevroren omgeving; onderzoek eerst de eerder werkende 3.13-XPU-installatie.

## 4. Beslis na de nieuwe GPU-run

- Indien `G19=PASS` en daadwerkelijk GPU-traject overeenkomt met Python, zijn de **twee codevalidatiepaden** afgedekt. Dit is nog geen fysische stabiliteit.
- Indien `G19=UNRESOLVED`, is software/omgeving de blokkade; geen fysische conclusie wijzigen.
- `G6`, `G4`, `G11`, `G5`, `G8` blijven losstaand. De volgende **nieuwe preregistratie** moet de ruimtelijke asymptotiek, een echte topologische uitsluiting en branchcontinuatie onderzoeken. Voer geen lange trajectruns uit door alleen v0.3.0-configuraties te wijzigen: vereist een nieuwe versie.

**Bewijsstand (v0.3.0 FULL):** G10 PASS (Python+C++); G16 PASS (tijdstappen); G17 PASS (monotone ruimtelijke screen); G6 UNRESOLVED (geen asymptotiek); G19 NOT_RUN/UNRESOLVED; A/B UNRESOLVED en C NOT_EVALUATED. De FULL-run gebruikte `T=0.01` in Ruban-modeltijd, geen SI-seconden.
