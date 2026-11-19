# v0.2.4 — Desktop GUI usability patch

This version is based on v0.2.3 and modifies **desktop presentation** only.
The `free_euler/free_space.py`, `torch_space.py`, `geometry.py`, and source
provider adapter are identical to v0.2.3.

- All `ttk.Combobox` selectors use a dark `readonly` palette with explicit
  field, selection and dropdown-list foreground/background colors.
- Numeric entries are compact `ttk.Spinbox` controls with visible step arrows;
  values remain manually editable. Increments: grid 16 (manual even N permitted),
  box 0.5, sigma 0.025, circulation 0.1, density 0.1, dt 0.0001,
  final time 0.002.
- Presets apply *only* after pressing **Apply**. They change N, L, sigma,
  gamma, density, dt cap and t_final. They do not modify backend or geometry.
  They pass the normal `RunConfig.validate()` and geometry guards.
- Left settings panel scrolls vertically when space is insufficient.
- The inherited N<=96 memory protection remains in force. It is intentionally
  not bypassed as part of this visual patch. For increased N a separate,
  memory-tested scientific performance revision is necessary.
- The presets are screening configurations, **not certified physical runs**.
  Longer dynamics preset requests t_final=0.030. Actual t_final must be read
  from result_ledger.json if the stable_dt or max_steps stop condition triggers.
- Only desktop/Tk styling is modified. The Vulkan GUI has its own rendering
  controls and retains its previous controls; Vulkan labels show the new version.

## Test
`python -m pytest -q tests`

## Windows
`run_gui.cmd DESKTOP`

## Science
The v0.2.4 patch does not establish physical grid or time convergence;
`UNRESOLVED_NOT_CERTIFIED` remains correct.
