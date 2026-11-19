# SST PDF Visualizer app_07 v0.2.1 - Formal Verification extension

**Source basis:** existing `app_07-v0.2.0` from the SST-Workbench Drive snapshot, 8 November 2026.
**Installation:** additive NEW sibling version, never overwrites the v0.2.0 source.
**Scientific role:** evidence-first **REPORT ONLY**. The adapter does not execute Lean, Comparator, nanoda, Euler, GPU, or an SST falsifier.

## Installation on Windows

From this ZIP folder (not from inside the existing v0.2.0 directory):

```bat
python install_update.py
python install_update.py --apply
```

Source (default):
`C:\workspace\projects\SST-Workbench\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.0`

Destination (new):
`C:\workspace\projects\SST-Workbench\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.1`

Installer refuses modified source file hashes and existing destinations, never forces an overwrite. If a local file has advanced beyond the Drive snapshot, manually merge the updated adapter into that version instead of bypassing the guard.

## New GUI mode

`run_diagnoser.cmd` -> choose **SST Formal stage manifest (.json)** -> select the manifest JSON -> choose a *new empty* output directory -> generate.

The original Euler, A081, legacy diagnoser and JSON contract modes remain available.

## CLI: formal manifest -> immutable contract -> PDF

```bat
cd /d "C:\workspace\projects\SST-Workbench\05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.1"
python -m app07 from-formal --manifest "examples\formal_lean\SSTFormal_FV01_FV02C2_manifest.json" --contract "C:\Reports\SSTFormal_input_contract.json"
python -m app07 validate --contract "C:\Reports\SSTFormal_input_contract.json"
python -m app07 render --contract "C:\Reports\SSTFormal_input_contract.json" --out "C:\Reports\SSTFormal_FV01_FV02C2" --engine pdflatex
```

Alternatively, double-click `run_formal_report.cmd` to create a unique demonstration report under the sibling `app_07-v0.2.1-outputs` folder (outside the app source). Requires Python and LaTeX packages already needed by app_07-v0.2.0. `--engine none` generates `.tex` and contract without needing pdflatex.

## Inputs included in the report

- Distinct FV01, FV02-A, FV02-B, FV02-C1, FV02-C2 identifiers, versions, local branches and commits.
- Lean toolchain `leanprover/lean4:v4.34.0-rc2`, exact build-script names and source file paths.
- Each proof target, axiom audit, assumptions, goals, local repair notes and result summaries.
- Exact manifest SHA-256, local source/log/validation-file hashes **when accessible**, and missing-evidence indicators.
- The original, unmodified input manifest and the generated report contract (complete JSON) are embedded as audit material.

**Important:** `PASS_LOCAL_LEAN_USER_REPORTED` is displayed as a source-reported local Lean PASS, *not* a fresh independent kernel run. Git SHA checks verify code-object identity, not the validity of an execution log. If source files are missing or the Git branch isn't locally accessible, the report keeps their verification as missing/unverified.

The adapter also flags the known stale metadata error `independent_assistant_execution: true` if found in an attached old FV02-B validation JSON; the corrected local file should say `false`. This **does not** silently rewrite user evidence.

## Outputs

- `report.pdf`: full scientific narrative, declared inputs, theorem inventory, results, gate chart, limitations, references and full contract appendix.
- `contract.pdf`: original complete machine-readable contract as printable appendix.
- `report.tex`, `contract.tex`, `report_contract.json`, `REPORT_RESULT.json`, `MANIFEST_SHA256.txt`, `figures/`, `*_REPORT_ONLY.zip` and `*.sha256`.

All report outputs require a new/empty directory. A successful PDF is **not** a physical SST certification.

## Stage scope and missing elements

SST-FV02 is *formally closed under a globally continuous, strictly positive passive clock-rate*. This does not prove a universal field foliation or a physically constitutive clock law. Remaining: locally varying clocks, almost-everywhere positive L1 generalization, active pressure-Hessian/Euler feedback, finite-core Ruban stability and independent numerical validation.

## Tests

```bat
python -m unittest discover -s tests -p test_formal_lean_report_v021.py -v
```

The included tests cover schema round-trip, no false certification, missing evidence, forbidden axioms and missing `sorryAx` audit, and `.tex`/archive output generation.
