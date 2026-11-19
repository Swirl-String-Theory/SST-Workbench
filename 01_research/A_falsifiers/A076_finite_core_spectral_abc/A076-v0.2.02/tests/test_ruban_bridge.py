"""Mathematical self-checks only; not evidence of physics."""
import math
import numpy as np
from experiment.ruban_bridge import (trefoil,compatibility,rigid_fit,scan_seed,
                                      RUBAN_B0,RUBAN_LAMBDA,RUBAN_DELTA)
from experiment.q_zoom import separation,summarise_brackets,growth_brackets

def test_ruban_history_and_distinct_q():
    assert RUBAN_B0 == 77/500
    assert math.isclose(RUBAN_LAMBDA,1.4+math.log(200)/2,rel_tol=1e-15)
    assert RUBAN_DELTA==.05
    g=compatibility(2.52)
    assert not g['bounding_envelope_separation_certified']
    assert g['actual_filament_intersection']=='NOT_TESTED'
    assert math.isclose(g['min_q_for_nonoverlap_sufficient'],3.832113622199844,abs_tol=1e-12)

def test_analytic_seed_hash_and_finite_residual():
    x=trefoil(64);assert x.shape==(64,3)
    assert np.isfinite(x).all()
    out=scan_seed(n=64,b_values=[.15,RUBAN_B0,.16],temporal=True)
    assert len({r['seed_sha256'] for r in out['scan']})==3
    assert all(0<=r['normal_relative_residual']<1 for r in out['scan'])
    assert all(math.isfinite(r['time_step_diagnostic']['relative_error']) for r in out['scan'])

def test_rigid_fit_removes_exact_rigid_motion():
    p=trefoil(64)
    omega=np.array([.2,-.3,.5])
    u=np.cross(np.tile(omega,(len(p),1)),p-p.mean(axis=0))+np.array([.1,.4,.2])
    assert rigid_fit(p,u)['normal_relative_residual']<1e-12

def test_zoom_intervals_not_pseudo_precision():
    assert separation([2.51,2.515],[2.512,2.517])==0
    records={str(n):{'status':'MEASURED','refined_brackets':[[2.51,2.5125]]} for n in (96,128,160,192)}
    assert summarise_brackets(records)['status']=='CONVERGENT_BRACKET_DIAGNOSTIC_ONLY'
    records['192']['refined_brackets']=[[2.530,2.5325]]
    assert summarise_brackets(records)['status']=='NOT_CONVERGED'

def test_growth_candidate_detection_quality():
    r={'candidates':[{'kind':'fourier_sector_growth_transition','dominant_abs_m':2,
       'q_bracket':[2.51,2.52],'quality_gate':True,'overlap':0.99}]}
    assert growth_brackets(r)==[(2.51,2.52)]
    r['candidates'][0]['quality_gate']=False
    assert growth_brackets(r)==[]
