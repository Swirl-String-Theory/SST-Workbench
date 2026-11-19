# Validation gates (adversarial)

| Gate | Required | No-pass condition |
|---|---|---|
| G0 pinned source | all listed SHA256, 163 framework frozen files, primary Ruban seed | missing file/hash -> BLOCKED |
| G1 py | **actual** source-pinned `resolver.run` NumPy/SciPy Euler field RK4 | source/time/manifest failure -> BLOCKED |
| G2 GPU | **actual** Intel `torch.xpu` or NVIDIA `torch.cuda` TorchField RK4 scientific GPU | CPU-test, probe-only, wrong device, missing kernel -> BLOCKED |
| G3 parity | same geometry/marker count/time steps, Framework parity relative L2 <= 0.05 (engineering screen) | FAIL |
| G4 energy | max relative energy drift <= 0.02 on each implementation | FAIL |
| G5 convergence | N, dt, core-width and box ladders separately; smallest radius resolved | NOT_EXECUTED in smoke |
| G6 repeat events | >= 3 nonlocal re-encounters with prominence screening | NOT_EVALUABLE if few |
| G7 materiality | advected vortex core / transported vorticity tube and no reconnection | NOT_EXECUTED in marker-only provider |
| G8 Framework | official FREEZE/BASIC/FULL/CERTIFY via registered instance | NOT_EXECUTED here |

No scientific PASS unless G0–G8 all close. Two-backend parity is a **numerical** gate, not independent evidence for a physical SST clock or stable vortex knot.

## Origin of reference code

Euler Trajectory Resolution Generator v0.4.0 source and v1.1.2 canonical-frozen runtime are installed *externally*, not modified. CPU `resolver.run.py` contains a legacy `VERSION='v0.2.0'` string although the source belongs to generator v0.4.0: code SHA256 is binding.

For CUDA, the new `src.cuda_worker` reuses the imported pinned `TorchField` on torch.cuda, *without changing it*. This GPU path is independently executable from NumPy reference but shares the numerical flux algorithm with the Arc path. Neither backend has proof of a material Ruban filament, and both can have common model error.

## Scientific caution

The article's saturation dynamics occur in externally driven triboelectric collisions; smooth Euler alone preserves energy and does not offer a generic dissipative attractor. Exponentially saturating **observables** remain possible without globally dissipative dynamics, but evidence requires long-time convergence and recurrence checks; `Q` cannot be reinterpreted as circulation exchange.
