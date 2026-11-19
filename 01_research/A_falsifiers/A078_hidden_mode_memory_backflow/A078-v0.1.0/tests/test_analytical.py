"""Small deterministic sanity tests independent of missing E010 and native binaries."""
import numpy as np
from experiment.filament_dynamics import ring, hairpin,initial_conditions,velocity_numpy,regularized_energy,step_midpoint
from experiment.pilot import run

def test_closed_ring_and_energy_symmetry():
    curves,g=initial_conditions(24,1,.1)
    v=velocity_numpy(curves,g,.14)
    assert v.shape==(72,3) and np.isfinite(v).all()
    parts=regularized_energy(curves,g,.14)
    assert np.allclose(parts,parts.T,rtol=0,atol=1e-13)
    assert abs(parts.sum()-parts[:2,:2].sum()-parts[2:,2:].sum()-2*parts[:2,2:].sum())<1e-12

def test_zero_history_contrast_is_exact():
    a,g=initial_conditions(24,1,0)
    b,g2=initial_conditions(24,1,0)
    assert np.array_equal(np.concatenate(a),np.concatenate(b))
    va=velocity_numpy(a,g,.14);vb=velocity_numpy(b,g2,.14)
    assert np.array_equal(va,vb)

def test_hidden_background_changes_ring_future():
    from experiment.filament_dynamics import run_pair
    a=run_pair(n=24,background=1,deformation=0,steps=3)
    b=run_pair(n=24,background=1,deformation=.35,steps=3)
    assert np.allclose(a['trace'][0],b['trace'][0],rtol=0,atol=0)
    assert np.linalg.norm(a['trace'][-1]-b['trace'][-1])>0
    # Not a valid memory claim until current X includes velocity & matched control.
