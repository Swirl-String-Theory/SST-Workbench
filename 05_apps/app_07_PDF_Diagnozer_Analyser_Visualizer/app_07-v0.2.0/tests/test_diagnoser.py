from pathlib import Path
import csv,hashlib,io,json,sys,zipfile
import numpy as np
import pytest
from euler_diagnoser.ingest import gather,read_path,cohorts,read_field_csvs
from euler_diagnoser.field_audit import audit
from euler_diagnoser.cli import DEFAULT_SEED,make_report

ROOT=Path(__file__).resolve().parents[1]

def test_exact_nominal_ruban_4096():
    p=np.loadtxt(DEFAULT_SEED)
    t=2*np.pi*np.arange(4096)/4096;b=77/500
    x=np.column_stack(((1+b*np.sin(3*t))*np.cos(2*t),(1+b*np.sin(3*t))*np.sin(2*t),b*np.cos(3*t)))
    assert p.shape==(4096,3)
    assert np.array_equal(p,x)
    assert hashlib.sha256(DEFAULT_SEED.read_bytes()).hexdigest()=='6cf50e8b59559f43180eb800ef297ad4be52481830d0231face10a0356349049'

def test_report_only_36_runs_no_npz():
    r,e=gather([ROOT/'examples/input_report_only.zip'])
    assert not e
    assert len(r)==36
    assert sum(v.completed for v in r)==25
    assert sum(v.n==196 for v in r)==1
    assert all(v.metadata_only for v in r)
    assert len(cohorts(r))>=2

def test_missing_source_failclosed(tmp_path):
    rr,errors=gather([tmp_path/'does_not_exist.zip'])
    assert not rr and errors and 'MISSING_SOURCE' in errors[0]

def make_sample_zip(tmp_path,name,backend,offset=0.0):
    n=8
    conf={'preset':'Ruban T(2,3) B0=77/500','backend':backend,'grid':n,'box':6.,'sigma':0.4,'circulation':1.,'density':1.,'dt_cap':0.001,'final_time':.001}
    led={'run_status':'COMPLETED_EXPLORATORY','backend_actual':backend,'actual_time':.001,'initial_projection_relative_change':0.01}
    proc={'geometry_sha256':{'seed.xyz':'abc'}}
    a=np.zeros((3,n,n,n),dtype='float32');a[0,:,:,:]=1+offset
    buf=io.BytesIO();np.savez_compressed(buf,omega=a,velocity=a,t=np.array(.001),box=np.array(6.))
    dest=tmp_path/(name+'.zip')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for f,data in [('config.json',conf),('result_ledger.json',led),('provenance.json',proc),('diagnostics.json',[{'time':0,'energy_omega_dot_A':1.,'energy_u2_inside_box':1.}])]:
            z.writestr(name+'/'+f,json.dumps(data))
        z.writestr(name+'/field_step_00001.npz',buf.getvalue())
    return dest

def test_field_pair_parity_local_npz(tmp_path):
    a=make_sample_zip(tmp_path,'cpu_001','numpy',0)
    b=make_sample_zip(tmp_path,'xpu_001','xpu',1e-4)
    runs,errors=gather([a,b]);assert not errors
    spatial,parity,errors=audit([a,b],runs,tmp_path/'audit',max_grid=16,max_pairs=5)
    assert not errors
    assert not spatial
    assert len(parity)==1
    assert parity[0]['omega']>0 and parity[0]['omega']<2e-4
    assert (tmp_path/'audit/locally_computed_backend_parity.csv').is_file()

def test_source_reader_handles_unrelated_zip(tmp_path):
    p=tmp_path/'arbitrary.zip'
    with zipfile.ZipFile(p,'w') as z:z.writestr('data/notes.txt','not Euler data')
    rr,error=read_path(p);assert rr==[] and error is None

def test_demo_latex_source_and_summary(tmp_path):
    result=make_report([ROOT/'examples/input_report_only.zip'],tmp_path/'report',engine='none',quiet=True)
    tex=Path(result['report_tex']).read_text()
    assert '77}{500' in tex
    assert 'Initial reconstruction change' in tex
    assert 'Matched group' in tex
    assert (tmp_path/'report/run_inventory.csv').is_file()
    assert not (tmp_path/'report/report.pdf').is_file()
    assert Path(result['report_only_zip']).is_file()
    with zipfile.ZipFile(result['report_only_zip']) as z:
        assert 'report.tex' in z.namelist()
        assert 'figures/seed_3d_equal_xyz.png' in z.namelist()
        assert not any(n.endswith('.npz') for n in z.namelist())

def test_fieldcsv_schema(tmp_path):
    p=tmp_path/'pair.csv';p.write_text('t,coarse,fine,omega,velocity\n0.006,48,64,0.01,0.02\n')
    q,r,e=read_field_csvs([p]);assert len(q)==1 and not r and not e

def test_fp32_config_roundtrip_does_not_spuriously_split_cohort():
    from euler_diagnoser.ingest import Run
    cfg={'preset':'Ruban T(2,3) B0=77/500','grid':24,'box':6.,'sigma':.4,'dt_cap':.003,'final_time':.006,'circulation':1.,'density':1.}
    a=Run('a','a',cfg,{'run_status':'COMPLETED_EXPLORATORY','actual_time':.006},{'geometry_sha256':{'seed':'A'}},[])
    b=Run('b','b',{**cfg,'sigma':np.float32(.4).item(),'dt_cap':np.float32(.003).item(),'final_time':np.float32(.006).item()},
          {'run_status':'COMPLETED_EXPLORATORY','actual_time':.006},{'geometry_sha256':{'seed':'A'}},[])
    assert a.physical_key==b.physical_key
