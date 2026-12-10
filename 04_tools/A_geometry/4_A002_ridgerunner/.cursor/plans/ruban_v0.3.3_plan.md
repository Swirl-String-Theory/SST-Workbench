---
name: Ruban v0.3.3 Plan
overview: Evidence-first v0.3.3 campaign that reuses validated v0.3.1/v0.3.2 KKT/thickness/ranking code, repairs native thickness + MinRad cusp + EqMultiplier overwrite + fixed-geometry hydro quadrature, then runs bounded checkpoint continuations from E04/E03 with continuous multipliers and constraint-aware redistribution.
todos:
  - id: p0-tests-scaffold
    content: Run v031/v032 regressions; scaffold ruban_research_v033 + OUT dir + docs/ACCEPTANCE
    status: completed
  - id: p0-thickness-minrad
    content: Build native octrope_thickness; fix MinRad cusp; thickness cross-validation
    status: in_progress
  - id: p0-activeset-feas
    content: J01 reproduction; active-set ladder; T05_full_feasibility_scaled_v033
    status: pending
  - id: eqmult-patch
    content: Audit EqMultiplier wipe; isolated patched RR exe; Q00-Q06 + E03 confirm
    status: pending
  - id: joint-matrix
    content: Execute C00-C08 with contracts; constraint-aware redist; Pareto checkpoints
    status: pending
  - id: n600-conditional
    content: Exploratory C09 N600 if justified; keep formal ladder BLOCKED unless local cert
    status: pending
  - id: hydro-fixed
    content: Analytic segment + fixed-geometry quadrature/eval; Protocols B/C; scale covariance
    status: pending
  - id: report-archives
    content: Gate registry, reporter negatives, clean-room, PDF v033, COMPLETE/outputs zips
    status: pending
isProject: false
---

# Ruban R0154 Research v0.3.3

## Preconditions (before any new science)

- Run existing regressions first: `ruban_research_v031.tests.test_minrad`, `ruban_research_v032.tests.*`, and T05 complete-KKT probe expecting \(\chi\approx 0.00499019846\).
- Treat all `Outputs_Ruban/*v0.3.[0-2]*` as immutable.
- New code: [`ruban_research_v033/`](c:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner\ruban_research_v033)
- New outputs: [`Outputs_Ruban/Ruban_R0154_Ridgerunner_Research_v0.3.3/`](c:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner\Outputs_Ruban\Ruban_R0154_Ridgerunner_Research_v0.3.3)
- Verify actual Python interpreter/deps (validated: Python 3.13.9 + numpy/scipy); reuse that environment; oneAPI `setvars.bat` for GPU visibility; RR binary `C:\workspace\projects\ridge-prefix\bin\ridgerunner_multithread.exe`.
- Cumul geometry wall-clock budget: **6 h** (includes multiplier ladder + all chunked native continuations); smoke/pilot/full (100/2, 2000/10, 15000/45); max **2** full-polish; max **1** exploratory N600.
- Separate bounded budgets for hydro quadrature and backend validation (freeze in ACCEPTANCE before runs).
- Freeze all tolerances, experiment contracts, and dependency versions before new optimisation results.

### Mandatory amendments (pre-execution)

1. **Hydro independent of EqM:** remove `EqM --> Hydro`. Segment analytics/unit tests start immediately; matched-thickness needs valid Thi for that representation; native thickness build failure preserves blocker but does not stop justified independent diagnostics.
2. **Full contact-set validation:** compare entire strut/MinRad sets (fractional positions, branches, locations, gradients, duplicates, missing/extra); min-distance agreement ≠ completeness; include brute-force references.
3. **Frozen separate KKT/activation tolerances** (contact activation, native/indep agreement, FP uncertainty, primal/dual/CS residuals, gradient validation); dimensionally consistent CS residual; never pick activation by min χ; keep exact/near-active/inactive distinct.
4. **Conservative feasibility scaling:** prefer justified Thi lower bound for strict scale; point estimate alone ≠ strict math feasibility; re-detect contacts; report fixed-radius vs scale-invariant stationarity separately.
5. **Constraint-aware redistribution:** nearby potentially-active constraints, trust region, preregistered max ΔL, nonlinear re-eval, continuous deformation safety, rollback; writhe ≠ isotopy; restore feasibility first if parent infeasible; **all KKT/thickness must use corrected v033 MinRad**, never defective v031 via inheritance.
6. **EqMultiplier:** production exe unchanged; source defect ≠ confirmed binary behaviour until runtime force/coefficient audit; test Off / implicit 1 / explicit 1 / 0 / intermediate with supported CLI only.
7. **Hydro acceptance frozen:** segment ≤1e-10; Ev≤1e-8; relative velocity quadrature ≤1%; abs ε_perp ≤0.001; rel ε_perp ≤1%; separate Ng/Nq/Ne; H-BS/H-LIA/H-COMBINED; check self-induction double counting; matched length at δ/L, matched thickness at δ/Thi; freeze LIA R0 convention; never apply one representation’s Thi to another.
8. **Promotion:** meaningful Pareto improvement above numerical uncertainty; no silent matrix expansion.
9. **Repro:** clean-room import/regression; full gate registry; scientific status ≠ execution state.
10. Canon thresholds unchanged; no overwrite of historical candidates; no GPU PASS without executed kernel; negative reproducible outcome OK.

```mermaid
flowchart TD
  P0[Stage1_P0_thickness_contact_feasibility] --> EqM[Stage2_EqMultiplier_patch]
  EqM --> Joint[Stage3_C00_C08_continuation]
  Joint --> Res[Stage4_N600_exploratory]
  P0 --> Hydro[StageH_fixed_geometry_hydro]
  Joint --> Final[StageFinal_gates_PDF_archives]
  Hydro --> Final
  Res --> Final
```

## Reuse vs replace

**Reuse (import carefully):**
- v031 `complete_kkt` strut math patterns, but **MinRad must be v033-corrected** everywhere (vendored/adapted; do not import defective v031 minrad).
- v032 Method B thickness core, ranking, contact_status taxonomy, checkpoint harness — adapted to use v033 minrad/thickness.
- v031 `hydro_velocity` / `projected_fit` for scale-covariance + normal fit after fixed-geometry kernel repair.

**Confirmed defects to fix first:**
1. **EqMultiplier wipe** in [`ridgerunner_main.c:322-324`](c:\workspace\projects\ridgerunner\src\ridgerunner_main.c): CLI multiplier always overwritten (`EqForceOn→1`, else `0`).
2. **MinRad cusp**: v031 treats \(\theta\to\pi\) as `near_colinear` with `MinRad=inf` — wrong; must → 0.
3. **J01 χ=1**: hard strut cutoff `2a` after scale drops all struts; need near-active taxonomy + sensitivity ladder before claiming feasibility.
4. **Hydro resampling**: [`run_hydro.py`](c:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner\ruban_research_v032\run_hydro.py) `equidistribute(curve,n)` changes geometry during “quadrature”.
5. **J03 identity**: v0.3.2 ran `eq_force=True` while protocol asked EqForceOff — label historical run mismatched; execute real C02 control.
6. **Native thickness exe missing** despite [`native/octrope_thickness.c`](c:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A002_ridgerunner\ruban_research_v032\native\octrope_thickness.c); empty build logs.

---

## Stage 1 — P0 forensic repair

### A1 Native thickness tool
- Repair build of `octrope_thickness.exe` under `ruban_research_v033/native/` using ridge-prefix `libplCurve`/`Judy` (capture full stderr).
- JSON output: MinRad, DCSD/2, Thi_full, limiting type; no rescale/optimise.
- Cross-validate vs Method B on circle, Ruban N512, T05, E03, E04, J01. Tolerance for agreement separate from feasibility; if uncertainty overlaps \(a=0.5\), strict feasibility = UNRESOLVED.
- If build fails: `G_NATIVE_THICKNESS=BLOCKED` with exact error; continue with Method B + high-precision logs only.

### A3 MinRad cusp repair
- Patch branch logic in a **v033 copy** of minrad (keep v031 immutable): distinguish \(\theta\to 0\) (∞) vs \(\theta\to\pi\) (0) via dot product; prefer \(R=\frac{\ell}{2}\cot(\theta/2)\); tests near 0 and π.
- Re-run gradient FD tests.

### A4–A5 Contact completeness + active-set ladder
- Reproduce historical J01 (0 struts @ hard cutoff) as regression.
- Ladder relative diameter tolerances: `0, 1e-8, …, 1e-4`; record strut counts, χ, complementary slackness; **do not** pick tolerance by min χ.
- Categories: VIOLATED / ACTIVE_WITHIN_UNCERTAINTY / NEAR_ACTIVE / INACTIVE / UNKNOWN with dimensionless \(\hat g\).

### B4 Corrected feasibility candidate
- `T05_full_feasibility_scaled_v033` using full-precision Thi (not rounded 0.4999958).
- Re-detect contacts; report fixed-radius vs scale-invariant stationarity separately.
- Same procedure for E03/E04 when Thi known.

---

## Stage 2 — Isolated EqMultiplier patch

### Source/binary identity
- Record ridgerunner commit, binary SHA-256 of production exe, compiler.
- Runtime audit: export effective `eqMultiplier` under EqForceOff / On / On+`--EqMultiplier=β` for β∈{0,0.25,1} on frozen E04 smoke snapshot; confirm wipe on current binary.

### Patch (only after defect confirmed)
- Isolated source patch; build **`ridgerunner_multithread_sst_eqmult_v033.exe`** into a versioned prefix — **never overwrite** production `ridge-prefix` binary.
- Logic: EqForceOff → 0; EqForceOn + explicit EqMultiplier → requested; EqForceOn alone → 1.0; document EqMultiplier-without-EqForceOn as rejected/ignored with log.
- Compatibility tests: force linearity \(f_{eq}(\beta)\approx\beta f_{eq}(1)\) when native linear; original-objective χ remains certification metric.

### Multiplier ladder Q00–Q06
- Smoke on **E04 smoke** parent: β = 0, 0.01, 0.05, 0.10, 0.25, 0.50, 1.00.
- Confirm top-2 strategies on **E03 pilot**.
- If patch BLOCKED: multiplier experiments BLOCKED; proceed with EqForceOff + constraint-aware redistribution only.

---

## Stage 3 — Joint continuation matrix

Experiment contracts frozen before each run (parent hash, flags, β, remesh, budgets). Preflight fails on CLI mismatch.

| ID | Parent | Strategy |
|---|---|---|
| C00 | T05 full | read-only audit |
| C01 | T05 full | corrected feasibility scale |
| C02 | E03 pilot | **EqForceOff, no remesh** (true missing J03 control) |
| C03 | E04 smoke | EqForceOff, no remesh |
| C04 | E04 smoke | best validated intermediate β |
| C05 | E04 smoke | decreasing β schedule \(0.25\to\ldots\to 0\) |
| C06 | E04 smoke | constraint-aware redistribution + original relaxation |
| C07 | E03 pilot | best of C04–C06 |
| C08 | best eligible | original-objective final polish (≤2) |
| C09 | best eligible | exploratory N600 (not formal ladder) |

- Modes: `CHECKPOINT_CONTINUATION` / `INDEPENDENT_RESTART` / `PREPROCESSED_CHILD` with hash provenance.
- **CONTINUATION_ELIGIBLE** vs **CERTIFICATION_ELIGIBLE** split: full polish allowed for continuation-eligible even if `G_JOINT_SCALAR≠PASS`; promote pilot only if ≥10% joint-score improvement vs true parent or new Pareto point, without unsafe feasibility/topology.
- Historical E04 smoke \(S\approx 2.287\) is the ranking reference — new \(S\sim 6\) is not progress.

### Constraint-aware redistribution (C06)
- \(J_{eq}=\mathrm{CV}^2\); FD-checked \(\nabla J_{eq}\).
- Local QP/SQP: \(\min \nabla J^T\Delta X+\frac12\tau^{-1}\|\Delta X\|^2\) s.t. linearized strut/kink \(g+\nabla g^T\Delta X\ge 0\) and trust \(\|\Delta X_i\|\le\eta\bar\ell\).
- Backtrack α∈{1,½,¼,⅛,1/16}; accept only after nonlinear Thi, contacts, original χ, edge metrics, and continuous segment non-crossing proxy.
- Then short original-objective RR chunk; re-audit complete KKT without eq multipliers.

Timewarp always off unless a separately registered control.

---

## Stage 4 — Formal certification (conditional)

- Canon thresholds unchanged (χ≤0.005, ε_Rop≤5e-4, R≤1.02, CV≤0.005, multistart/res ≤2e-4).
- Formal N300→…→N1200 / multistart / contact-map / smooth UB stay **BLOCKED** until local certification prerequisites pass.
- C09 N600 remains exploratory only.

---

## Independent Stage H — Fixed-geometry hydro

1. Preserve successful \(\widetilde\Lambda=\Lambda-\ln(R_0/\delta)\) scale covariance.
2. **No** `equidistribute` during pure quadrature; freeze \(N_g\), geometry hash, evaluation set; vary only \(N_q\) then \(N_e\).
3. Implement Rosenhead-type per-edge Gauss–Legendre + analytical straight-segment closed form (prompt formula); unit tests (reversal, near/far, subdivision additivity, scale, rotation).
4. Separate lanes: H-BS / H-LIA / H-COMBINED; no double-counting.
5. Analytic Ruban parametric integral vs immutable N512 polygonal.
6. Recompute Protocol B/C with **full Thi** matching; δ/Thi ladder {0.025,0.05,0.10,0.20}; uncertainty bounds; do **not** force ratio ≈2.766.
7. GPU: Arc A770 via oneAPI only if a real kernel runs; else `NOT_EXECUTED`/`BLOCKED`.

Historical resampled ladder kept only as `HISTORICAL_GEOMETRY_DEPENDENT_SENSITIVITY`.

---

## Stage Final — Reporting integrity

- Full candidate-specific gate registry (PASS/FAIL/BLOCKED/UNRESOLVED + separate execution_state).
- Package order: finalize science → STATUS/gates → freeze evidence → hash → `build_app07_report_contract_v033.py` → validate → PDF → zips → sidecars. No evidence edits after contract freeze.
- Reporter: `RENDER_ONLY_NO_SCIENCE_PROMOTION`; no hardcoded χ fallback, no self-compare, no cross-candidate gate fallback; JSON null for missing; negative-control tests.
- COMPLETE archive must vendor/include all imported helpers for clean-room import from a fresh unpack directory.
- Outputs: `*_v0.3.3_outputs.zip`, `*_COMPLETE_*.zip`, `Ruban_R0154_Report_v033_REPORT_ONLY.zip` (+sha256), contract JSON; mirror PDF under `05_apps/.../Ruban_R0154_Report_v033/`.
- Catalog: register v0.3.3 without mutating older entries; no git push.

## Default scientific stance

Negative joint outcome within budget is acceptable (`JOINT_FEASIBILITY_NOT_ACHIEVED_WITHIN_SCOPE`). Certification χ is always original-objective strut+kink NNLS residual, never native EqForce residual.