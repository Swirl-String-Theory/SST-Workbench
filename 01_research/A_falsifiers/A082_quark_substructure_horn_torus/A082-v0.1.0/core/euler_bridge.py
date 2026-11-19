"""Actual Euler v0.4.0 pinned A075 bridge. Fails closed if original solver/seed missing."""
from __future__ import annotations
import hashlib
from pathlib import Path
import numpy as np
from euler_v0_4_0.adapters import Adapter,check_source

def run_pinned_a075(root,n:int=32,dt:float=1e-4,steps:int=2,length_unit_m=1e-15,velocity_unit_m_s=1.09384563e6):
    root=Path(root).resolve()
    hashes=check_source('a075',root)
    if n<16 or steps<1 or dt<=0:raise ValueError('invalid Euler numerical controls')
    if length_unit_m<=0 or velocity_unit_m_s<=0:raise ValueError('invalid SI mapping')
    provider=Adapter('a075',root,n,a075_geometry='ruban')
    sim=provider.sim; uh=provider.initial_hat.copy()
    diag0=provider.diagnostics(uh)
    for _ in range(steps):
        k1=provider.rhs(uh)
        k2=provider.rhs(provider.proj(uh+.5*dt*k1))
        k3=provider.rhs(provider.proj(uh+.5*dt*k2))
        k4=provider.rhs(provider.proj(uh+dt*k3))
        uh=provider.proj(uh+dt*(k1+2*k2+2*k3+k4)/6.)
    diag1=provider.diagnostics(uh)
    e0=diag0['energy'];e1=diag1['energy']
    return {'source_hashes':hashes,'source_seed_sha256':provider.seed_sha,'backend':'numpy_scipy_pinned_a075_euler3d','framework_bridge':'EulerTrajectoryResolutionGenerator-v0.4.0','n':n,'steps':steps,'dt_code':dt,'t_final_code':dt*steps,'t_final_s':dt*steps*length_unit_m/velocity_unit_m_s,'length_unit_m':length_unit_m,'velocity_unit_m_s':velocity_unit_m_s,'energy_initial':e0,'energy_final':e1,'relative_energy_drift':abs(e1-e0)/max(abs(e0),1e-300),'diag_final':diag1,'field_evolved':True,'quark_coupling_derived':False}
