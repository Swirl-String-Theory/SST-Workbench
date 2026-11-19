# FP64 CUDA voorkeur — v1.1.2 DEVELOPMENT

- **Intel Arc A770**: native SYCL DD32 als voorkeur, niet IEEE-FP64.
- **NVIDIA GTX 1060 6 GB**: native IEEE-FP64 als standaard bij nieuwe A999 CUDA-runs; DD32 alleen expliciet met `dd32` argument.
- **CPU Python, C++/pybind11**: echte FP64.
- **FP32**: uitdrukkelijk alleen als diagnostiek, nooit impliciet bij een gekozen FP64/DD32 beleid.

De GTX 1060 (sm_61) ondersteunt echte hardware-FP64, maar de theoretische FP64-doorvoer is ongeveer 1/32 van FP32. Gemeten prestaties en fout hangen van de kernel af. DD32 kan sneller of langzamer uitvallen: benchmark met identieke geometrie, evaluatiepunten, regularisatie en warm-up. Native FP64 is fysisch IEEE binary64; DD32 heeft twee FP32-componenten en is geen equivalent.

**In beide gevallen is de bestaande E010-export vereist:**

```bat
set "WB=C:\workspace\projects\SST-Workbench"
set "SST_WORKBENCH_ROOT=%WB%"
set "FW=%WB%\06_templates\SST_Falsifier_Framework\SST_Falsifier_Framework_v1.1.2_FP64_PREFERRED_DEVELOPMENT"
```

## NVIDIA — native FP64 default

```bat
set "SST_PYTHON=%WB%\.venv-sst-cuda126\Scripts\python.exe"
set "SST_CUDA_ARCH=sm_61"
cd /d "%FW%"
tools\run_a999_precision_validation.cmd "%TEMP%\SST_A999_E010_trefoil_18736" cuda
```

Explicit NVIDIA DD32 comparison:

```bat
tools\run_a999_precision_validation.cmd "%TEMP%\SST_A999_E010_trefoil_18736" cuda dd32
```

## Intel — DD32 default

```bat
set "SST_PYTHON=%WB%\.venv-a075-xpu\Scripts\python.exe"
cd /d "%FW%"
tools\run_a999_precision_validation.cmd "%TEMP%\SST_A999_E010_trefoil_18736" intel
```

**Acceptance:** `BACKEND_PREFLIGHT` must say `actual_backend=cuda-native-fp64` and `precision=float64` for NVIDIA; after `FULL`, `AUTO_BACKEND_MATRIX.json` must contain `scientific.gpu.actual_backend=cuda-native-fp64`, `scientific.gpu.precision=float64`, `scientific.gpu.scientific_execution=true`. The audited record must be `PASS_TECHNICAL_INTEGRATION_ONLY` with `failures=[]`. The previous Windows path separator rejection is corrected in this version. A numerical integration test does **not** certify Euler dynamics, core convergence, time evolution, or knot stability.

Tests on this build host are software-only; it has no nvcc or NVIDIA/Intel device. Do not promote this development candidate to CANONICAL_FROZEN without on-device executions on the user's machine.
