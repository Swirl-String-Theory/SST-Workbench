# Framework integration boundary and next official step

Implemented now: real canonical source bootstrap/preflight + native `sst_falsifier.gates.GateDefinition` / `GateLedger` adapter, invoked by `khret.workbench` against the user's installed ETG runtime. The ETG and app_07 integrations are actual subprocess contracts, not numerical substitutes. All three are read-only upstream dependencies. Ledger produced as `FRAMEWORK_DIAGNOSTIC_GATE_LEDGER.json`; its statuses map BLOCKED to NOT_RUN_PREREQUISITE, SCREENING to UNRESOLVED. This is compatible with the external-tool diagnostic design used by ETG, not a new official FREEZE/CERTIFY.

To promote to an official framework instance in a later revision, use the canonical embedded generator at `<ETG>\_sst_runtime\tools\new_falsifier.py` (not the unverified historic RC2 directory):

```bat
python "<ETG>\_sst_runtime\tools\new_falsifier.py" <allocated-ID> Khovanov_Topological_Information_Retention "<new-instance-dir>" --profile gpu --version v0.2.0
```

Then use the generated `falsifier.toml`, `science_contract.json`, `source_contract.json`, `gate_plan.json`, `experiment/pipeline.py`, `experiment/backend_matrix.py`, and `report/FALSIFIER_REPORT.tex` 16-section contract. Do not copy diagnostic gate IDs blindly into the framework's default gate definitions. Provide actual scientific backend evidence including exact source and evidence hashes, actual device, precision, common input hash, physical final time, numerical observable. Exact Python F2 and ETG CPU/GPU solver roles must not be conflated. The framework minimum requires 2 distinct actual science implementations; one GPU run or a hash-verified trajectory import cannot meet that requirement. Full independent FP64 Euler parity and convergence still required. Preserve the public controls as calibration fixtures, separate from a genuinely blinded predictive cohort. No reveal until preregistered gates are closed.
