# A080-v0.3.11 — Intel native C++/SYCL DD32 input correction

## Cause
The user successfully built the v0.3.10 native Intel SYCL executable on Intel Arc A770 and passed hardware preflight. Its first science run aborted in `run_native_sycl_dd32.py:initial` because `configs/full_protocol.json` lacks `perturbation_mode`, while this launcher used `cfg["perturbation_mode"]`. The other A080 backends default to `k1` via `cfg.get("perturbation_mode", "k1")`.

## Fix
- New release folder `A080-v0.3.11`; no modifications to previous v0.3.10, embedded Framework runtime, or frozen data.
- Default `--perturbation-mode k1`; optional `--perturbation-mode k2`; the selected mode is recorded in `CAMPAIGN_CONFIG.json` and the provenance `config_sha256`.
- `--check-input-only` prepares the actual nine binary64 arrays for the native worker on CPU, validates their shape/finite values, and reports SHA-256 and geometry without running GPU science.
- The native C++ source and DD32 arithmetic are identical to v0.3.10. A fresh local build is necessary when using this separately extracted version; build results are not included in the ZIP.

## Windows instructions

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.11
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
python verify_selfcontained.py
run_gpu_dd32_native.cmd --check-input-only --N 16 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
build_native_dd32.cmd
run_gpu_dd32_native.cmd --preflight-only
run_gpu_dd32_native.cmd --N 16 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
```

Failure ZIPs and reports remain diagnostic and must not be relabeled as scientific execution. Do not substitute a mock worker for hardware confirmation.
