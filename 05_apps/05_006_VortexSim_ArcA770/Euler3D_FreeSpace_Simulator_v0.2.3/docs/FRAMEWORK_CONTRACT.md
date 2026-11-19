# Provider integration contract (mandatory, not assumed)

Two required named references:

1. Euler Trajectory Generator v0.4.0. Official Drive source contains `SOURCE_FILE_MANIFEST.json` (`version=v0.4.0`) and a `verify_source.py` fail-closed SHA-256 source verifier.
2. Canonical Framework v1.1.2, canonically frozen and embedded at ETG `/_sst_runtime`. Official ETG source contains `FRAMEWORK_CANONICAL_FREEZE.json`, `framework_bootstrap.py`, and `framework_preflight.py`. The latter verifies the 163-file frozen source, double-double precision reference and report contract.

These discoveries are grounded in the 7 Nov 2026 Drive files in the EulerTrajectoryResolutionGenerator_v0.4.0 folder.

During local preflight the package checks user-provided roots and executes the official source verification scripts if present. It stores SHA-256 content-tree fingerprints, scripts' exit codes, and version attestations.

**Important boundary:** source verification is not provider API execution or scientific Euler parity. This release has no grounded adapter for calling ETG's actual trajectory algorithms; therefore the overall preflight remains `PREFLIGHT_BLOCKED` for physical certification even when source verification succeeds. We preserve the `NOT_EXECUTED` statuses and do not claim v1.1.2 reports have run.

No copied or modified copy of the frozen framework is shipped. Do not overwrite the canonical framework installation. For future certified integration, use the actual exported provider entrypoint from its `resolver` package and record both the exact run command and signed output hashes.
