# A080 v0.3.10 — Windows Intel oneAPI native C++/SYCL buildfix

## Source of the issue

A080-v0.3.9 builds with `icx -fsycl` but lacks an explicit C++ exception model.
On Windows, the host sections of `a080_native_dd32_euler.cpp` use `throw` and `try/catch`.
User log shows 20 errors `cannot use throw with exceptions disabled` (the `barrier` warnings are unrelated).

## Correction

Use Windows `icx-cl -fsycl /EHsc /fp:precise` first, falling back to
`icx -fsycl /EHsc` only when its separate SYCL-plus-host-exceptions
compiler canary succeeds. The canary is a compilation test, **not a GPU science run**.
The compiler selection, command line, source digests and device probe result
are retained in `native/sycl/BUILD_RECEIPT.json` only after a successful build.

Staging is create-only by default. A failed compile or GPU probe does **not**
write a new executable or claim a physics PASS. `--force` explicitly replaces an
existing built binary only after a new one has passed device probing.

## Commands (same Intel oneAPI-enabled CMD window)

```bat
cd /d C:\workspace\projects\SST-Workbench\01_research\A_falsifiers\A080_Twisted_Torus_Euler\A080-v0.3.10
call "C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
python verify_selfcontained.py
build_native_dd32.cmd --probe-only
build_native_dd32.cmd --toolchain-check
build_native_dd32.cmd
run_gpu_dd32_native.cmd --preflight-only
```

First numerical comparison (only after successful native build and GPU probe):

```bat
run_gpu_dd32_native.cmd --N 16 --n-values 0,+2 --t-end 0.035 --dt-max 0.0035 --box 5 --core 0.25 --epsilon 0.0001 --samples 256
```

This release is a **toolchain-only repair**, not new Euler physics. The native
SYCL worker is unverified on the user's Intel Arc until the actual hardware
build, run and C++/CUDA comparison succeed. Scientific status: UNRESOLVED.
