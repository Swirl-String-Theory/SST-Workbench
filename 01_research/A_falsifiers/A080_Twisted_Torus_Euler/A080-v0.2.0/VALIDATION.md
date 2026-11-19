# Local validation

- Uploaded framework source package verified against its own manifest: 163/163 SHA-256 files matched on 2026-10-30.
- Generated using *its bundled* `tools/new_falsifier.py` into a new `A080-v0.2.0` directory, embedding `_sst_runtime/` and preserving original framework code.
- This build is DIAGNOSTIC_ONLY: no independent native 3D Euler solver exists and no physics certificates are asserted.
- Test results and standalone verification are recorded in external build logs; re-run `python verify_selfcontained.py` and `python -m pytest -q tests_a080` after extraction.
- Source title says CANONICAL_FROZEN; internal release declares `canonical_frozen=false`. Do not auto-promote.

## Actual local tests (separate disposable copy)

- `python verify_selfcontained.py`: PASS 165/165 embedded runtime files and 27/27 registered local scientific files.
- `python -m pytest -q tests_a080`: 10/10 PASS.
- `python run_instance.py FREEZE`: PASS in **disposable copy**, original delivery remains unfrozen.
- `python run_instance.py BASIC`: ran actual Python Euler n=-3..3, generated framework PDF and immutable BLIND ZIP, intentionally returned 3 due to only one implemented scientific backend; **this is expected fail-closed behavior**, not physical failure.
- Separate LaTeX preregistration report: PDF compiled 4 pages and visually rendered; full framework BASIC-generated PDF also available as separate artifact.
- Native C++/GPU Euler solver and Windows hardware validation: NOT_EXECUTED; full scientific verdict UNRESOLVED.
