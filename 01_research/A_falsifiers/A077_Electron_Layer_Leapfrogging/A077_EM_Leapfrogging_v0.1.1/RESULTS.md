# A077 EM Leapfrogging v0.1.1 — sandbox execution receipt

- Runtime: Linux sandbox, Python 3.11+; `python -m unittest discover -s tests -v`: **10/10 PASS**.
- `python src/pipeline.py --out-base /mnt/data/_a077_test_outputs`: **exit 0**.
- The two-helix `src/emlf.py` filament benchmark executed and generated fresh traces, final arrays and JSON.
- Output ZIP CRC and per-file output manifest generation completed, with `.sha256` companion.
- Framework preflight: `BLOCKED_NOT_RUN` because the external Windows Framework and generator source trees are not present in the sandbox.
- Generator v0.4.0: `BLOCKED_NOT_FOUND` in the sandbox. This is not a failing physics test.
- Full finite-core helical Euler: `NOT_RUN`.
- XPU GPU: `NOT_RUN`.
- No source-locked Euler ring control ran in the sandbox; it requires the unchanged pinned legacy A077 source on Windows.
- Official Framework `FREEZE` / `CERTIFY`: `NOT_EXECUTED`.

The external subprocess commands were derived from Generator v0.4.0's actual `resolver/run.py`, `resolver/gpu_run.py`, and pinned `resolver/adapters.py` interfaces. Those files are **referenced, not bundled or modified**. GPU success is only declared if the actual generated GPU evidence manifest asserts `torch_xpu` and `executed=true` and the primary generator manifest agrees.

**Scientific conclusion unchanged:** the local candidate field mapping fails as a general Maxwell theory, and the existence of EM in a nonlocal coupled-vortex model is unresolved. A short-time filament benchmark plus a separate legacy ring Euler control cannot demonstrate full Maxwell closure.
