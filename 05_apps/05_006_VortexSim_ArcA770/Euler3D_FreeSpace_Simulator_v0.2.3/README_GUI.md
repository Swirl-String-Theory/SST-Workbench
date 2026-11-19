# Euler 3D Free-Space Simulator — GUI Edition v0.2.3

**Status: DEVELOPMENT / UNRESOLVED — visualization and exploratory solver, not certified Euler physics.**

This user interface follows the visual layout and interactive controls of `05_006_Blind_VortexSim_ArcA770.zip`, without copying its steric barrier, artificial velocity corrections, fake repulsion, or the mislabeling of curvature as enstrophy. It retains **all** v0.2.1 solver sources unchanged except the CLI version identifier; the P1C adapter stays in `free_euler/provider_bridge.py`.

## Windows launch (two alternative renderers)

```bat
cd /d "<extracted Euler3D_FreeSpace_Simulator_v0.2.3>"
python -m pip install -r requirements.txt
python -m pip install -r requirements_gui.txt
run_gui.cmd DESKTOP
```

**Original-like Vulkan viewer (optional):** install Taichi with a compatible Python release, then:

```bat
python -m pip install -r requirements_gui_vulkan.txt
run_gui.cmd VULKAN
```

`run_gui.cmd` without arguments automatically selects Taichi/Vulkan when Taichi is importable, otherwise uses the desktop GUI. Force the desktop variant with `run_gui.cmd DESKTOP` if the Vulkan driver or Taichi is incompatible (particularly on new Python releases).

CLI equivalents:

```bat
python -m free_euler.gui --renderer desktop
python -m free_euler.gui --renderer vulkan
python -m free_euler.gui --renderer vulkan --xyz "C:\knots\3_1.xyz" "C:\knots\0_1.xyz"
run_all.cmd GUI
```

### GUI controls

- **Geometry**: ring; Ruban T(2,3) B0=77/500; legacy Ruban T(2,3) B0=.2; T(3,6) three components; flat/balanced Borromean examples (original files imported from the legacy ZIP); custom XYZ components (desktop file picker or Vulkan CLI `--xyz`).
- **Rendering**: 3-D tube meshes using an orthogonal parallel-transport framing; drag to orbit/zoom; color per component; selectable vorticity-magnitude cloud sampled from the true discrete Euler omega field. The tube is an *unevolved geometric reference*, NOT a transported material vortex.
- **Independent physics controls**: `grid N`, `box`, `sigma`, circulation, density, max timestep, final time, backend (NumPy FP64 / Intel XPU FP32 / NVIDIA CUDA FP32). Tube **display radius** has no effect on `sigma` or Euler computations. Ruban B0 is a geometry property of the selected input seed.
- **Execution**: start, pause/resume, stop; worker thread keeps the GUI responsive; explicit core- and box-resolution guards. Backends unavailable locally produce **ERROR / NOT EXECUTED**, never fake a PASS.
- **Diagnostic panels**: energy computed as `omega·A` and `u²` inside the finite domain, helicity, *true volumetric enstrophy* `1/2 int |omega|² dV`, velocity and omega divergence, boundary-vorticity fraction, initial reconstruction change; geometry length and separate bending measure.
- **Provider controls (desktop)**: invoke official Framework/Generator P1C preflight or select the existing CPU and Intel Arc output ZIPs for secure `provider-import --require-live`; no provider sources are rewritten.
- **Static energy (desktop)**: calls the existing CLI `coupling` four-term energy calculation; does **not** inject effective bend or twist energies into the full Euler solver.
- **Saved output**: the new `Euler3D_FreeSpace_Simulator_v0.2.3-outputs/<run>/` includes `config.json`, SHA256 source provenance, one full 3-D **velocity and vorticity** NPZ per snapshot (both precision-preserving), `diagnostics.json` and `result_ledger.json`. Use `run_all.cmd ARCHIVE` after experiments to create a shareable output ZIP with checksum.

### Important scientific limitations

1. The **geometry preview is not evolved by the solver**. The actual free-space Euler state is the saved, displayed volumetric vorticity field. Vorticity iso-clouds do not prove knot-topology conservation.
2. The initial solenoidal projection of a Gaussian line deposition can change its profile substantially at coarse resolution; this change is explicitly reported. The interface does not fix the underlying v0.2.1 initial-state limitation.
3. The `2N` zero-padded linear convolution is a numerical free-space potential method, **not** a verified implementation of Vico–Greengard–Ferrando's special truncated Green kernel. The finite-domain truncation, spatial/temporal convergence, core convergence and full-field CPU/GPU parity remain unresolved.
4. The GPU path is PyTorch XPU/CUDA for **Euler physics**, while Vulkan/Taichi is a separate **rendering** backend. A Vulkan window does not imply GPU Euler execution.
5. Geometrically imported legacy `BORROMEAN` seeds use large coordinate ranges. The Euler solver refuses them in a too-small box rather than silently rescaling or clipping. Enlarge the `box` and then increase the grid resolution to keep `sigma/h` adequately resolved.
6. Windows GUI support is intended for local interactive execution. Automated tests in the packaged release cover numerical GUI data-models and CPU solver output; neither the Taichi/Vulkan window nor interactive Tk display was exercised in a real Windows graphical session in this build environment.

No old version is overwritten. The source project may be installed into the Workbench according to the current `family_hierarchy.json` / `catalog_index.json` once checked locally. Do not create an obsolete `SST_*` root directory.

### P1C provider-import: use the correct archive pair

`PROVIDER_IMPORT` expects TWO output ZIP files produced by `EulerTrajectoryResolutionGenerator_v0.4.0`, with `RUN_MANIFEST.json` and `OUTPUT_MANIFEST.json` at archive root. Do NOT pass `A075_Hydrodynamische_Resonante_Invanging_v*.zip` falsifier bundles.

The matching, user-verified runs are:

- `a075_ruban_n48_20261107T030406365943Z.zip` — CPU FP64 reference.
- `a075_ruban_n48_20261107T042137476934Z.zip` — executed Intel Arc GPU FP32.

After placing them together in a known folder (example `%USERPROFILE%\Downloads`):

```bat
run_all.cmd PROVIDER_IMPORT "%USERPROFILE%\Downloads\a075_ruban_n48_20261107T030406365943Z.zip" "%USERPROFILE%\Downloads\a075_ruban_n48_20261107T042137476934Z.zip"
```

Keep matching `.zip.sha256` files beside each ZIP to enable archive-checksum verification. If your original Windows location differs, use that exact path. The preflight checks require installed provider environment variables and original pinned A075 source, as already verified by `PROVIDER_PREFLIGHT`. Only an actual live adapter call can mark `P1C_complete` as `PASS`.


## GUI input repair (v0.2.3)

If the numerical core-to-cell criterion `sigma / (box/N) >= 1.5` fails, the desktop GUI opens a custom dialog containing only mathematically feasible correction buttons. Suggested changes are checked against **both** the core sampling and `margin >= 4*sigma` boundary guard and the existing `N <= 96` interactive cap. It can suggest an even-grid increase, a new sigma, reducing or expanding box, or paired changes. Enlarging box alone worsens sigma/h and is never offered as a false resolution fix. Each button applies the selected change and launches the Euler worker.

The optional **Auto-fix N only** checkbox (off by default) may increase even N without changing sigma or box, and only if its `N^3` memory-growth factor is at most 4. Otherwise manual approval is required. A selected correction is recorded in `config.json`, `provenance.json`, `result_ledger.json` and `RUN_REPORT.md` with original/effective inputs. A correction is a technical grid admissibility fix, **not** convergence certification.

The Vulkan viewer shows the same verified suggestions as in-panel buttons. No old steric barrier or legacy velocity correction is used.
