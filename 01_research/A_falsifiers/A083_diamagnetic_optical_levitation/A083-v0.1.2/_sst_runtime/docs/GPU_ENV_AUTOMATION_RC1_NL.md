# GPU-omgeving automatisch aanmaken — v1.1.2 RC1

Status: **DEVELOPMENT / hardware-heracceptatie vereist**. Geen wijziging aan v1.1.0 CANONICAL_FROZEN.

## Herkomst en reikwijdte

Afgeleid van de omgevingselectie in `EulerTrajectoryResolutionGenerator_v0.3.0/set_sst_python.cmd`:
`SST_PYTHON` voorrang, Intel XPU-omgeving `.venv-a075-xpu` en CUDA-omgeving `.venv-sst-cuda126`. De Euler-generator **maakte zelf geen venv aan**. RC1 voegt daadwerkelijke geïsoleerde aanmaak toe via Python `venv` en een expliciete GPU-wheel-index.

## Gebruiken op Windows

Vanuit de RC1-frameworkmap, **zonder** `SST_PYTHON` vooraf te zetten:

```bat
set "WB=C:\workspace\projects\SST-Workbench"
set "SST_WORKBENCH_ROOT=%WB%"
call tools\setup_gpu_env.cmd intel
"%SST_PYTHON%" -m pytest -q tests
```

Nieuwe standalone falsifiers met `--profile gpu` of `--profile multilibrary_gpu` voeren dit automatisch uit zodra `run_all.cmd` zonder `SST_PYTHON` start. `tools\run_a999_precision_validation.cmd` doet hetzelfde bij ontbrekende `SST_PYTHON`.

### Lane-policy

| Provider | Omgeving indien nieuw | Python | PyTorch wheel-index | Native precisie |
|---|---|---|---|---|
| Intel Arc | `%WB%\.venv-sst-falsifier-intel` | 3.14 | https://download.pytorch.org/whl/xpu | DD32 |
| NVIDIA | `%WB%\.venv-sst-falsifier-cuda` | 3.13 | https://download.pytorch.org/whl/cu126 | FP64 |

Het framework onderzoekt eerst een bestaande **geverifieerde** nieuwe omgeving, daarna de geverifieerde bestaande Workbench-env (`.venv-a075-xpu` respectievelijk `.venv-sst-cuda126`). Een ongeldige eigen omgeving wordt **niet gewijzigd**. Een ontbrekende Python-versie, verkeerd torch-wheel, niet-beschikbaar GPU-device, pip-fout of verlopen download leidt tot `BLOCKED` — nooit stilzwijgend CPU/FP32.

**Voor elke nieuwe omgeving is internettoegang voor pip vereist.** De native rekenworkers vereisen apart een geïnstalleerde Intel oneAPI C++-compiler of NVIDIA CUDA Toolkit met `nvcc`; `pip install torch` installeert deze C++-toolchains niet. De `GPU_ENV_READY`-status toont slechts de interpreter/device-gereedheid; geen native worker, numerieke pariteit of wetenschappelijke uitvoering.

### Zonder installatie inspecteren

```bat
py -3 tools\gpu_env.py plan --provider intel --workbench "%WB%"
py -3 tools\gpu_env.py plan --provider cuda --workbench "%WB%"
```

### Verfijningen en wetenschappelijke precisie

EulerTrajectoryResolutionGenerator v0.3.0 gebruikt een FP32/complex64 Euler-FFT en enkel DD32-tracerposities. De gewijzigde omgeving maakt **geen** FP64- of DD32-Euler-FFT; nieuwe falsifiers moeten hun eigen GPU-kernel en bijbehorende precisie-evidence aanleveren. De twee-van-drie-backendgate telt uitsluitend werkelijk uitgevoerde wetenschappelijke kernels, nooit een succesvolle pip-installatie of GPU-preflight. De onafhankelijke heartbeat en expliciete verfijnings-events blijven beschikbaar.

Het `run_all.cmd` van een gegenereerde GPU-instantie kiest de exacte omgeving vóór `progress_supervisor.py`, terwijl de protocol- en bronhashes onveranderd blijven.
