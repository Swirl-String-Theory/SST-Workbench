# Framework v1.1.2 + app_07-v0.2.0: exact ownership boundary

Source for the user's official framework report contract: `REPORT_CONTRACT.md` in the project (Drive id `1w0e5WHH6lpxSogpvxIrywAALfnPTLQ0D`). The *scientific protocol* is the frozen `report/FALSIFIER_REPORT.tex` and machine-checkable `science_contract.json`, `source_contract.json`, `gate_plan.json`, `falsifier.toml`, `blind_policy.json`, hash-bound before a strict FREEZE/CERTIFY run. AUTO_RESULTS.tex is inserted post-run without mutating those frozen inputs. Separate BLIND and REVEALED are mandatory for a true blind campaign.

The existing `app_07-v0.2.0` service accepts `report_contract_v1.schema.json`; export using `scripts/audit_and_report.py`. Native renderer invocation is optional, enabled with `SST_APP07_ROOT` or `--app07-root`, and strictly checks return code. It generates its own `report.pdf`, `contract.pdf`, LaTeX and hash receipts. The independent local ReportLab PDF remains labelled an **audit-only report**, NEVER a certified Framework report.

The original v0.1.0 source lacked a full Framework scientific template, FREEZE certification, official app_07 contract export and heartbeat. This v0.1.2 integrates reporting and telemetry **without rewriting official Framework v1.1.2 source**. It has NOT run Framework's strict FREEZE/CERTIFY, and neither the new report nor the adapted native A080 worker should be misidentified as strict framework execution.

## Explicit limitations

- Pinned A080-v0.3.11 vendor SYCL DD32 code is reused byte-for-byte; vendor source hashes must match. This is genuine full nonlinear DD32 Euler for **two paths**, NOT exact tangent-linear evolution and not proven equivalent to the framework's DD32 A999 worker.
- The native FFT is limited to power-of-two grids; N=208 does not run in the native SYCL worker.
- Memory estimate prohibits N=256 on nominal 16 GiB device. Do not bypass the hard gate.
- Native compiler/device build is Windows-specific and not executed in this sandbox.
- A084-v0.1.0 N208 divergence tolerance failed; do not relabel as PASS.

## Reusable reporting and heartbeat pattern

Every heavy run should emit `HEARTBEAT.json`, append-only `PROGRESS.jsonl`, `run.json`, `OUTPUT_MANIFEST.json`, a strict app07 `report_contract.json` and report artifacts after execution. On scientific failure gates remain FAIL/BLOCKED. `run_all.cmd` runs only unit tests; explicit native commands launch heavy work.
