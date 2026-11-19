# A083-v0.1.2 validation ledger (2026-11-12)

## Scientific scope
- Synthetic magnetostatics only. The original geometry, input file `configs/baseline.json`, constitutive assumptions, and core reference algorithms are unchanged from v0.1.1.
- No independent SST constitutive force law or real optical/levitation measurements.
- User-reported v0.1.1 Windows evidence: installation PASS; Python 9/9 PASS, internal numerical 9/9 PASS, MSVC external C++ reference parity 1.238e-13, diagnostic PDF generated. This evidence is not a v0.1.2 target-machine qualification.

## v0.1.2 packaging-host validation
- `_sst_runtime/RUNTIME_SNAPSHOT_MANIFEST.json`: 165/165 checked, no runtime source changes.
- Project unit and regression tests: 12/12 PASS on Linux packaging host.
- `tools/run_baseline.py`: 9/9 synthetic numerical diagnostics; vertical equilibrium 0.5422949532966231 mm (synthetic input).
- Official Framework `FREEZE`: exit 0 with new v0.1.2 protocol and independent blind/reveal commitments.
- Official Framework `FULL`: exit 3, BLIND PDF/ZIP and gate ledger produced; backend execution contract correctly BLOCKED. No two verified scientific implementations inside the Framework.
- ReportLab four-page visual PDF: generated and ledger read from `diamagnetic_optical_levitation_v0.1.2-outputs/GATE_LEDGER.json`.
- Windows `.cmd` fix validated by static regression, **not executed on real Windows** on this host.
- Native Intel Arc SYCL DD32 solver for A083 NOT_IMPLEMENTED; NVIDIA CUDA A083 science NOT_EXECUTED.
- Real-world measurements NOT_PROVIDED, SST force closure NOT_EVALUABLE.

## Fix description
- Windows `"%~dp0"` quote/backslash bug replaced by `"%~dp0."` in instance `gpu_env_setup.cmd`; unchanged signed Framework `tools/setup_gpu_env.cmd`.
- `FREEZE`, `BACKEND_PREFLIGHT`, `SELFTEST`, `ATLAS_VERIFY` use local project Python without installing/selecting GPU environment.
- `FULL`, `BASIC`, `CERTIFY` continue GPU environment preflight fail-closed.
- v0.1.2 has new owner-private keys/nonce; do not use v0.1.1 private bundle.
