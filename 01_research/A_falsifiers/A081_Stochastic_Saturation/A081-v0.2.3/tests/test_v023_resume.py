"""v0.2.3 focused regression: --allow-large + evidence-only resume, no GPU."""
import hashlib
import io
import json
import zipfile
from pathlib import Path
import numpy as np
import pytest
from src.suite import Scenario,scenarios
from src.workflow import command_cpu
from src.resume import read_verified_prior, validate_prior_contract, reuse_from_archive
from src.analysis import InvalidEvidence


def test_cpu_large_flag_only_after_cost_confirmation():
    a075=Path('a075');dest=Path('dest')
    for n in (32,64,96):
        sc=Scenario('x','spatial',n,0.06,0.002,64,0.42,10.)
        assert '--allow-large' not in command_cpu(sc,a075,dest,confirmed_cost=True)
        assert '--allow-large' not in command_cpu(sc,a075,dest,confirmed_cost=False)
    sc=Scenario('x','spatial',128,0.06,0.002,64,0.42,10.)
    assert command_cpu(sc,a075,dest,confirmed_cost=True).count('--allow-large')==1
    with pytest.raises(ValueError,match='CONFIRM_COST'):
        command_cpu(sc,a075,dest,confirmed_cost=False)
    hi=Scenario('x','spatial',512,0.06,0.002,128,0.42,10.)
    assert '--allow-large' in command_cpu(hi,a075,dest,confirmed_cost=True)


def fake_sources():
    return {'generator':{'resolver/run.py':'a'*64},'a075':{'experiment/euler3d.py':'b'*64},
            'framework':{'version':'1.1.2','verified_files':163,'package_manifest_sha256':'c'*64},
            'ruban_seed':{'sha256':'d'*64,'points':2048}}


def test_resume_rejects_wrong_source_or_scenario():
    run=scenarios('convergence')
    prev={'suite':'convergence','gpu_requested':'arc',
          'source':fake_sources(),
          'scenarios_requested':[s.to_dict() for s in run], 'scenarios':{}}
    validate_prior_contract(prev,fake_sources(),'convergence','arc',run)
    with pytest.raises(InvalidEvidence,match='GPU'):
        validate_prior_contract(prev,fake_sources(),'convergence','cuda',run)
    mismatch=fake_sources();mismatch['ruban_seed']['sha256']='X'*64
    with pytest.raises(InvalidEvidence,match='SOURCE'):
        validate_prior_contract(prev,mismatch,'convergence','arc',run)
    prev['scenarios_requested'][0]['grid']=77
    with pytest.raises(InvalidEvidence,match='CONFIG'):
        validate_prior_contract(prev,fake_sources(),'convergence','arc',run)


def test_resume_sidecar_rejects_corrupted_archive(tmp_path):
    p=tmp_path/'old.zip'
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('20261112T074025630346Z/result_ledger.json','{}')
    with pytest.raises(InvalidEvidence,match='SIDECAR'):
        read_verified_prior(p)
    (tmp_path/'old.zip.sha256').write_text('0'*64+'  old.zip\n')
    with pytest.raises(InvalidEvidence,match='HASH_MISMATCH'):
        read_verified_prior(p)


def _make_fake_backend_zip(tmp_path):
    sc=scenarios('convergence')[0]
    source=fake_sources()
    times=np.linspace(0,sc.final_time,sc.to_dict()['samples'])
    u=np.linspace(0,2*np.pi,sc.markers,endpoint=False)
    seed=np.stack((np.cos(u),np.sin(u),np.zeros_like(u)),axis=1)
    xyz=np.repeat(seed[None,:,:],len(times),axis=0)
    man={'schema':'SST-EULER-TRAJECTORY-RESOLUTION-1','provider':'a075','case':'ruban',
          'n':sc.grid,'t_final':sc.final_time,'dt':sc.dt,'seed':sc.seed,
          'box_override':sc.box_length,'source_sha256':source['a075']}
    buf=io.BytesIO(); np.savez(buf,times_solver=times,positions_unwrapped_solver=xyz,initial_seed_positions_solver=seed)
    raw=buf.getvalue(); hash_raw=hashlib.sha256(raw).hexdigest()
    d={ 'RUN_MANIFEST.json': json.dumps(man).encode(),
        'trial_0000/trajectory.npz':raw}
    d['OUTPUT_MANIFEST.json']=json.dumps({'files':{'trial_0000\\trajectory.npz':hash_raw}}).encode()
    old_id='20261112T074025630346Z'
    ledger={'schema':'SST-A081-V0.2.2-EVIDENCE-1','run_id':old_id,'suite':'convergence',
          'gpu_requested':'arc','version':'v0.2.2','status':'BLOCKED_DUAL_EXECUTION',
          'source':source,'scenarios_requested':[s.to_dict() for s in scenarios('convergence')],
          'scenarios':{sc.id:{'scenario':sc.to_dict(),
            'backend_py':{'status':'PASS','execution':'ACTUAL_EULER_SOLVE',
                          'diagnostics':{'raw_trajectory_sha256':hash_raw}},
            'backend_gpu':{'status':'BLOCKED'}}}}
    archive=tmp_path/'prior.zip'
    with zipfile.ZipFile(archive,'w') as z:
        z.writestr(f'{old_id}/result_ledger.json',json.dumps(ledger))
        for name,data in d.items():
            z.writestr(f'{old_id}/{sc.id}/backend_py/EulerTrajectoryResolutionGenerator_v0.2.0-outputs/oldrun/{name}',data)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_name('prior.zip.sha256').write_text(digest+'  prior.zip\n')
    return archive,sc,source,hash_raw


def test_resume_reuses_only_verified_prior_pass(tmp_path):
    archive,sc,source,hash_raw=_make_fake_backend_zip(tmp_path)
    p,sha,oldid,old=read_verified_prior(archive)
    dest=tmp_path/'new-work'
    reused=reuse_from_archive(p,sha,oldid,old,source,'convergence','arc',scenarios('convergence'),dest)
    assert list(reused)==[(sc.id,'backend_py')]
    trace=reused[(sc.id,'backend_py')]['trace']
    assert trace['sha256']==hash_raw
    assert reused[(sc.id,'backend_py')]['origin']['prior_run_id']==oldid
    assert not (dest/sc.id/'backend_gpu').exists()
