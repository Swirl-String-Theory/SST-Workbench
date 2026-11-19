"""A080-v0.3.12 chirality-sign gate: geometry, mirror parity, projected-field sign.

All checks are diagnostic. Physical vorticity field-line winding is NOT certified
by a centerline winding or by a velocity-field mirror parity test.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from experiment.euler_twist import (
    EulerFFT,base_components,centerline,perturbation,polar_reflect_z,torus_winding,run_case)

GATE_SCHEMA='A080-CHIRALITY-SIGN-GATE-1'


def _signed_rel(a,b):
    return float(np.max(np.abs(a-b))/max(float(np.max(np.abs(b))),1.e-30))


def check_chirality_sign(*, N:int=16,box:float=5.,core:float=.25,
         samples:int=256,b:float=.154,perturbation_mode:str='k1',
         include_dynamics:bool=False,t_end:float=.007,dt_max:float=.001,
         tolerance:float=5e-8) -> dict:
    """Return a fail-closed diagnostic JSON receipt with no certification claim.

    M is z-reflection (det=-1). Reversed curve traversal is required so the
    mirrored source with *positive local circulation* maps as a physical polar
    velocity: u0_m=M u0(Mx), u1_m=-M u1(Mx), k_m=M k(Mx).
    Therefore identical physical states pair (original,n) with (mirror,-n).
    The measured DELTA SIGMA must not be negated: it is sigma(n)-sigma(0).
    """
    if N<16 or N&(N-1) or not (0<core<box) or samples<64:
        raise ValueError('Gate requires power-of-two N>=16, 0<core<box, samples>=64')
    if perturbation_mode not in ('k1','k2') or tolerance<=0:
        raise ValueError('Invalid perturbation mode or numerical tolerance')
    x,t,L=centerline(2,3,b,samples,chirality='original')
    y,s,Lm=centerline(2,3,b,samples,chirality='mirror')
    rev=(-np.arange(samples))%samples
    x_m=x[rev].copy(); x_m[:,2]*=-1
    t_m=-t[rev].copy();t_m[:,2]*=-1
    exact_curve=bool(np.array_equal(y,x_m) and np.array_equal(s,t_m) and L==Lm)
    w0=torus_winding(x);wm=torus_winding(y)
    geometry_pass=bool(exact_curve and w0['valid_integer_winding'] and wm['valid_integer_winding']
       and w0['toroidal_winding']==2 and w0['poloidal_winding']==-3
       and wm['toroidal_winding']==-2 and wm['poloidal_winding']==-3
       and w0['signed_chirality_product']==-wm['signed_chirality_product'])

    f=EulerFFT(N,box)
    u0,u1,g0=base_components(f,2,3,b,core,samples,chirality='original')
    v0,v1,gm=base_components(f,2,3,b,core,samples,chirality='mirror')
    kick=perturbation(f,perturbation_mode,chirality='original')
    kick_m=perturbation(f,perturbation_mode,chirality='mirror')
    err0=_signed_rel(v0,polar_reflect_z(u0))
    err1=_signed_rel(v1,-polar_reflect_z(u1))
    errkick=_signed_rel(kick_m,polar_reflect_z(kick))
    # Oddness test is a true signed-field identity; does not imply stable twist.
    n=2
    errfull=_signed_rel(v0-n*v1,polar_reflect_z(u0+n*u1))
    parities={'baseline_polar_reflection_relative_linf':err0,
       'pitch_polar_reflection_odd_relative_linf':err1,
       'matched_n_to_minus_n_relative_linf':errfull,
       'matched_perturbation_polar_reflection_relative_linf':errkick}
    projection_pass=bool(max(parities.values())<tolerance)
    # This is a numerical sign/field-map gate, NOT a winding measurement.
    # A projected-vorticity field-line invariant needs a separate tracer,
    # topology classification, and convergence campaign.
    dynamics={'status':'NOT_EXECUTED', 'science_executed':False}
    if include_dynamics and geometry_pass and projection_pass:
        rows=[]
        for n_case in (0,2):
            orig=run_case(f,u0,u1,n_case,kick,1e-4,t_end,dt_max,.12,100)
            mirror=run_case(f,v0,v1,-n_case,kick_m,1e-4,t_end,dt_max,.12,100)
            if len(orig['times'])!=len(mirror['times']):
                maxdist=None;time_match=False
            else:
                time_match=bool(np.allclose(orig['times'],mirror['times'],atol=1e-13,rtol=0))
                maxdist=_signed_rel(np.array(mirror['distance']),np.array(orig['distance']))
            rows.append({'n_original':n_case,'n_mirror':-n_case,
               'observation_time_match':time_match,'distance_relative_linf':maxdist,
               'sigma_original':orig['fit']['sigma'],'sigma_mirror':mirror['fit']['sigma'],
               'energy_initial_original':orig['invariants_initial']['kinetic_energy'],
               'energy_initial_mirror':mirror['invariants_initial']['kinetic_energy'],
               'helicity_initial_original':orig['invariants_initial']['helicity'],
               'helicity_initial_mirror':mirror['invariants_initial']['helicity']})
        max_err=max(float(row['distance_relative_linf']) if row['distance_relative_linf'] is not None else math.inf for row in rows)
        fit_good=all(row['observation_time_match'] and row['sigma_original'] is not None and row['sigma_mirror'] is not None for row in rows)
        dynamics={'status':'PASS' if fit_good and max_err<max(tolerance,1e-9) else 'FAIL',
            'science_executed':False,'test_type':'small-grid numerical mirror regression, NOT science qualification',
            'max_distance_relative_error':max_err,'rows':rows}
    gate_pass=geometry_pass and projection_pass and (not include_dynamics or dynamics['status']=='PASS')
    return {'schema':GATE_SCHEMA,'version':'v0.3.12',
      'status':'PASS_SIGN_CONSISTENCY_ONLY' if gate_pass else 'FAIL_SIGN_CONSISTENCY',
      'geometric_gate':{'status':'PASS' if geometry_pass else 'FAIL','original':w0,'mirror':wm,
         'centerline_exact_mirror_and_reversal':exact_curve},
      'field_parity_gate':{'status':'PASS' if projection_pass else 'FAIL',
          'component_errors':parities,'relative_tolerance':tolerance,
          'original_geometry':g0,'mirror_geometry':gm},
      'optional_dynamics_mirror_gate':dynamics,
      'physical_vorticity_line_winding':{'status':'UNRESOLVED_NOT_MEASURED',
        'reason':'Geometric centerline winding and field parity do not establish projected-vorticity streamline winding.'},
      'falsifier_scientific_status':'UNRESOLVED',
      'interpretation':'Original n maps to mirror -n under z-reflection and reversed curve traversal. Delta sigma itself does not change sign.',
      'geometry_convention':'original (+2,-3), mirror (-2,-3), toroidal/poloidal angle atan2(z,r-1)',
      'config':{'N':N,'box':box,'core':core,'samples':samples,'b':b,
         'perturbation_mode':perturbation_mode,'include_dynamics':include_dynamics,'t_end':t_end,'dt_max':dt_max}}
