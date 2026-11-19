"""A080-v0.3.12: deterministic geometric chirality and projected velocity parity."""
import hashlib,json,subprocess,sys
from pathlib import Path
import numpy as np
import pytest
from experiment.euler_twist import (EulerFFT,centerline,torus_winding,polar_reflect_z,base_components,perturbation)
from experiment.chirality_sign_gate import check_chirality_sign
from precision_report import ROOT,_framework_report_module,_auto_result_tex


def test_torus_winding_old_handedness_and_true_mirror():
    a,t,L=centerline(2,3,.154,256)
    m,s,Lm=centerline(2,3,.154,256,chirality='mirror')
    wa,wm=torus_winding(a),torus_winding(m)
    assert wa['toroidal_winding']==2 and wa['poloidal_winding']==-3
    assert wm['toroidal_winding']==-2 and wm['poloidal_winding']==-3
    assert wa['signed_chirality_product']==-wm['signed_chirality_product']
    idx=(-np.arange(256))%256
    ref=a[idx].copy();ref[:,2]*=-1
    tref=-t[idx].copy();tref[:,2]*=-1
    assert np.array_equal(m,ref) and np.array_equal(s,tref) and L==Lm


def test_mirror_polar_involution():
    x=np.random.default_rng(4).normal(size=(16,16,16,3))
    assert np.array_equal(polar_reflect_z(polar_reflect_z(x)),x)
    with pytest.raises(ValueError):polar_reflect_z(x[...,0])


def test_old_original_centerline_not_modified():
    # Immutable numerical convention: original branch exactly reuses historical formula.
    x,_,_=centerline(2,3,.154,256)
    u=np.arctan2(x[:,1],x[:,0])/2
    assert x.shape==(256,3)
    assert x[0,0]==pytest.approx(1.,abs=1e-14)
    assert x[0,1]==pytest.approx(0.,abs=1e-14)
    assert x[0,2]==pytest.approx(.154,abs=1e-14)


def test_field_and_kick_parity():
    r=check_chirality_sign(N=16,samples=256)
    assert r['status']=='PASS_SIGN_CONSISTENCY_ONLY'
    assert r['field_parity_gate']['status']=='PASS'
    assert max(r['field_parity_gate']['component_errors'].values())<5e-12
    assert r['physical_vorticity_line_winding']['status']=='UNRESOLVED_NOT_MEASURED'
    assert r['optional_dynamics_mirror_gate']['status']=='NOT_EXECUTED'


def test_geometry_field_gate_with_independent_k2():
    r=check_chirality_sign(N=16,box=3.2,core=.12,samples=256,perturbation_mode='k2')
    assert r['status']=='PASS_SIGN_CONSISTENCY_ONLY'


def test_short_euler_mirror_equivalence():
    r=check_chirality_sign(N=16,samples=256,include_dynamics=True,t_end=.007,dt_max=.001)
    assert r['optional_dynamics_mirror_gate']['status']=='PASS'
    assert r['optional_dynamics_mirror_gate']['max_distance_relative_error']<1e-9
    assert [(v['n_original'],v['n_mirror']) for v in r['optional_dynamics_mirror_gate']['rows']]==[(0,0),(2,-2)]


def test_gate_exposes_mismatch_without_false_pass(monkeypatch):
    import experiment.chirality_sign_gate as g
    original=g.base_components
    def broken(fft,p,q,b,core,samples,*,chirality='original'):
        u0,u1,info=original(fft,p,q,b,core,samples,chirality=chirality)
        if chirality=='mirror':u1=u1*1.01
        return u0,u1,info
    monkeypatch.setattr(g,'base_components',broken)
    r=g.check_chirality_sign(N=16,samples=256)
    assert r['status']=='FAIL_SIGN_CONSISTENCY'
    assert r['field_parity_gate']['status']=='FAIL'


def test_mirror_native_input_cli_is_explicit():
    from run_native_sycl_dd32 import parse,check,initial
    original=parse(['--N','16']);mirror=parse(['--N','16','--chirality','mirror'])
    assert original.chirality=='original' and mirror.chirality=='mirror'
    assert check(mirror)==[0,2]
    cfg=json.loads((ROOT/'configs/full_protocol.json').read_text('utf8'))
    cfg.update(N=16,box=5.,core=.25,samples=256,epsilon=1e-4)
    cfg['chirality']='original';a,_=initial(cfg)
    cfg['chirality']='mirror';b,info=initial(cfg)
    assert a.shape==b.shape and not np.array_equal(a,b)
    assert info['torus_winding']['signed_chirality_product']==6


def test_gate_cli_json_create_only(tmp_path):
    p=tmp_path/'chirality.json'
    cmd=[sys.executable,str(ROOT/'run_chirality_sign_gate.py'),'--N','16','--output',str(p)]
    r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=40)
    assert r.returncode==0,r.stderr
    data=json.loads(p.read_text('utf8'))
    assert data['status']=='PASS_SIGN_CONSISTENCY_ONLY'
    assert len(data['gate_source_sha256'])==64
    r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=40)
    assert r.returncode!=0 and 'must not be overwritten' in r.stderr


def test_report_contains_chirality_gate_without_physics_certification(tmp_path):
    d=tmp_path/'out';d.mkdir()
    (d/'CAMPAIGN_CONFIG.json').write_text(json.dumps({'N':16,'box':5,'core':.25,'t_end':.035,'n_values':[0,-2],
        'chirality':'mirror','perturbation_mode':'k2'}))
    (d/'PROVENANCE.json').write_text(json.dumps({'version':'v0.3.12','provider':'intel','precision':'dd32'}))
    (d/'CHIRALITY_SIGN_GATE.json').write_text(json.dumps({'status':'PASS_SIGN_CONSISTENCY_ONLY',
        'physical_vorticity_line_winding':{'status':'UNRESOLVED_NOT_MEASURED'}}))
    tex=_auto_result_tex(ROOT,d,'v0.3.12',_framework_report_module(ROOT))
    assert 'PASS\\_\\allowbreak{}SIGN' in tex
    assert 'UNRESOLVED\\_\\allowbreak{}NOT' in tex
    assert 'n$ in the original pairs with $-n$' in tex
    assert 'NOT SCIENTIFICALLY QUALIFIED' in tex
