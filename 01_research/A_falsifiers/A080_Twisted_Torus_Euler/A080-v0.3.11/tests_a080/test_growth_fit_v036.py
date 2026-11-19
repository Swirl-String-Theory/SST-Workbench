"""Scientific measurement regression: independent of CPU/GPU selection."""
from __future__ import annotations
import json,math,zipfile
import numpy as np
import pytest
from experiment.growth_fit import fit_growth,legacy_fit_growth,CONTRACT_SHA256,GRID_FRACTIONS
from reanalyse_growth_archives import inspect_archive


def _curve(dt,sigma=.0012,T=.035):
    t=np.linspace(0,T,round(T/dt)+1)
    return t,np.exp(sigma*t)*1e-4


def test_fixed_grid_independent_of_dt_and_exact_exponential():
    x=[]
    for dt in (.0035,.00175,.000875):
        t,d=_curve(dt,.001234)
        f=fit_growth(t,d,t_end=.035)
        assert f['status']=='FIXED_GRID_DIAGNOSTIC_VALID'
        assert f['sigma']==pytest.approx(.001234,rel=2e-9,abs=2e-12)
        assert f['normalized_time_grid']==list(GRID_FRACTIONS)
        x.append(f['time_grid'])
    assert x[0]==x[1]==x[2]


def test_sparse_five_step_run_has_only_candidate_not_primary():
    t,d=_curve(.007)
    f=fit_growth(t,d,t_end=.035)
    assert f['status']=='UNQUALIFIED'
    assert f['reason']=='INSUFFICIENT_ACTUAL_OBSERVATIONS'
    assert f['actual_points_in_window']==3
    assert f['sigma'] is None
    assert f['sigma_sparse_diagnostic']==pytest.approx(.0012,rel=2e-9)
    assert math.isfinite(f['legacy_step_fit']['sigma'])


def test_nonuniform_raw_time_samples_with_same_underlying_curve():
    regular,_=_curve(.0035,T=.035)
    irregular=np.array([0.,.004,.0075,.0109,.0141,.0179,.0212,.0245,.0279,.0316,.035])
    fits=[]
    for t in (regular,irregular):
        d=1e-4*np.exp(.017*t)
        f=fit_growth(t,d,t_end=.035)
        assert f['status']=='FIXED_GRID_DIAGNOSTIC_VALID'
        fits.append(f)
    assert fits[0]['time_grid']==fits[1]['time_grid']
    assert abs(fits[0]['sigma']-fits[1]['sigma'])<1e-11


def test_nonpositive_duplicate_incomplete_nonfinite_failed_closed():
    t,d=_curve(.0035)
    for tm,dm,reason in ((np.r_[t[:5],t[4],t[6:]],d,'NONFINITE_NONPOSITIVE_OR_NONMONOTONE'),
                         (t,np.zeros_like(d),'NONFINITE_NONPOSITIVE_OR_NONMONOTONE'),
                         (t,d*float('nan'),'NONFINITE_NONPOSITIVE_OR_NONMONOTONE')):
        assert fit_growth(tm,dm,t_end=.035)['reason']==reason
    assert fit_growth(t,d,t_end=.05)['reason']=='INCOMPLETE_PHYSICAL_FINAL_TIME'


def test_tiny_growth_yields_near_zero_without_artificial_precision():
    t=np.linspace(0,.035,21);d=np.ones_like(t)*1e-4
    f=fit_growth(t,d,t_end=.035)
    assert f['status']=='FIXED_GRID_DIAGNOSTIC_VALID'
    assert f['sigma']==0.
    assert f['fit_r2'] is None


def test_contract_and_provenance_same_for_all_primary_paths():
    from pathlib import Path
    root=Path(__file__).parents[1]
    assert len(CONTRACT_SHA256)==64
    for name in ('euler_cpp.py','euler_twist.py','euler_gpu.py','gpu_precision_lanes.py'):
        txt=(root/'experiment'/name).read_text(encoding='utf8')
        assert 'fit_growth' in txt
    assert 'fit_growth(times,distances,t_end=float(cfg[\'t_end\']))' in (root/'experiment'/'gpu_precision_lanes.py').read_text()


def test_replay_preserves_original_evidence(tmp_path):
    def make(nsteps):
        t=np.linspace(0,.035,nsteps+1)
        data={'executed':True,'actual_backend':'test_device','device_name':'TEST CPU MOCK NOT SCIENCE',
              'provider':'cuda','precision':'float64','physical_final_time':.035,
              'results':[{'n':n,'times':t.tolist(),'distance':(.0001*np.exp((.001+n*1e-5)*t)).tolist(),
                          'fit':{'sigma':999.,'fit_r2':0}} for n in [0,2]]}
        p=tmp_path/f'source_{nsteps}.zip'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('GPU_EXECUTION.json',json.dumps(data));z.writestr('CAMPAIGN_CONFIG.json',json.dumps({'N':32,'dt_max':.035/nsteps,'t_end':.035}))
        return p
    sparse=inspect_archive(make(5))
    valid=inspect_archive(make(10))
    assert sparse['rows'][1]['delta_sigma_qualified_diagnostic'] is None
    assert valid['rows'][1]['delta_sigma_qualified_diagnostic']==pytest.approx(2e-5,abs=1e-11)
    assert valid['rows'][1]['old_fit_preserved']['sigma']==999.
    assert sparse['source_archive_sha256']!=valid['source_archive_sha256']
