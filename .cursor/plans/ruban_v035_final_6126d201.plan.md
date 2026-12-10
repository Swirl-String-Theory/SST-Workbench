# Ruban R0154 v0.3.5 — Geometry Final Decision & Historical Reproduction

Amended per user mandatory supplements (corpus SHA-only dedupe, claim registry, resumable replay budgets, G06 capture adapter, N600-A/B, dual decision fields, portable App07, strict clean-room). Execution in progress.

## Frozen package layout

- Code: `04_tools/A_geometry/4_A002_ridgerunner/ruban_research_v035/`
- Runnable root: `Outputs_Ruban/Ruban_R0154_Research_v035/` with `run.cmd`, `run_history.cmd`, `run_geometry_final.cmd`, `run_chat_audit.cmd`, `run_pdf_visualizing.cmd`, `run_tests.cmd`, `build_outputs.cmd`, `check_dependencies.cmd`
- Vendor prior modules; new math only in `independent_audit/` and `geometry/`
- Package-relative paths only; `native_manifest.json` + `environment_manifest.json`
- Distinguish project-self-contained / dependency-self-contained / fully offline; never claim offline if Python/MiKTeX/DLLs need install

## Stage R0 — Corpus integrity

- Ingest seed from Downloads/KnotQuest (582823 B); compute ingestion SHA; never assume identity from names
- Deduplicate **only** verified byte-identical objects (full-file SHA-256). COMPLETE vs nested/standalone outputs are separate unless hashes match
- Hash classes: original sidecar / ingestion / internal manifest / recomputed output — never overwrite originals or original report contracts
- Gaps remain audit findings (no v0.2.x separate outputs; no Certification COMPLETE; REPORT_ONLY v020–v030 from App07; missing App07 v032/v033 sidecars)

## Stage R1 — History engine + claims

Frozen `historical_claim_registry.json` before execution. Every mandate claim maps to a task. Coverage labels: Recomputed | Verified only | Historically invalid but reproduced | Discrepancy | Blocked | Not executed. ChatGPT numbers = untrusted regression targets; discrepancies are valid results.

Budgets: 90 min deterministic; 180 min native `--full` (default allocation, not guarantee); 120 min new geometry with 45 min reserved N600. Persistent replay accounting; preflight cumulative cost; `--resume` from verified state; new budget must be explicit. Incomplete historical replay must not block geometry decision when local inputs valid.

## Stage G — Geometry

**G06:** isolated historical adapter captures α=0.0625 coordinates/displacement before reject; do not patch v034. Verify parent, restore scale, constraint order/selection, optimiser, trust behaviour, displacement, alpha, diagnostics. Classify bitwise vs numerical vs different. After scale: full contacts + original-objective KKT (scale ≠ stationarity).

**Redistrib v035:** J_eq gradient; full near-active constraints; trust inside QP; ΔL max; nonlinear re-eval; continuous safety (conservative bounds/CCD; inconclusive → UNRESOLVED); original-objective KKT before accept; freeze tolerances before run; separate feasibility restoration vs preserving redistrib.

**N600:** N600-A exact collinear subdiv (MinRad can halve); N600-B smooth resample with reconstruction error/Thi/contacts/topology. Freeze eligibility rule before results; ≤1 native N600 opt; 45 min reserved; budget-matched N300 control in F03–F05 when possible; exploratory/unresolved if uncontrolled; no N1200.

**Decision fields (independent):**
- `geometry_certification_status` — all local Canon gates on same geometry
- `research_strategy_decision` — CONTINUE / REFORMULATION_REQUIRED / RESEARCH_FROZEN / DECISION_UNRESOLVED
CONTINUE needs progress + concrete remaining task; no generic “otherwise → FROZEN”; no impossibility claim.

## Stage P — App07

Actual App07 v0.2.1; preserve original contracts; portable derived contracts with package-relative/runtime-resolved paths; verify evidence SHA and **embedded** figures. Renderer integration test: derivation, table, convergence plot, 3D knot, gate matrix, provenance. Layout page inspection. Never delete historical REPORT_ONLY; cleanup only in new export dirs. No stub PASS. Schema limits → adapter or explicit limitation.

## Stage V — Clean-room

Extract outside Workbench; disable historical paths; clear env; isolate caches; `run_tests` → `run_history --no-cache` → `run_chat_audit` → PDF export; verify identities; record project-file accesses. Fresh calculation required. No recursive packaging from reproduction pipeline. Freeze science evidence before final contracts/archives.
