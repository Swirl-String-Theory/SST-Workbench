# Canonical Workbench integration policy

This is a standalone development release. The current `family_hierarchy.json` and `catalog_index.json` were not mounted with the source files. Therefore **no new catalog ID is invented and no existing version directory is overwritten**.

Before importing into `C:\workspace\projects\SST-Workbench`:
1. Resolve the existing `05_006_VortexSim_ArcA770` application family, preserving all existing v0.1.0 packages.
2. Decide whether this is a new application family or an existing application-version under `05_apps`, using the current catalog and hierarchy.
3. Add/verify the actual `FAMILY.yaml`, version `project.json`, and source manifests according to the current framework schema; no fake catalog ID.
4. Bind `SST_EULER_GENERATOR` and `SST_CANONICAL_FRAMEWORK` to installed exact provider roots, run source validation.
5. Execute reference Python FP64 plus Intel Arc XPU or NVIDIA CUDA runs independently. Store actual manifest, diagnostics and output ZIP with matching SHA-256.
6. Perform independent spatial, temporal, core, and box-size convergence; ring & Ruban physics remain UNRESOLVED until those tests are executed.

Simulator output roots are versioned as `Euler3D_FreeSpace_Simulator_v0.2.0-outputs`; blind/reveal target values are not included in the solver inputs.
