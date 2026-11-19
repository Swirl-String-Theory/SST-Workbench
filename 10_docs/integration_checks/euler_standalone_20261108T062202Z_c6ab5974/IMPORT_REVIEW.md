# Veilige integratiecontrole — Euler Free-Space standalone release
Datum controle: 8 november 2026. Besluit: **NO-GO voor geregistreerde import**.
Scope: bron-, metadata- en behoudsaudit. Geen solvercampagne, GPU-run, import of statuspromotie.

## Bron en kandidaatfamilie
De opgegeven Drive-instructie is als oorspronkelijke bytes opgehaald. File-ID:
1C535EzObRas4ghKXiSpkxkJ-TYlqLtLP. Modified: 2026-11-07T07:23:59.766Z.
1321 bytes; SHA-256: 11822e7ee4309be75376b9608f6be8b31e880f78cf8b9fc77939935de04bfa4d.
Alle zes lokale WORKBENCH_INSTALL.md-bestanden zijn byte-identiek aan deze bron.
De bron is user-authorized; onafhankelijke uitgeversauthenticatie wordt niet geclaimd.

Beste inhoudelijke aansluiting: **05_apps/05_006_VortexSim_ArcA770**.
Hier staan al de twee oudere VortexSim-varianten en zes Euler Free-Space-releases v0.2.0–v0.2.5.
Dit is de bestaande applicatielijn voor deze solver. VortexLab (A003) is een
aparte, onversioned visualisatie-app; dashboard, coil GUI en Math Lab passen minder goed.
De bestaande mapnaam 05_006 vormt geen bewijs voor catalogus-ID A006.

De actuele catalogus én hierarchy registreren onder 05_apps alleen A001–A004.
De kandidaatfamilie heeft geen FAMILY.yaml en geen canonieke catalogusregistratie.
Het aanwezige v0.2.5/project.json heeft catalog_id=null en
catalog_status=UNRESOLVED_PENDING_CURRENT_INDEX. De identiteit is dus niet opgelost
door de bestanden eenvoudig onder 05_apps te plaatsen. Geen nieuw ID toegewezen.

## Werkelijk geverifieerd
- Releasebronmanifesten: v0.2.0 26/26, v0.2.1 31/31, v0.2.2 45/45 en v0.2.5 59/59 PASS.
- v0.2.3: 3/49 afwijkend: free_euler/gui_repair.py, gui_runtime.py, gui_vulkan.py.
- v0.2.4: 4/55 afwijkend: free_euler/gui_repair.py, gui_run_presets.py,
  gui_runtime.py, gui_vulkan.py.
- Verwachte en gemeten hashes staan per bestand in AUDIT.json. Dit zijn geconstateerde
  verschillen; hun oorzaak is niet vastgesteld. Historische manifesten zijn niet aangepast.
- Oorspronkelijk verify_source.py van ETG v0.4.0: exit 0, 208 bronbestanden PASS.
- Oorspronkelijk framework_preflight.py: exit 0, Canonical v1.1.2 CANONICAL_FROZEN,
  163 bestanden geverifieerd, rapportcontract COMPLETE_16_SECTIONS.
- DD32 scalaire referentie: optelfout 2.220446049250313e-16, vermenigvuldigfout
  6.938893903907228e-17. Dit is technische referentievalidatie.
- Framework CERTIFY: NOT_EXECUTED. Euler GPU DD32: NOT_IMPLEMENTED volgens preflight.
- Geen nieuwe Python FP64-solver-, Intel Arc-, CUDA- of convergentierun uitgevoerd.

## Historische v0.1.0 en behoud
Van beide bestaande legacy-mappen en de bestaande Blind-VortexSim-ZIP zijn
34 bestanden met pad, omvang en SHA-256 vastgelegd in PRESERVATION_BASELINE.json.
De ZIP is uitsluitend via directorymetadata bekeken; blind/reveal-targetinhoud is niet gelezen.
Deze bestanden worden na de audit opnieuw gehasht.

De oorspronkelijke **05_006_Euler3D_Patch_v0.1.0.zip** is niet gevonden binnen
de kandidaatfamilie; een aanvullende bestandsnaamzoekactie in de repository vond hem evenmin.
docs/SOURCE_CANON_SHA256.txt noemt als verwachte hash:
c9799eae95ed32941a02e209f821ef64506ba722b3e52460b4c767ebc83795ed.
Die vermelding alleen bewijst niet dat de oorspronkelijke ZIP nog aanwezig is.
Daarom blijft v0.1.0-authenticiteit/behoud UNVERIFIED_ORIGINAL_ARCHIVE_NOT_LOCATED.
De huidige legacy-baseline bewijst uitsluitend behoud tijdens deze audit.
Volgende actie: de originele ZIP en eventuele andere v0.1.0-varianten lokaliseren
in een bestaande lokale bron of Drive, bytes vastleggen en de historische hash vergelijken.
Geen regeneratie of vervanging vanuit nieuwere code.

## Ontbrekende metadata en bewijsstukken
1. Vertrouwde koppeling van deze legacy-familie aan een catalogus-ID in domein 05_apps,
   of een expliciet gereviewd registratiebesluit als zo'n koppeling werkelijk ontbreekt.
   Geen afleiding uit 05_006, geen overname van een ID uit een ander domein.
2. FAMILY.yaml met echte identiteit, domain, slug, name, kind=app, status,
   versions/directory-mapping, legacy- en variantrelaties, output_prefix en gate-scope.
   Latest pas vaststellen na controle; geen automatische productie-/wetenschapsselectie.
3. Consistente version/project-metadata met dezelfde familie-identiteit, releaseversie,
   ontwikkelstatus, precieze providerbindingen, bronmanifesten en backendbewijs.
   project.json noemt 61 tests; VALIDATION_v0.2.5.md noemt 62. Een vers, versiegebonden
   testreceipt is nodig om dit verschil te reconciliëren.
4. Een expliciete intake-/bindingsdescriptor met Drive-ID/revisie indien beschikbaar,
   originele bytes/omvang/hashes, bronversie, manifestresultaten en herkomstlimieten.
5. Oorspronkelijke v0.1.0-archieven; verklaarde herkomst van de v0.2.3/v0.2.4-afwijkingen.
6. Onafhankelijke runtime- en backendreceipts, configs, seeds, velden en diagnostiek.
   Een REPORT_ONLY.zip bevat geen volledige velden en volstaat niet voor veldpariteit.

## Exacte providerbinding
Voor deze release zijn ETG v0.4.0 en Canonical Framework v1.1.2 vereist.
Dit is een andere dependency dan het Framework v1.0.10 van de migratiepilot.

Beide omgevingsvariabelen wijzen voor de bestaande adapter naar:
C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0

- SST_EULER_GENERATOR = deze hoofdmap.
- SST_CANONICAL_FRAMEWORK = dezelfde hoofdmap, met de freeze-attestatie en scripts.
- De werkelijke bevroren runtime staat daaronder in _sst_runtime.
  provider_bridge.py verwerpt een andere hoofdmap.
- SOURCE_FILE_MANIFEST.json, FRAMEWORK_CANONICAL_FREEZE.json,
  _sst_runtime/PACKAGE_MANIFEST.json, oorspronkelijke scripts en runtimebestanden
  moeten als complete binding met hashes worden vastgelegd.
- Voor live A075-adaptergebruik zijn A075_ROOT, exacte v0.2.9-bronpins en seedhash nodig.
  Deze audit heeft geen live A075 Adapter aangemaakt.

De huidige P1C-archiefadapter vereist werkelijk torch_xpu FP32-bewijs voor
A075/Ruban. Hij accepteert geen CUDA-receipt als alternatief. Een CUDA-route
vraagt een afzonderlijk gereviewde, versiegebonden adaptercorrectie.
Periodieke Generator-trajectpariteit bewijst geen free-space PDE- of volledige
snelheid/vorticiteit-veldpariteit. Generic preflight blijft bewust PREFLIGHT_BLOCKED
tot passend runtimebewijs beschikbaar is; verander dat niet om een gate te laten slagen.

## Concrete importvolgorde en stopcriteria
1. **Intake bevriezen.** Selecteer het exacte releasepakket en versie, download alleen
   naar een unieke staging-map, pin Drive-identiteit, bytes, omvang en SHA-256.
   Controleer ZIP-CRC, dubbele/onveilige paden en elk bronmanifest.
   STOP bij ontbrekende bytes, onverwachte bestanden of een onverklaarde hashafwijking.
2. **Historie beschermen.** Hash alle bestaande versies/resultaten en alle v0.1.0-pakketten.
   Lokaliseer het originele v0.1.0-archief. Bewaar afwijkende v0.2.3/v0.2.4-bytes.
   STOP met geregistreerde familie-import zolang originele identiteit of
   historische afwijkingen niet verklaard zijn. Geen manifestcorrectie als workaround.
3. **Familie resolven.** Vergelijk de actuele twee indices met de legacy-lijn en
   FAMILY.yaml-conventies. Laat de ontbrekende identiteit expliciet vaststellen.
   STOP bij afwezige/ambigue identiteit of ID-conflict; wijs niet zelf een ID toe.
4. **Metadata in staging opstellen.** Maak gereviewde FAMILY- en project-/bindingsmetadata
   volgens de actuele schemas. V0.2.5 staat al lokaal: identieke intake is alleen
   verificatie; een afwijkende doelmap blokkeert overschrijven. Metadata- of codecorrecties
   moeten via een nieuwe gereviewde versie of externe importdescriptor, niet door een
   bevroren voorganger te wijzigen.
5. **Providerbronnen kwalificeren.** Gebruik de exacte hoofdmap hierboven en voer
   verify_source.py en framework_preflight.py met vastgelegde interpreter uit.
   Leg daarna het echte geëxporteerde API-contract en eventueel A075-adapterreceipt vast.
   STOP bij bron-/versie-/API-/seedmismatch, ontbrekende dependency of verkeerde importroot.
6. **Software en Python FP64 afzonderlijk valideren.** Eerst gerichte regressietests
   met nieuw receipt, dan een vooraf begrensde ring- en Ruban-smoke met expliciete
   N, dt, eindtijd, core, box, seed, precisie en max_steps. Alleen unieke output-runmappen.
   STOP bij NaN/Inf, voortijdige stop, onjuiste eindtijd, schemafout of numerieke failure.
7. **GPU afzonderlijk valideren.** Intel Arc XPU en/of NVIDIA CUDA met eigen echte
   device-, driver-, backend- en precisiebewijs, onafhankelijk van Python FP64.
   Vergelijk dezelfde invoer, eindtijd en volledige velden volgens geregistreerde
   toleranties; behoud failures. STOP bij CPU-fallback, ontbrekende GPU-uitvoering,
   onequivalente modellen/invoer of onvoldoende parity-bewijs.
8. **Numeriek en wetenschappelijk scheiden.** Ruimtelijke, temporele, core- en
   boxgrootteconvergentie als aparte trajecten met geregistreerde criteria.
   Ring- en Ruban-fysica blijven UNRESOLVED en NOT_CERTIFIED tot passende
   wetenschappelijke beoordeling. Geen automatische promotie bij technische PASS.
9. **Verpakken en registratie reviewen.** Maak rungebonden PDF, volledige output-ZIP,
   SHA-256 en losse gate-ledger; controleer inhoud, hashes en reproduceerbaarheid.
   Gebruik build_catalog_index.py en build_family_hierarchy.py eerst naar gereviewde
   tijdelijke resultaten; de catalogusbuilder schrijft standaard live en mag niet
   blind gestart worden. Vergelijk bestaande registraties en reconciliation-velden.
   Publiceer alleen een vrije nieuwe bestemming na alle betreffende importgates.
   STOP bij wijziging van historische bytes, andere families, actieve selecties
   of gepinde contracten. De huidige opdracht verleent alleen toestemming voor deze audit.

## Audituitvoer
AUDIT.json bevat machineleesbare resultaten en alle manifestafwijkingen.
INPUT_HASHES.json bevat de gecontroleerde bron-/metadatahashes.
PRESERVATION_BASELINE.json bevat de 34 legacy-bestanden.
FINAL_CHECKS.json legt de laatste behouds- en uitvoercontrole vast.
audit_sources.py is de uitgevoerde controle; hij ondersteunt beide aangetroffen
release-manifestvormen. Zijn bestanden zijn create-only; hergebruik vereist
een nieuwe auditmap. De JSON-beslissing is bepalend, niet een procesexitcode alleen.

