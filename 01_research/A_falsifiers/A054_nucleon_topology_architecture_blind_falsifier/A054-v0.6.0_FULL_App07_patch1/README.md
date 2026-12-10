# A054-v0.6.0 — FULL diagnostic execution + app_07 report patch 1

This additive patch targets the controlled A054-v0.6.0 parent as retrieved from the Workbench. It does NOT replace the registered source, change the existing protocol, enable global E013 discovery, alter historical publications, or claim a new framework scientific FREEZE. The patch has its own file manifest and run freeze. All scientific status promotion and reveal/handoff remain disabled.

## Windows

Extract this folder anywhere (recommended: a separate local patch folder, NOT inside `experiment` or `a054_state`). Open a command prompt in the extracted folder.

```bat
run_full_app07.cmd --preflight-only
run_full_app07.cmd
```

Defaults: `C:\workspace\projects\SST-Workbench`; uniquely locate `A054-v0.6.0` under `01_research`; app_07 v0.2.1 under `05_apps\app_07_PDF_Diagnozer_Analyser_Visualizer\app_07-v0.2.1`. If needed:

```bat
run_full_app07.cmd --workbench "C:\workspace\projects\SST-Workbench" --instance "C:\...\A054-v0.6.0" --app07 "C:\...\app_07-v0.2.1"
```

Requires the original admitted dataset, exact original implementation and framework files, Python 3.14, installed A054 dependencies and C++/pybind11 build prerequisites (MSVC/OpenMP), and the installed app_07 dependencies plus pdflatex on PATH (or `--engine lualatex`). Does not install dependencies or alter environment globally. The native builder may create normal build artifacts in the parent native_ext folder. No automatic retries. FULL has fixed registered 128-resolution, 3 modes, 12 iterations and 20 backtracks, and 192 ringdown steps. There is **no hard wall-clock timeout** in this patch; the previous proposed 120-minute ceiling was for BASIC and is not silently imposed here. Interrupt manually if necessary; interrupted runs retain files already written but are not guaranteed a final PDF or ZIP. No automatic scheduler changes.

## Scope and gate changes

- FULL numerical profile applied to **only the five frozen ADMISSION_SMOKE carriers**. This is not a full E013 population/campaign. The binding is immutable; the additional FULL confirmation topology 6_2 is missing, so G4 is UNRESOLVED. Independent provider coverage remains missing.
- Existing scientific functions are imported from the parent, including selector, constrained objective, Hessian sweep and ringdown. The separate pipeline starts with original source integrity checks and evaluates G2 and G5 before state selection. G5 runs the native kernel against reference on every admitted source at the FULL resolution; the threshold remains 1e-10. No derivative/backend stability parity claim.
- Missing/error carriers are retained in G3 bounds. G4 requires registered confirmation topology coverage. Provider rows with incomplete carrier results do not qualify. G11 does not PASS incomplete paths. Numerical parity failure is UNRESOLVED, per F5. Missing ringdown evidence on a Hessian-qualified candidate remains unresolved.
- GPU G6 is deliberately NOT_EXECUTED: the source only checked historical framework smoke files; no A054-specific fresh GPU adapter is implemented here. No fabricated GPU result. G9 reveal and G12 handoff are NOT_EXECUTED/DEFERRED. The overall diagnostic verdict cannot promote the science.
- The original selector and its numerical limitations are preserved: the Hessian is evaluated at endpoints even if nonstationary, only qualified stationary results are used for stability; topology proxies are not knot-type proofs; the objective-consistency check is not independent derivative verification. The ringdown is reduced, dimensionless, not a 3D Euler evolution.

## Report and outputs

Fresh run directory next to parent version: `diagnostic_full_app07\A054_FULL_<UTC>_<id>\`. A framework instance lock is held during execution/reporting. The parent historical output, LATEST_RUN, PUBLICATIONS and scheduler state are untouched. The patch directly invokes documented offline app07 API 1.0.0 (`python -m app07 request ...`) and requires both `report.pdf` and `contract.pdf`, matching original JSON SHA-256, and no scientific certification by the renderer. It uses actual recorded history for plots; no invented curves. Full JSON evidence is retained in the contract appendix; numerical rows and original gate ledger remain separate.

Output includes PATCH_FREEZE.json, SOURCE_MANIFEST.json, GATE_LEDGER.json, NATIVE_PARITY.json (if executed), carrier JSONL and NPZ states, provider and classification diagnostics, backend manifest, RUN_SUMMARY.json, report_contract.json, report_request.json, report_response.json, APP07_RENDER.log, app07_report/report.pdf, app07_report/contract.pdf, editable report.tex, REPORT_VERIFICATION.json, OUTPUT_MANIFEST.json and ZIP with .sha256 sidecar. Unexecuted gates are explicit. A renderer failure yields a nonzero exit and preserves the evidence ZIP; an unexpected preflight mismatch stops before science.

`test_patch.cmd` exercises the adapter against a **synthetic** ledger with the local parent contract and app07 schema/API; if pdflatex is installed it generates two temporary PDFs and verifies the archive. This is not a science run. No Windows/native/GPU full execution has been carried out in the development container.
