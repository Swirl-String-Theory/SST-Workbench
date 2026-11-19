# app_07-v0.2.0 CHANGELOG

- Versioned mandatory JSON Report Contract v1.0.0 schema, independent of Euler-specific internals.
- New standalone app07 `render_contract` API; file-based JSON request/response for future Framework v1.2.0, **NOT** a claim of existing connection.
- Two mandatory outputs: `report.pdf` with contract appendix; `contract.pdf` with full source JSON printed, plus original untouched `report_contract.json` and SHA-256.
- A081 Stochastic Saturation source-ledger adapter; preserves actual Python PASS, GPU BLOCKED and unexecuted gates without synthetic time-series curves.
- Euler3D adapter to translate legacy analysis_summary.json. Existing 26-page Euler generator remains available as `python -m euler_diagnoser` or `run_euler_legacy_gui.cmd`.
- New generic GUI (`run_diagnoser.cmd`) with research plugin selector; original Euler-only GUI retained separately.
- Explicit no-overwrite behavior, evidence/gate reference validation, no scientific certification; report is not an official Framework result.
- Regression tests for legacy Euler and generic service; LaTeX compilation and PDF rendering tested.
