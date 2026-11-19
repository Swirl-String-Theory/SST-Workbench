# v0.2.1 P1C integration evidence (2026-11-07)

## Scope
P1C consumer adapter only; no changes to Euler dynamics, free-space kernel, Ruban geometry or v0.2.0 results.

## Source findings
- Official `resolver/adapters.py` v0.4.0 exists on connected Google Drive; no `free_euler/provider_bridge.py` in v0.2.0 source archive.
- New v0.2.1 adapter checks archived output SHA-256 membership, CPU/GPU source hash parity, matching parameters and real Intel XPU evidence; it can execute official provider `Adapter()` when user supplies local root.

## Executed here
- 21 local pytest tests: PASS, including 13 legacy tests and 8 new P1C tests.
- Supplied A075 CPU archive sha256: 9ccb9b35e11a9dd06f6f2038b91c9793614ab8ca25d181c696c046f6b581c5a8; companion: PASS; members: 4.
- Supplied A075 Intel Arc archive sha256: 6a8164346e64e44d4cd576ff8e2f55925137d979393fdd368bfca5568bce8509; companion: PASS; members: 16.
- Cross-run conditions: PASS, pinned source hashes and common Ruban seed.
- Relative final positions L2: 4.35725232544e-08.
- Relative final velocities L2: 1.37326914157e-06.

## Not executed here
- Official Windows provider `Adapter()` in this runtime: NOT_EXECUTED; must be validated using `--require-live` on user's computer.
- Full 3D velocity and vorticity CPU/GPU comparison: NOT_EXECUTED (not present in supplied provider ZIPs).
- Spatial/time/core/box convergence and physics certification: UNRESOLVED.

## Required next steps
1. Windows: `set SST_EULER_GENERATOR=%ETG%`, `set SST_CANONICAL_FRAMEWORK=%ETG%`, `set A075_ROOT=<actual A075-v0.2.9 source>`.
2. Run `python -m free_euler provider-preflight --source-root "%A075_ROOT%"`.
3. Run `python -m free_euler provider-import --cpu-archive "<cpu.zip>" --gpu-archive "<gpu.zip>" --source-root "%A075_ROOT%" --require-live`.
4. Confirm `P1C_complete=PASS` in the new result_ledger.json. This means technical import and API adapter, **not Euler stability**.
5. Plan N=48,64,80,96 with same T and physical parameters. Note a Ruban minor radius of only 0.7392 cells at N=48 gives 1.4784 at N=96, insufficient to resolve core at fixed box/geometry. Define resolution criterion before executing a campaign.
