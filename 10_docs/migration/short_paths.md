# Short-path junctions (`C:\SST`)

Machine-local convenience junctions for frequently used workbench folders.
This is **not** the SP02 migration compatibility layer (`junctions.py` /
`bootstrap_junctions.cmd`).

## Purpose

Shorten long workbench paths for interactive use, e.g.:

```text
C:\SST\falsifiers  ->  <workbench>\01_research\A_falsifiers
C:\SST\pipelines   ->  <workbench>\01_research\E_pipelines
C:\SST\euler       ->  <workbench>\04_tools\A_geometry\4_A004_EulerGenerator
```

Depth stops at family / hot-tool folders — not individual catalog versions.

## Policy

| Rule | Why |
|------|-----|
| Use `mklink /J` (directory junction) | No admin rights, no Developer Mode |
| Do **not** use `mklink /D` (symlink) | Requires elevation or Developer Mode |
| Live under `C:\SST` (or `SST_SHORT_ROOT`) | Outside the git tree; never committed |
| Remove with `os.rmdir` / `rmdir` on the junction only | Recurse delete can follow into the target |

## Bootstrap

```bat
07_scripts\bootstrap_short_paths.cmd
```

Or:

```bat
python 07_scripts\sst_short_paths.py create
python 07_scripts\sst_short_paths.py verify
```

Optional overrides:

- `SST_WORKBENCH_ROOT` — workbench root
- `SST_SHORT_ROOT` — short-path base (default `C:\SST`)

## Commands

```text
python 07_scripts/sst_short_paths.py create   [--dry-run]
python 07_scripts/sst_short_paths.py verify
python 07_scripts/sst_short_paths.py status
python 07_scripts/sst_short_paths.py remove   [--dry-run]
```

## Mapping

| Shortcut | Target (under workbench root) |
|----------|-------------------------------|
| `falsifiers` | `01_research/A_falsifiers` |
| `closures` | `01_research/B_closures` |
| `dynamics` | `01_research/C_dynamics` |
| `benchmarks` | `01_research/D_benchmarks` |
| `pipelines` | `01_research/E_pipelines` |
| `exploratory` | `01_research/F_exploratory` |
| `knotlibs` | `02_libraries/A_knot_libraries` |
| `finitecore` | `02_libraries/B_finite_core` |
| `matevidence` | `02_libraries/C_mathematical_evidence` |
| `data` | `03_data` |
| `apps` | `05_apps` |
| `frameworks` | `06_templates/SST_Falsifier_Framework` |
| `geometry` | `04_tools/A_geometry` |
| `euler` | `04_tools/A_geometry/4_A004_EulerGenerator` |
| `knotplot` | `04_tools/A_geometry/4_A001_knotplot` |
| `ridgerunner` | `04_tools/A_geometry/4_A002_ridgerunner` |
| `atlas` | `04_tools/A_geometry/4_A003_Atlas_Adapters` |
| `scripts` | `07_scripts` |
| `docs` | `10_docs` |
| `research` | `01_research` |
| `libraries` | `02_libraries` |
| `tools` | `04_tools` |
| `templates` | `06_templates` |
| `root` | `.` (workbench root) |

## Difference from SP02 junctions

| | Short paths (`C:\SST`) | SP02 compat junctions |
|--|------------------------|------------------------|
| Location | Outside repo (`C:\SST`) | Old names inside repo root |
| Purpose | Daily navigation shortcuts | Keep pre-restructure hardcoded paths |
| Source of truth | `SHORT_PATH_MAP` in `sst_short_paths.py` | `path_map.csv` + `junction_registry.csv` |
| Bootstrap | `bootstrap_short_paths.cmd` | `bootstrap_junctions.cmd` (do not re-enable casually after SP11) |
