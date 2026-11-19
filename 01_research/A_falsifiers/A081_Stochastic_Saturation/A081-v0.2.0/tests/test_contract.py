import json
from pathlib import Path
import numpy as np
import pytest
from src.analysis import polygon_length, model_exp, model_selection,events_from_trajectory,verify_provider_run,InvalidEvidence
from src.contract import checked_sources

def test_reference_formula_limits():
    t=np.array([0.,.5,10.]); y=model_exp(t,2.,1.)
    assert y[0]==0 and 0<y[1]<2 and np.isclose(y[-1],2.,atol=1e-4)

def test_length_translation_invariant():
    a=np.column_stack([np.cos(np.linspace(0,2*np.pi,64,endpoint=False)),
           np.sin(np.linspace(0,2*np.pi,64,endpoint=False)),np.zeros(64)])
    assert np.isclose(polygon_length(a),polygon_length(a+[3,2,1]))

def test_fits_synthetic_saturation():
    t=np.linspace(0.,20.,61);q=model_exp(t,.3,2.)
    res=model_selection(t,q)
    assert res['best_aicc']=='exponential' and res['exponential_beats_controls']

def test_fits_nonmonotone_quadratic():
    t=np.linspace(0,2.,61);q=.04*t*t-.05*t
    res=model_selection(t,q)
    assert res['best_aicc']=='quadratic'

def test_insufficient_samples_not_pass():
    t=np.array([0,.01,.02]);q=model_exp(t,.1,.03)
    assert model_selection(t,q)['status']=='INCONCLUSIVE'

def test_events_no_fabrication():
    n=64;u=np.arange(n)*2*np.pi/n
    ring=np.stack([np.cos(u),np.sin(u),np.zeros(n)],axis=-1)
    x=np.array([ring+[0,0,j*.1] for j in range(20)])
    assert events_from_trajectory(x)['count']==0

def test_external_missing_source_blocks(tmp_path):
    with pytest.raises(FileNotFoundError):checked_sources(tmp_path,tmp_path)

def test_reject_forged_gpu_manifest(tmp_path):
    (tmp_path/'RUN_MANIFEST.json').write_text(json.dumps({'provider':'a075','case':'ruban','schema':'SST-EULER-XPU-TRAJECTORY-1','actual_xpu_run':False}))
    (tmp_path/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':{'bogus':'deadbeef'}}))
    with pytest.raises(InvalidEvidence):verify_provider_run(tmp_path,'arc')
