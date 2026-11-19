# v1.1.2 RC2 — Windows activation-path regression hotfix

## Root cause

On Windows, `Path('C:/Program Files/Python/python.exe')` serializes with backslashes. The RC1 test `test_activation_escapes_and_does_not_claim_science` assumed POSIX forward slashes. The generated activation `.cmd` was correct; the assertion was not portable.

## Changes from RC1

- Fix assertion to compare the exact native `Path` rendering and quoted Windows CMD assignment.
- Add a separate `PureWindowsPath` test for escaped backslashes and spaces regardless of host OS.
- Keep `tools/gpu_env.py` and all scientific/native kernels byte-identical to RC1.
- Preserve fail-closed behavior: `SST_PYTHON` selection, no silent FP32 or CPU fallback, and `SST_GPU_ENV_READY` does not mean scientific execution.

## Acceptance still required

- Host regression suite should pass **132** tests.
- Run both provider-specific A999 precision controls with the exact RC2 archive (Intel DD32 and CUDA native FP64; optional CUDA DD32).
- Auto environment creation remains untested on the user's machine: RC1 reported `created:false`, which confirms read-only reuse, not new venv installation. A separate isolated creation test can be scheduled later.
- No Euler stability or physical claims follow from these software tests.

## Clean Windows CMD sequence

```bat
set "WB=C:\workspace\projects\SST-Workbench"
set "SST_WORKBENCH_ROOT=%WB%"
set "SST_PYTHON="
set "SST_CUDA_ARCH=sm_61"
cd /d "%WB%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
call tools\setup_gpu_env.cmd cuda
call tools\setup_gpu_env.cmd intel
call tools\run_a999_precision_validation.cmd "%TEMP%\SST_A999_E010_trefoil_18736" intel
set "SST_PYTHON="
call tools\run_a999_precision_validation.cmd "%TEMP%\SST_A999_E010_trefoil_18736" cuda
```

The two `set "SST_PYTHON="` commands force provider-specific interpreter selection on each run. Do not set `SST_WORKBENCH_ROOT=%WB%` until `WB` has a valid value; otherwise Windows stores the literal `%WB%` string and setup correctly fails closed.
