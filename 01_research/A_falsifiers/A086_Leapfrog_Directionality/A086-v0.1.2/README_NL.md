# A086-v0.1.2 — Euler Leapfrogging Directionality (ontwikkel-falsifier)

**Status: EXPLORATORY_NOT_CERTIFIED.** `A086` is a **voorlopige familie-ID**; controleer de lokale `family_hierarchy.json` en `catalog_index.json` op collisions vóór registratie. Er is niets geïnstalleerd of gewijzigd in de bestaande Framework-, Euler-, A075-, A077- of A080-code.

## Vraag

Bestaat in een incompressibele, inviscide, externe-krachtvrije Euler-vloeistof een **robuuste oriëntatie-afhankelijke materiaaltransmissie** bij onderling geïnduceerde vortexbuizen, en blijft dat verschil bestaan onder numerieke convergentie, tegengestelde twist, spiegeling en exacte tijdomkering?

Dit is **niet** hetzelfde als een passieve Tesla-klep: die werkt met kanaalwanden en (uiteindelijk) dissipatie. De Eulervergelijking is tijdomkeerbaar. Richtingsselectieve verstrooiing bij gegeven chirale beginvoorwaarden kan mogelijk zijn; een thermodynamische diode is niet afgeleid.

## Testmatrix (24 runs per backend)

| Familie | Invoerveld | Twist `n` | Cases |
|---|---|---:|---|
| unknot_n0 | twee coaxiale 0_1-vortexringen | 0 | A,B,C,D |
| unknot_n+1 | idem, azimutale kernvorticiteit | +1 | A,B,C,D |
| unknot_n-1 | idem | −1 | A,B,C,D |
| trefoil_n-3 | twee 3_1-buizen | −3 | A,B,C,D |
| trefoil_n0 | idem | 0 | A,B,C,D |
| trefoil_n+3 | idem | +3 | A,B,C,D |

A: probe met positieve circulatie vanuit z<0 naar een achtergrondvortex. B: probe met negatieve circulatie vanuit z>0; **de achtergrondcirculatie blijft positief**. Dit is een actieve richtingvergelijking, geen geometrisch identieke passieve omkering. De vergelijking wordt door G6 geblokkeerd indien energie, impuls of invarianten niet vergelijkbaar zijn. C: volledige polaire z-spiegeling van A, `u_C(Mx)=M u_A(x)`. D: na A op tijdstip T wordt het **volledige eindveld** `-u_A(T)` geïnitialiseerd met dezelfde materiële tracers als op T. Het omgekeerde resultaat moet `-u_A(0)` en de oorspronkelijke tracerposities benaderen.

`n` betekent **opgelegde azimutale kernvorticiteit** (pitchparameter), niet bewezen knoopframing, integer winding of heliciteitskwantum. Een decoratieve ribbon-twist zonder gewijzigde vorticiteit voldoet niet aan deze test.

### Werkelijk gebruikte gegevens

- **CPU-route:** eigen onafhankelijke Python/NumPy FP64 Fourier-Galerkin Euler (2/3 anti-aliasing, Leray-projectie). Bij een volledig geverifieerde externe generator wordt zijn exacte `resolver.run.rk4_shared` van **Euler Trajectory Resolution Generator v0.4.0** geladen; dit integreert zowel 3D-veld als tracers op hetzelfde RK4-stadium. De standaardgenerator heeft géén bestaande A086-provider: dit is een nieuwe expliciete adapter.
- **GPU-route:** nieuw, traceerbaar afgeleid van de bestaande **A080 native C++/SYCL/DD32** GPU-resident 3D Fourier-Eulerkernel (Intel Arc A770). DD32 betekent twee FP32-componenten (`hi+lo`), geen IEEE FP64. De GPU berekent 3D veldevolutie van A/B/C/D met DD32; **traceradvektie op de GPU is nog niet geïmplementeerd**. De GPU-run levert dus nog geen onafhankelijke DD32-materiaaltransmissiemeting.
- **Trefoil-input:** de pilot gebruikt expliciet een analytische T(2,−3)-placeholder met R=1 en minor=0.154. Voor de wetenschappelijke trefoilserie is een **echte Ruban-centerline** `--seed-xyz` verplicht. Een STL-oppervlak is geen georiënteerde centerline. Winding van de geprojecteerde Euler-vorticiteitsveldlijnen wordt niet aangenomen.
- **Units:** `R0=1`, `Gamma0=1`, `rho0=1`; dus `U0=Gamma0/R0`, `t0=R0^2/Gamma0`. Dit is een dimensieloze falsifier; geen afleiding van \(\rho_{\!f}\) of andere SST-constanten.

## Windows / oneAPI

### A. CPU-demonstratie, niet gecertificeerd

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A086_Leapfrog_Directionality\A086-v0.1.2
python -m pip install -r requirements.txt
run_pilot.cmd
```

De pilot gebruikt een **te grof rooster** om fysische conclusies te trekken. Meer families in de pilot:

```bat
python main.py --pilot --family all --grid 16 --core 0.38 --time 0.012 --dt 0.004 --lane cpu
```

### B. Gekwalificeerde bronintegratie en echte DD32-sweep

Stel in dezelfde shell exact de lokale canonieke paden in, bijvoorbeeld:

```bat
set "SST_EULER_GENERATOR=C:\PAD\NAAR\EulerTrajectoryResolutionGenerator_v0.4.0"
set "SST_FRAMEWORK_ROOT=C:\workspace\projects\SST-Workbench\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
set "SST_RUBAN_TREFOIL_XYZ=C:\PAD\NAAR\Ruban_T23_centerline.xyz"
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
build_dd32.cmd
run_all.cmd
```

Gebruik hier **echte paden**, geen placeholders. De Framework-check verifieert 163/163 bronbestanden. Hij accepteert zowel een directe RC2-bronmap met `PACKAGE_MANIFEST.json` en `sst_falsifier/` als een ingepakte `_sst_runtime/`-indeling. De externe `FRAMEWORK_CANONICAL_FREEZE.json` v1.1.2 is gepind in `contracts/`, en het volledige bronmanifest moet byte-identiek zijn; een oude `RELEASE_INFO.json`-status `RC2` is geen reden om een correcte canonieke attestatie af te keuren. De verifier wijzigt de Framework-bron niet. De Euler-check verifieert 208+ manifestpaden en de gepinde v0.4.0 `resolver/run.py`.

De standaard `run_all.cmd` probeert N=128. Om meteen N=256 te proberen zonder kunstmatige geheugenlimiet:

```bat
python main.py --lane both --family all --grid 256 --box 7 --core 0.22 --time 0.035 --dt 0.001 --execute
```

Een out-of-memory of runtimefout wordt als werkelijk mislukte uitvoering gerapporteerd, nooit op voorhand als fysische FAIL. De native build of wetenschappelijke berekening is **niet op deze machine uitgevoerd**. Bij systeemproblemen: `native/<family>/<case>/worker.log` controleren.

**Let op:** een eventuele A080 oude executable accepteert niet `--output-final-real`; `build_dd32.cmd` moet de **nieuwe A086-afgeleide** bron compileren, niet een oude `.exe` hernoemen.

### C. Convergentiecampagne

Pas na G0–G4: minimaal N=64/128/256 met `core/dx>=4`, ten minste 2 tijdstappen, 2 cores, 2 boxlengten en een tweede Ruban-knoopbron. Gebruik dezelfde fysische observatietijd en geometrische parameters. De kleinste box moet periodieke spiegelbeelden vermijden. G5 vereist **daadwerkelijke passage van materiaalmarkers** over het middenvlak. Een nulpassage is `UNRESOLVED`, niet een nul-diodiciteit-falsificatie.

## Resultaten en autoriteitsgrenzen

Iedere uitvoering maakt een nieuwe tijdgestempelde outputmap + `.zip` + `.sha256`, met `SOURCES.json`, `RUN_CONFIG.json`, `GATE_LEDGER.json`, per familie `CPU_RESULTS.json`, optioneel `GPU_RESULTS.json`, `GEOMETRY_QUALITY.json`, workerlogs en een `OUTPUT_MANIFEST.json`. Geen niet-uitgevoerde backend krijgt PASS.

Een compatibiliteitscheck is niet gelijk aan een volledige Framework FULL/CERTIFY. Het programma *wijzigt de frozen software nooit* en heeft momenteel géén Framework-production-certificering of onafhankelijke fysische validatie.

## Falsifieerbaar resultaat

De sterkere claim van een passieve geometrische diode vereist **vergelijkbare invariante begincondities**, zonder een externe pomp of niet-omgekeerde achtergrond, met statistisch verschillende convergente `T+` en `T-` én aantoonbaar correcte spiegel- en tijdomkeerbaarheid. Als alleen de actieve A/B-circulatiewissel een verschil laat zien, is dat **geen passieve diodewerking**. Als de negatieve en positieve twist verschillende convergente verstrooiingskansen produceren, wijst dat hoogstens op kernchirale afhankelijkheid van de verstrooiing.

### Minimale SI-conversie

Geef eerst onafhankelijk gemeten `R0` [m] en `Gamma0` [m²/s]. Dan zijn `u = u* Gamma0/R0` [m/s], `t = t* R0²/Gamma0` [s]. De SST-waarden `r_c` en `Gamma0=2π r_c v_swirl` worden **niet zonder extra hypothese** met de ringstraal en ringcirculatie geïdentificeerd.

## Referenties

```latex
\begin{thebibliography}{9}
\bibitem{Nguyen2021Tesla} Q. M. Nguyen, J. Abouezzi, and L. Ristroph (2021),
``Early turbulence and pulsatile flows enhance diodicity of Tesla's macrofluidic valve,''
\emph{Nature Communications} \textbf{12}, 2884,
doi:10.1038/s41467-021-23009-y.
\bibitem{Saffman1992} P. G. Saffman (1992), \emph{Vortex Dynamics},
Cambridge University Press, doi:10.1017/CBO9780511624063.
\bibitem{ArnoldKhesin1998} V. I. Arnold and B. A. Khesin (1998),
\emph{Topological Methods in Hydrodynamics}, Springer,
doi:10.1007/b97593.
\end{thebibliography}
```

### Losse preflight (geen Euler-run)

```bat
preflight.cmd
```

Controleert alle canonieke bronhashes en voert de Intel SYCL-`--probe` uit, maar **geen wetenschappelijke kernel**. Een probe-PASS is alleen een apparaatdiagnose. `--preflight-only` mag zonder `--seed-xyz` worden gebruikt.

## v0.1.1 — Flat-framework source-gate reparatie (historiek) (2026-11-17)

De vorige versie verwachtte ten onrechte alleen `Framework/_sst_runtime/PACKAGE_MANIFEST.json` met een aangrenzende attestation. In de bestaande `SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV` liggen `PACKAGE_MANIFEST.json` en `sst_falsifier/` direct onder de hoofdmap. De officiële v1.1.2 freeze-attestatie voor dezelfde 163 ongewijzigde RC2-bestanden staat nu als SHA-gepinde, los opgeslagen controlebron in `contracts/FRAMEWORK_CANONICAL_FREEZE.json`.

De bronverificatie geeft alleen `VERIFIED_SOURCE` als **alle 163** bestandsbytes en het manifest overeenkomen met de canonieke attestation. Dit betekent nog steeds geen Framework FULL/CERTIFY en geen wetenschappelijk Euler PASS.

### Aanbevolen kleine hardwarestart

```bat
set "SST_FRAMEWORK_ROOT=C:\workspace\projects\SST-Workbench\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
preflight.cmd
python main.py --family unknot_n0 --lane both --grid 128 --box 7 --core 0.22 --time 0.035 --dt 0.001 --execute
```

De volledige `run_all.cmd` vereist daarna `SST_RUBAN_TREFOIL_XYZ` voor de echte trefoil-tests. Zelfs bij succesvolle GPU-runs is native GPU-markeradvektie nog **NOT_IMPLEMENTED**.

### Fasegewijze validatie (v0.1.2)

De drie Windows-runners gebruiken dezelfde N=128, box=7, core=0.22 en twee backendlanes; zij veranderen geen canonieke software.

```bat
run_stage_1_unknot.cmd
run_stage_2_twists.cmd
run_stage_3_rubans.cmd
```

Start **eerst** met stage 1. Stage 3 eist een expliciete echte Ruban-centerline (`SST_RUBAN_TREFOIL_XYZ`); er is geen automatische analytische fallback. Elk familietraject krijgt zijn eigen timestamped ZIP.


## v0.1.2 — Windows en Generator RK4 interface (2026-11-17)

Windows-test `test_source_mutation_fail_closed` vergeleek het POSIX-pad
`sst_falsifier/demo_000.py` met de platform-native Windows-lijst
`sst_falsifier\demo_000.py`. De fail-closed source-check werkte; alleen het
assert-bericht faalde. Vanaf v0.1.2 rapporteert `failed` altijd POSIX-paden.

Het echte runblok zat in een ontbrekende API-adapter: de geverifieerde
`resolver.run.rk4_shared` van Euler Generator v0.4.0 verwacht `proj(uh)`,
terwijl de zelfstandige A086 `Euler`-klasse `project(uh)` biedt.
`GeneratorRK4Adapter` mappt `proj` naar `project`, en `rhs`/`interp`
naar hun bestaande A086-methoden. De oorspronkelijke Generator v0.4.0,
Framework 1.1.2 en A086 numerical Euler/DDS32 kernel worden niet veranderd.

De test-suite bevat nu 13 tests; met een geverifieerde lokale Generator in
`SST_EULER_GENERATOR` wordt bovendien de **echte** v0.4.0
`rk4_shared` eenstapspariteit automatisch getest. Zonder deze lokale bron
wordt alleen die externe test als `skipped` gemeld, geen PASS.

Aanbevolen volgorde:

```bat
test.cmd
build_dd32.cmd
preflight.cmd
run_stage_1_unknot.cmd
```

Daarna pas `run_stage_2_twists.cmd` en, met echte Ruban-XYZ-seed,
`run_stage_3_rubans.cmd`. Dit is uitsluitend een software-integratiereparatie;
geen DD32-hardware-run of fysische Euler-claim is op voorhand PASS.

### Snelle geverifieerde CPU-smoke vóór een grote GPU-sweep

```bat
run_verified_smoke.cmd
```

Deze runner vereist **beide** geverifieerde externe bronnen en gebruikt de echte
`resolver.run.rk4_shared`, maar rekent bewust slechts een onverifieerbaar
klein N=16-voorbeeld uit. Dit is een integratiestest, geen N=16-physics PASS.
De v0.1.2-CPU-pilot is lokaal zonder Intel Arc uitgevoerd.
