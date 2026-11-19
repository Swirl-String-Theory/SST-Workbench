"""A080-v0.3.7: fail closed on mismatched physical inputs and observation schedules."""
import copy,json,zipfile
import numpy as np
import pytest
from compare_growth_runs_v037 import read_run,compare

def make(tmp_path,name,dt,device='cuda',N=32,core=.25):
    t=np.linspace(0,.035,round(.035/dt)+1)
    e={'executed':True,'actual_backend':'torch_cuda_fp64' if device=='cuda' else 'torch_xpu_dd32_research',
       'provider':device,'precision':'float64' if device=='cuda' else 'dd32-fp32x2',
       'physical_final_time':.035,'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
       'results':[{'n':n,'steps':len(t)-1,'t_end':.035,'times':t.tolist(),
                   'distance':(1e-4*np.exp((.002+n*0.00008)*t)).tolist(),
                   'fit':{'sigma':9e9}} for n in (0,2)]}
    cfg={'N':N,'core':core,'box':5.,'epsilon':1e-4,'samples':256,'t_end':.035,'dt_max':dt,'n_values':[0,2]}
    p=tmp_path/name
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('CAMPAIGN_CONFIG.json',json.dumps(cfg))
        z.writestr('GPU_EXECUTION.json',json.dumps(e))
    return read_run(p)

def test_identical_actual_times_with_dt_refinement(tmp_path):
    x=make(tmp_path,'a.zip',.0035);y=make(tmp_path,'b.zip',.00175)
    result=compare(x,y)
    assert result['status']=='COMMON_REAL_OBSERVATION_CLOCK_DIAGNOSTIC_VALID'
    assert result['physical_science_status']=='UNRESOLVED'
    assert result['rows'][1]['delta_sigma_a']==pytest.approx(.00016,abs=1e-11)
    assert result['rows'][1]['delta_sigma_b']==pytest.approx(.00016,abs=1e-11)
    assert result['rows'][1]['actual_time_indices_a']!=result['rows'][1]['actual_time_indices_b']

def test_mismatched_physical_parameters_and_precision_fail_closed(tmp_path):
    x=make(tmp_path,'a.zip',.0035)
    y=make(tmp_path,'b.zip',.00175,core=.12)
    with pytest.raises(ValueError,match='PHYSICAL_CONFIG'):compare(x,y)
    z=make(tmp_path,'c.zip',.00175,device='intel')
    with pytest.raises(ValueError,match='TEMPORAL_BACKEND'):compare(x,z)
    with pytest.raises(ValueError,match='BACKEND_DT'):compare(x,z,mode='backend')

def test_backend_comparison_at_identical_dt(tmp_path):
    x=make(tmp_path,'a.zip',.0035,device='cuda');y=make(tmp_path,'b.zip',.0035,device='intel')
    assert compare(x,y,mode='backend')['mode']=='backend'

def test_old_five_step_archive_rejected_as_primary(tmp_path):
    p=tmp_path/'sparse.zip';t=np.linspace(0,.035,6)
    ev={'executed':True,'provider':'cuda','actual_backend':'torch_cuda_fp64','precision':'float64','physical_final_time':.035,
       'results':[{'n':n,'steps':5,'t_end':.035,'times':t.tolist(),'distance':(1e-4*np.exp(.01*t)).tolist()} for n in (0,2)]}
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('CAMPAIGN_CONFIG.json',json.dumps({'t_end':.035,'dt_max':.007}))
        z.writestr('GPU_EXECUTION.json',json.dumps(ev))
    with pytest.raises(ValueError,match='MISSING_REAL_OBSERVATION_CLOCK'):read_run(p)
