# Khovanov Topological Information Retention v0.1.0

**DEVELOPMENT — PUBLIC CONTROLS — NO PHYSICAL CERTIFICATION**

New additive SST-Workbench falsifier candidate. The family ID is `PENDING_KHRET`: the Drive snapshot ended at A086, but later A087 work is known; no new A-number is reserved or catalog changed here. Put this folder under `01_research/A_falsifiers/<approved-family>/`. The package does not modify installed frameworks, historical solvers, seeds, app_07, or any repository. All paths may be overridden.

## Windows quick start

From the extracted folder in your existing Euler/oneAPI environment:

```bat
run_smoke.cmd
run.cmd
```

`run_smoke.cmd` runs exact algebraic tests and exports a diagnostic result/contract without external components. `run.cmd` launches a *small fresh* paired ETG pilot, not a production campaign. It calls the verified canonical Framework v1.1.2 source preflight, actual ETG v0.4.0 CPU and XPU processes, Kh analysis, actual Framework GateLedger API, and app_07-v0.2.1 offline request API. It expects Python/NumPy, the existing solver dependencies, the appropriate XPU-enabled torch, and pdfLaTeX. No pip installs or GPU fallback occur. For machines with separate environments:

```bat
run.cmd --cpu-python "C:\path\cpu\python.exe" --gpu-python "C:\path\xpu\python.exe" --report-python "C:\path\report\python.exe"
```

If the A075 source search finds zero or multiple exact hash matches, pass `--source "C:\path\to\pinned\A075\version"`. Never use an arbitrary replacement seed. Other options: `--workbench`, `--etg`, `--visualizer`, `--catalog-id`, `--no-pdf`. `SST_WORKBENCH_ROOT` overrides the default `C:\workspace\projects\SST-Workbench`; `SST_PYTHON` overrides the launcher Python. The launcher needs Python with NumPy. Use `run.cmd --help` for options.

Use existing ETG run directories without rerunning:

```bat
run_import.cmd --source "C:\path\A075" --cpu-run "C:\path\cpu-run" --xpu-run "C:\path\xpu-run"
```

To exercise only canonical framework preflight and PDF rendering of the algebraic controls, use `run_import.cmd` without trajectories. For standalone contract rendering, cd to the installed app_07-v0.2.1 and execute `python -m app07 validate --contract "...\report_contract.json"`, then `python -m app07 render --contract "...\report_contract.json" --out "...\new-empty-dir" --engine pdflatex`.

Exit codes: `0` is reserved for a future qualified scientific run; `2` means technical error, inadmissible import, failed public control or incomplete requested launch; `3` means diagnostic outputs written but physical qualification incomplete. A clean v0.1.0 smoke exits **3 by design**.

## Fixed pilot parameters

A075 isolated Ruban (no analytic replacement), grid 48, final solver time 0.02, step 0.002, 64 ordered tracers, one trial, seed 77075, no perturbation, core width 0.42, core factor 1, box length 10, CFL cap 0.16. Same launch values for CPU and XPU. The existing CPU entry point `resolver.run` emits a legacy v0.2.0 schema even inside the v0.4.0 distribution; this is recorded, not relabeled. XPU `resolver.gpu_run` executes FP32/complex64 Euler FFT, with DD32 compensated tracer addition. Intel XPU only in this ETG release; CUDA blocked. No actual full-field DD32 Euler solver is supplied. No SI electron-scale fitting; all ETG quantities in solver units unless source provides declared scales.

## Outputs

`<version>-outputs/KHRET_<UTC>/results.json`, `report_contract.json`, `OUTPUT_MANIFEST.json`, and run ZIP + `.sha256`. Workbench runs additionally have a unique `<version>-workbench-runs/<UTC>/` session with actual ETG logs, framework source-preflight evidence, native `FRAMEWORK_DIAGNOSTIC_GATE_LEDGER.json`, app_07 request/response, `report.pdf`, `contract.pdf`, `REPORT_RESULT.json`, and `SESSION_MANIFEST.json` on completion. Missing/unavailable stages produce a blocker JSON or lane status, not invented PDF or PASS. Core package and original upstream sources stay unchanged.

## Evidence ceiling

This version uses the canonical Framework gate API and ETG's canonical snapshot verifier as an **external-tool diagnostic**, NOT an officially generated and frozen framework instance. No `run_all.cmd FREEZE/FULL/CERTIFY` claim. No formal certification of the OpenAI manuscript. Real CPU/XPU parity, convergence and material-core physics remain open. The standalone public control is one exact Python topological implementation, not a second Euler solver. Further work to register a full official framework instance is documented in `FRAMEWORK_INTEGRATION.md`.
