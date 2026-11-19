# A075-v0.2.14 — drie-rooster Gauss--Legendre Newton--Krylov

**Status:** `DEVELOPMENT_ONLY / EQUILIBRIUM_UNRESOLVED / SPECTRUM_BLOCKED`.

**Method note:** De resultaten in de bijgevoegde pilot hebben `MAX_NEWTON` na exact twee toegestane iteraties; dit is een vooraf gekozen runtime-/iteratiebudget en geen bewijs van mathematische stagnatie bij onbeperkte iteraties.

Nieuwe *zelfstandige* add-on voor A075; geen stille wijzigingen aan A007, A075-v0.2.9/v0.2.12/v0.2.13, E010, of het Framework v1.1.0.

## Wetenschappelijke taak

Dit is **geen** herberekening van het oude residu op een bevroren geometrie: op elk afzonderlijk rooster wordt het volledige `2N+2` normale-vorm + axiale-snelheidssysteem opnieuw geoptimaliseerd door een matrixvrije Newton--Krylov-zoeker. De nonlocal Biot--Savart-term in elke functie- en Jacobiaan-vector-evaluatie gebruikt vierpunts composiete Gauss--Legendre op off-grid Fourier-punten. Een mathematisch onafhankelijke implementatie met zespunts-Gauss--Legendre toetst de *uiteindelijke* vorm en fit van `U,Omega`.

Een analytische Jacobiaan-vectorafgeleide, onafhankelijk vergeleken met centrale eindige verschillen, voorkomt ruis bij kleine restfouten. De roterende normale-vlak preconditioner herparametriseert uitsluitend de Newton-correctie en verandert de fysische vergelijking niet.

## Uitgevoerde kwantitatieve pilot

Op 30 oktober 2026, per rooster twee Newton-stappen:

| N | GL4-restresidu | onafhankelijk GL6-restresidu | max edge / delta | solverstop |
|---:|---:|---:|---:|---|
| 1280 | 6.120917156e-7 | 6.120830994e-7 | 0.23008 | MAX_NEWTON |
| 1536 | 6.120407326e-7 | 6.120320555e-7 | 0.19173 | MAX_NEWTON |
| 2048 | 5.998836391e-7 | 5.998824729e-7 | 0.14380 | MAX_NEWTON |

GL4/GL6 normaalveldverschillen liggen tussen circa 8e-15 en 2e-14. De drie cores zijn geometrisch opgeloste *roosters* volgens de voorgestelde engineeringgrens. De eisen voor een gekwalificeerd evenwicht (`epsilon <= 1e-8`, Newton afgewerkt) zijn niet gehaald. Daarom zijn de G3/G4-gates **FAIL** en het spectrum **BLOCKED**. Het ontbreken van een geslaagde convergentie is geen bewijs van fysieke instabiliteit.

## Windows

Pak deze versie uit **naast** de oude, zonder bestaande mappen te overschrijven.

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install "numba>=0.61,<1"
run_all.cmd SELFTEST
run_all.cmd VERIFY
set OPENBLAS_NUM_THREADS=1
set OMP_NUM_THREADS=1
set MKL_NUM_THREADS=1
run_all.cmd REOPTIMIZE --n-levels 1280,1536,2048 --max-newton 2 --restart 20 --cycles 1 --allow-expensive --run-id LOCAL_T23_GL_REOPT_001
```

Met compiler `pdflatex` beschikbaar: `python tools/build_report.py --run-dir "A075_Hydrodynamische_Resonante_Invanging_v0.2.14-outputs\LOCAL_T23_GL_REOPT_001"`. Deze reconstructie bouwt grafieken uit echte CSV-gegevens en het wetenschappelijke, in `report/` opgeslagen LaTeX-protocol. Het originele A075 Framework v1.1.0 `FREEZE/BASIC/FULL/CERTIFY` is **niet** uitgevoerd; het protocol is nog niet formeel bevroren en er is geen native 2-of-3 backendcertificatie.

### Science stop criteria

- Bronhash / modelcoefficient mismatch => STOP.
- `max_edge/delta>0.25` op een van de drie niveaus => geen kernresolutieclaim.
- GL4 vs GL6 veldverschil > `1e-7` => STOP.
- `epsilon>1e-8` of Newton status niet `FINITE_N_GAUSS_ROOT` => `EQUILIBRIUM_UNRESOLVED`.
- Alleen indien ook axiale snelheden en geometrische vorm per niveau voldoende convergeren, gaat het spectrum van `BLOCKED` naar `ELIGIBLE_NOT_RUN`. Dit laatste beweert nog geen spectrum of fysische stabiliteit.

De outputs bevatten complete per-rooster geometrie, Newton-iteraties, de werkelijke quad-diagnostiek, een wetenschappelijk statusregister, CSV, PDF met figuren, en create-only ZIP met .sha256. Gebruik nooit de v0.2.13 report-R1 achteraf als frozen v0.2.14-protocol.
