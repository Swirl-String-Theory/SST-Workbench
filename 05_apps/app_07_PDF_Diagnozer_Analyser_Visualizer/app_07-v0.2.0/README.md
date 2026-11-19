# SST Workbench app_07-v0.2.0
## Diagnoser - Analyser - PDF Visualizer, independent research-report service

**Scientific status:** reporting tool verified in a test environment. This release does **NOT** execute the proposed Canonical Framework v1.2.0, and does **NOT** certify the science in source ledgers.

This is a standalone extension to v0.1.0. The complete `euler_diagnoser/` package from v0.1.0 is retained. The new `app07/` package is a domain-neutral, versioned **report contract API** suitable for a future framework handoff.

## Windows GUI

```bat
python -m pip install -r requirements.txt
run_diagnoser.cmd
```

Select `JSON contract`, `A081 result_ledger.json` or `Euler analysis_summary.json`. Pick a **new/empty** output directory. `report.pdf`, `contract.pdf`, LaTeX, images, original JSON, evidence manifests and a compact REPORT_ONLY.zip will be generated.

For the previous Euler-specific GUI and 26-page style, run:

```bat
run_euler_legacy_gui.cmd
```

The legacy Euler command line is unchanged:

```bat
python -m euler_diagnoser --source "D:\Runs\Euler3D_FreeSpace_Simulator_v0.2.5-REPORT_ONLY.zip" --out "D:\Reports\Euler3D_Legacy_Full"
```

## A081 - new report plugin (from actual existing ledger)

```bat
python -m app07 from-a081 ^
  --ledger "C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A081_Stochastic_Saturation\SST_Stochastic_Saturation_v0.2.0-outputs\<run-id>\result_ledger.json" ^
  --contract "D:\ResearchReports\A081_report_contract.json"

python -m app07 validate --contract "D:\ResearchReports\A081_report_contract.json"

python -m app07 render ^
  --contract "D:\ResearchReports\A081_report_contract.json" ^
  --out "D:\ResearchReports\A081_Report_001" ^
  --engine pdflatex
```

**What is not shown:** a Q(t) measured curve cannot be inferred from a single A081 summary ledger. It remains absent until actual time-series evidence is provided. All declared GPU/certification failures remain visible.

## Proposed future Framework 1.2.0 handoff

Read `README_FRAMEWORK_API.md`. Offline JSON request/response API:

```bat
python -m app07 request --json "D:\Runs\report_request.json" --response "D:\Runs\report_response.json"
```

The future framework can also import `from app07 import render_contract, validate_contract` directly. The actual framework does not need the report service's equations or LaTeX internals. **No HTTP server, no remote code execution, no source overwrites.**

## Required contract elements

See `app07/schemas/report_contract_v1.schema.json` (JSON Schema 2020-12):

- `contract_version=1.0.0`, `report_id`, `family`, `framework`, `research`.
- `methods` with exact LaTeX strings and status (`STANDARD`, `DEFINED`, `CANDIDATE`, `CALIBRATED`).
- `evidence` records, provenance, SHA-256, local-verified versus source-attested distinction.
- `runs` with actual backend and status (including BLOCKED and NOT_EXECUTED).
- `gates`, exact source-defined status, references to evidence and justification; every PASS requires evidence.
- `conclusion` (no implied promotion), `references`, optional measured `series`.
- `raw_source` may preserve upstream framework `science_contract.json`/`result_ledger.json` for exact PDF traceability.

**Contract printed as PDF:** the full original JSON contract is printed in a paginated `contract.pdf` and as an appendix to the complete `report.pdf`; neither is a substitute for the original `report_contract.json` or its SHA-256 in the archive.

## Compatibility and scope

- Version 0.1.0 Euler3D full diagnostic-report pipeline remains untouched in `euler_diagnoser/`, its original source and seed data. The generic Euler3D adapter consumes a v0.1.0 `analysis_summary.json`; this is *not* a replacement for the complete Euler report.
- A081 consumes the actual `result_ledger.json` schema `SST-STOCHASTIC-SATURATION-EULER-2` and does not invent or fit absent data.
- Does not inspect or decompress enormous NPZ arrays by default. The original Euler diagnoser retains its explicit `--audit-fields` mode.
- A PDF being successfully generated does not imply Framework FREEZE/CERTIFY, numerical pass, material vortex stability or SST physical support.
- Output folder must not contain prior files. Old reports are never overwritten silently.

## Verify

```bat
python -m pip install -r requirements_dev.txt
run_app07_tests.cmd
```

For complete PDFs, install TeX Live or MiKTeX with `pdflatex`, `listings`, `lmodern`, `amsmath`, `booktabs`, `longtable`, `graphicx`, `microtype`, `hyperref`. Use `--engine none` to emit LaTeX only.

## Results and naming

`<out>/report.pdf`, `<out>/contract.pdf`, `<out>/report.tex`, `<out>/contract.tex`, `<out>/report_contract.json`, `<out>/REPORT_RESULT.json`, `<out>/MANIFEST_SHA256.txt`, `<out>/figures/*.png`; beside that `<out>_REPORT_ONLY.zip` and `.sha256`.

The framework must preserve run provenance, raw metrics and private reveal data separately from the renderer. For blind/reveal studies, issue separate contracts and reports, never give the blind renderer hidden reveal keys.
