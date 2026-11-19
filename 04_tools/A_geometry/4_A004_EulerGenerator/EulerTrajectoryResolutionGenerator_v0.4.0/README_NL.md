# Euler Trajectory Resolution Generator v0.4.0 — Canonical Framework v1.1.2 reports

**Status: DEVELOPMENT / retrospective scientific diagnostic.** Source from v0.3.0, with unchanged A075/A077 numerical kernels; embedded Framework 1.1.2 is the exact canonical-frozen 163-file source. Its external canonical freeze attestation is preserved. The internal Framework `RELEASE_INFO.json` is deliberately unchanged and retains historic RC2 labels; the external freeze attestation governs the source status.

## Rapporten

`python -m resolver.framework_report --archive "C:\...\EulerTrajectoryResolutionGenerator_v0.3.0-outputs.zip" --output-dir "reports"` creates a scientific LaTeX/PDF campaign audit of existing historical outputs. It **does not** retroactively turn earlier runs into v1.1.2 Framework FREEZE/CERTIFY runs. When LaTeX is available use pdfLaTeX; otherwise a clearly labeled ReportLab fallback PDF can be produced (`--allow-reportlab`).

New GPU runs via `python -m resolver.gpu_run ... --execute` now generate a per-run PDF before writing the signed output ZIP; it is labelled a diagnostic report and cites the canonical scientific report format. The computational precision remains **FP32/complex64 for Euler/FFT**, with optional DD32 only for tracer coordinate accumulation. No automatic FP32 to DD32 promotion.

## First check

```
python framework_preflight.py
python -m pytest -q tests
python -m resolver.framework_report --archive "C:\...\EulerTrajectoryResolutionGenerator_v0.3.0-outputs.zip" --output-dir reports
```

For a fresh GPU run use the existing `run_gpu_studies.cmd` or `python -m resolver.gpu_run` CLI described in the v0.3.0 README; supply `--device xpu --execute`. Do not replace the installed XPU-enabled torch with a CPU wheel.

## Evidence ceilings

- The 1.1.2 canonical status is about **framework source/technical integration**, not Euler validation.
- A single Intel XPU Euler solver is **one scientific implementation**, even if oneAPI SYCL Biot--Savart DD32 succeeds elsewhere.
- The report is an audit of verified generated evidence, not a new blinded trial. Its status may not exceed `GPU_FP32_SCREENING_ONLY`.
- A075/A077 frozen versions remain unchanged, including original runs and their native source hashes.
- For physical certification still needed: matched-grid independent FP64 Euler parity, finite-width spatial/temporal/core/box convergence, material-tube and circulation diagnostics, longer perturbation studies.

## New reports

Reports include methods and equations, assumptions, five campaign axes, source and output hashes, GPU execution semantics, tracer-convergence figures, failure/uncertainty gates, limitations and bibliographic `\bibitem` entries. `report/FALSIFIER_REPORT.tex` retains the frozen Canonical Framework section marker contract, and auto results go to `AUTO_RESULTS.tex` without rewriting the report source.

### Rapport voor iedere provider

```bat
python -m resolver.framework_report --archive "C:\data\EulerTrajectoryResolutionGenerator_v0.3.0-outputs.zip" --provider a075 --output-dir reports\a075
python -m resolver.framework_report --archive "C:\data\EulerTrajectoryResolutionGenerator_v0.3.0-outputs.zip" --provider a077 --output-dir reports\a077
```

Bij een verse GPU-run staat de PDF automatisch in `...-outputs/<run-id>/report/`. De bronprovider moet overeenkomen met exact gepinde bestanden. `run_gpu.cmd` is nu beschikbaar. De afgeleide PDF en de auto-resultaten worden meegehasht in `OUTPUT_MANIFEST.json` en in het per-run ZIP-archief bewaard. De LaTeX-bron is gecontroleerd op de 16 verplichte Framework-v1.1.2-rapportsecties.

### Exacte regressies en resultatenstatus

- Tooltests: `python -m pytest -q tests`.
- Ingebouwde Frameworktests: `cd _sst_runtime && python -m pytest -q tests`; voorkom het starten vanuit de bovenliggende map zonder packagepad.
- De Windows Intel Arc-runs in de meegeleverde voorbeeldrapporten zijn **bestaande v0.3.0-archieven** en zijn door v0.4.0 uitsluitend gehasht en gerapporteerd, niet herberekend.
- Een nieuwe XPU-run genereert automatisch een getekend PDF-rapport als \`report/EulerTrajectoryResolutionGenerator_v0.4.0_ALL_FALSIFIER_REPORT.pdf\`.
- Officiële Framework-BASIC/FULL/CERTIFY met twee onafhankelijke Euler-wetenschapsbackends is hier niet uitgevoerd.
