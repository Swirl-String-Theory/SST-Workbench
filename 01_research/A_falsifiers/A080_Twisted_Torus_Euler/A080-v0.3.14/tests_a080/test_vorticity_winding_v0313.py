"""A080-v0.3.13 actual projected vorticity-line tracer regressions.

Unit tests verify algorithm, fail-closed behavior and packaging. Numerical
small-grid test is research DIAGNOSTIC, not experimental/GPU science PASS.
"""
import hashlib,json,math,subprocess,sys,zipfile
from pathlib import Path
import numpy as np
import pytest
from experiment.vorticity_winding_gate import (
    CenterlineCoordinates,PeriodicGridVorticity,actual_projected_vorticity,
    rk4_unit,trace_configuration,trace_line)
from experiment.euler_twist import EulerFFT,base_components,centerline
from run_vorticity_winding_gate import ROOT,make_config,args_parser

@pytest.mark.parametrize('integer',[-2,-1,0,1,2])
def test_manufactured_straight_periodic_axial_twist(integer):
    """Analytic divergence-free swirl in straight tube: dtheta/dz = n.

    Axial coordinate z runs from 0 to 2pi: exact winding n. This is a
    manufactured ODE control, NOT a trefoil Euler science computation.
    """
    def field(x):
        r2=x[0]*x[0]+x[1]*x[1]
        a=.2;factor=math.exp(-r2/a**2)
        return np.array([-integer*x[1]*factor,integer*x[0]*factor,factor])
    z_target=2*math.pi; x=np.array([.12,0.,0.]); old_theta=0.;total=0.
    for j in range(2500):
        if x[2]>=z_target:break
        xnew=rk4_unit(field,x,.015)
        th=math.atan2(xnew[1],xnew[0])
        delta=math.atan2(math.sin(th-old_theta),math.cos(th-old_theta))
        zfraction=min(1.,(z_target-x[2])/(xnew[2]-x[2])) if xnew[2]>z_target else 1.
        total+=delta*zfraction
        old_theta=th;x=xnew
    else:pytest.fail('manufactured analytic line did not complete')
    assert total/(2*math.pi)==pytest.approx(integer,abs=.006)

def test_centerline_periodic_normal_frame_at_seam():
    X,T,_=centerline(samples=256)
    c=CenterlineCoordinates(X,T)
    loc=c.locate(X[0]+.065*np.array([1.,0.,0.]))
    assert np.isfinite(loc['theta']) and loc['radius']>0
    assert np.linalg.norm(loc['e1'])==pytest.approx(1.,abs=1e-12)
    assert np.dot(loc['T'],loc['e1'])==pytest.approx(0.,abs=1e-12)
    assert c.L>10

def test_exact_projected_initial_curl_is_divergence_free():
    f=EulerFFT(16,5.)
    u0,u1,_=base_components(f,2,3,.154,.25,128)
    w=actual_projected_vorticity(f,u0+2*u1)
    kh=f.fft(w)
    div=f.ifft(1j*np.sum(f.K*kh,axis=-1))
    assert np.max(np.abs(div))<1e-11
    assert w.shape==(16,16,16,3)

def test_zero_vorticity_fails_without_fake_zero_winding():
    X,T,_=centerline(samples=128)
    c=CenterlineCoordinates(X,T)
    class Zero:
        max_norm=1.
        def __call__(self,pos):return np.zeros(3)
    t=c.T[0];er=np.array([1.,0.,0.]);er-=t*np.dot(er,t);er/=np.linalg.norm(er)
    r=trace_line(Zero(),c,X[0]+.05*er,passes=1,step=.01,core=.12)
    assert r['status'].startswith('UNRESOLVED_')
    assert r['rotation_per_centerline_circuit'] is None
    assert r['closed_one_pass_at_5pct_core'] is False

def test_periodic_cubic_interpolation_of_constant_vector():
    field=np.zeros((16,16,16,3),dtype=float);field[:]=[2.,-1.,4.]
    f=PeriodicGridVorticity(field,box=3.2,order=3)
    for p in ([0,0,0],[1.7,0.2,-1.8],[-2.1,7.3,3.1]):
        assert f(p)==pytest.approx([2.,-1.,4.],abs=2e-12)

def test_small_grid_postprojected_winding_not_rounded_to_n():
    # N=32 is underresolved: it must not fake the input integer n.
    r=trace_configuration(N=32,box=3.2,core=.12,samples=256,n_values=(0,1),
        seed_angles=2,seed_radius_fractions=(.45,),passes=1,interp_order=3)
    assert r['schema']=='A080-PROJECTED-VORTICITY-WINDING-GATE-1'
    assert r['status']=='FINITE_PASS_PROJECTED_VORTICITY_MEASURED'
    assert r['certified_integer_fieldline_winding'] is False
    f=r['fields'][1]
    assert f['successful_seeds']==2
    assert 0.5<f['relative_to_n0']<.95 # deliberately not n=1
    assert f['closed_orbit_seed_count_5pct_core']<=f['total_seeds']

def test_mirror_oddness_of_measured_rotation_number():
    kwargs=dict(N=32,box=3.2,core=.12,samples=256,seed_angles=2,
        seed_radius_fractions=(.45,),passes=1,interp_order=3)
    a=trace_configuration(**kwargs,chirality='original',n_values=(0,1))
    b=trace_configuration(**kwargs,chirality='mirror',n_values=(0,-1))
    assert a['status']==b['status']=='FINITE_PASS_PROJECTED_VORTICITY_MEASURED'
    assert abs(a['fields'][1]['relative_to_n0']+b['fields'][1]['relative_to_n0'])<.05

def test_launcher_input_validation_and_no_gpu_labels():
    cfg=make_config(args_parser(['--N','32','--n-values','0,+1','--seed-angles','2',
        '--seed-radii','0.45','--passes','1']))
    assert cfg['n_values']==[0,1] and cfg['seed_radius_fractions']==(.45,)
    with pytest.raises(ValueError,match='allow-expensive'):
        make_config(args_parser(['--N','256']))
    from run_native_sycl_dd32 import parse
    a=parse(['--with-winding-gate','--N','16'])
    assert a.with_winding_gate and a.winding_passes==2


def test_package_report_generation_fail_closed(tmp_path):
    # This invokes the real framework TeX publication from a synthetic
    # UNRESOLVED receipt, without labeling any hardware as executed.
    from fieldline_report import publish_winding_report
    from run_vorticity_winding_gate import save
    folder=tmp_path/'fake-outputs';folder.mkdir()
    cfg={'N':16,'box':5,'core':.25,'chirality':'original','n_values':[0],
      'seed_angles':2,'seed_radius_fractions':[.45],'passes':1,'interp_order':1}
    save(folder/'CAMPAIGN_CONFIG.json',cfg)
    fake={'status':'UNRESOLVED_INCOMPLETE_FIELDLINES','fields':[],
          'evidence_sha256':hashlib.sha256(b'not-science').hexdigest()}
    rc=publish_winding_report(ROOT,folder,'v0.3.13',folder.name,{},fake)
    try:
        assert rc['science_qualified'] is False
        assert rc['framework_native_worker_attested'] is False
        assert (folder/'REPORT.pdf').read_bytes().startswith(b'%PDF-')
        assert rc['report_pdf_sha256']==hashlib.sha256((folder/'REPORT.pdf').read_bytes()).hexdigest()
        assert (folder/'report/AUTO_RESULTS.tex').is_file()
        assert (folder/'report/FALSIFIER_REPORT.tex').is_file()
    finally:(tmp_path/rc['sidecar']).unlink(missing_ok=True)

def test_archived_comparator_spatial_and_bad_sidecar(tmp_path):
    from compare_vorticity_winding_runs import load,compare
    from experiment.vorticity_winding_gate import digest
    def archive(folder,N,number):
        folder.mkdir()
        cfg={'N':N,'box':3.2,'core':.12,'samples':512,'chirality':'original',
             'n_values':[0,1],'seed_angles':2,'seed_radius_fractions':[.45],
             'passes':2,'step_fraction':.25,'interp_order':3,'max_steps':18000}
        r={'schema':'A080-PROJECTED-VORTICITY-WINDING-GATE-1',
           'status':'FINITE_PASS_PROJECTED_VORTICITY_MEASURED','configuration':{
            **cfg,'interpolation_order':cfg.pop('interp_order'),'step_length':.012 if N==32 else .006},
           'fields':[{'n':0,'rotation_median':.1,'relative_to_n0':0.,'successful_seeds':2,'total_seeds':2},
                     {'n':1,'rotation_median':.1+number,'relative_to_n0':number,'successful_seeds':2,'total_seeds':2}]}
        r['evidence_sha256']=digest(r)
        cfg['interp_order']=3
        (folder/'VORTICITY_WINDING_GATE.json').write_text(json.dumps(r))
        (folder/'CAMPAIGN_CONFIG.json').write_text(json.dumps(cfg))
        files=[{'path':p.name,'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
           for p in folder.iterdir()]
        (folder/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':files}))
        path=tmp_path/(folder.name+'.zip')
        with zipfile.ZipFile(path,'w') as z:
            for p in folder.iterdir():z.write(p,p.name)
        Path(str(path)+'.sha256').write_text(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name+'\n')
        return path
    a=archive(tmp_path/'a',32,.90)
    b=archive(tmp_path/'b',64,.99)
    out=compare(load(a),load(b),'spatial',.1)
    assert out['status']=='PASS_NUMERICAL_DIAGNOSTIC_ONLY'
    assert out['science_certified'] is False
    assert out['maximum_absolute_winding_difference_in_turns']==pytest.approx(.09)
    with pytest.raises(ValueError,match='NO_CONTROLLED_VARIABLE_CHANGE'):
        compare(load(a),load(a),'spatial')
    Path(str(a)+'.sha256').write_text('a'*64+'  '+a.name+'\n')
    with pytest.raises(RuntimeError,match='INVALID_EXTERNAL_SHA256'):load(a)
