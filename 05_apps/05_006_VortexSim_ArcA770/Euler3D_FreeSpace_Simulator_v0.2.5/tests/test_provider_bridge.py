"""Independent, self-contained P1C regression tests with fake *archive* evidence.
Fake fixture runs are never labeled as a scientific execution in a user ledger.
"""
import io, json, zipfile, hashlib
from pathlib import Path
import numpy as np
import pytest
from free_euler.provider_bridge import verified_zip,analyze,ingest,ProviderEvidenceError,EXPECTED_SOURCE

SEED='a'*64

@pytest.fixture(autouse=True)
def _isolated_fake_provider_environment(monkeypatch):
    """Synthetic archive tests must not invoke the operator's real Generator installation."""
    for name in ('SST_EULER_GENERATOR', 'SST_CANONICAL_FRAMEWORK', 'A075_ROOT'):
        monkeypatch.delenv(name, raising=False)


def create_archive(path, role, *, badhash=False, source=None, n=48, evidence=True):
    gpu=role=='gpu'
    arrays=io.BytesIO()
    np.savez_compressed(arrays,times_solver=np.array([0.,.001,.002]),
          positions_unwrapped_solver=np.ones((3,8,3),dtype=float),
          velocity_solver=np.ones((3,8,3),dtype=float),
          initial_seed_positions_solver=np.ones((8,3),dtype=float))
    diag={'initial_provenance':{'seed_sha256':SEED,'geometry_source':{'B0':.154}},'max_cfl':.03}
    if gpu:
        manifest={'schema':'SST-EULER-XPU-TRAJECTORY-1','provider':'a075','case':'ruban',
            'source_root':'source','source_hashes':source or EXPECTED_SOURCE,'n':n,'grid':n,
            'steps':2,'dt':.001,'t_final':.002,'n_trials':1,'random_seed':77075,
            'core_factor':1.0,'perturbation':0.,'actual_xpu_run':True,'precision':'fp32',
            'framework_runtime_version':'1.1.2','framework_runtime_verified_files':163,
            'preflight':{'actual_xpu':True}}
        gpu_evidence={'actual_backend':'torch_xpu','executed':evidence,'precision':'FP32_COMPLEX64_FFT',
            'solver_input_sha256':EXPECTED_SOURCE}
    else:
        manifest={'schema':'SST-EULER-TRAJECTORY-RESOLUTION-1','provider':'a075','case':'ruban',
            'source_root_recorded':'source','source_sha256':source or EXPECTED_SOURCE,'n':n,'steps':2,
            'dt':.001,'t_final':.002,'trials':1,'seed':77075,'core_factor':1.0,
            'initial_perturbation_relative_rms':0.}
        gpu_evidence=None
    files={'RUN_MANIFEST.json':json.dumps(manifest).encode(),
           'trial_0000/diagnostics.json':json.dumps(diag).encode(),
           'trial_0000/trajectory.npz':arrays.getvalue()}
    if gpu:files['GPU_BACKEND_EVIDENCE.json']=json.dumps(gpu_evidence).encode()
    digest={k.replace('/','\\'):hashlib.sha256(v).hexdigest() for k,v in files.items()}
    if badhash:digest['RUN_MANIFEST.json']='0'*64
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('OUTPUT_MANIFEST.json',json.dumps({'schema':'SST-OUTPUT-HASHES-1','files':digest}))
        for k,v in files.items():z.writestr(k,v)
    Path(str(path)+'.sha256').write_text(hashlib.sha256(Path(path).read_bytes()).hexdigest()+'  '+Path(path).name)
    return path

@pytest.fixture
def runs(tmp_path):
    return create_archive(tmp_path/'cpu.zip','cpu'),create_archive(tmp_path/'gpu.zip','gpu')

def test_positive_pair(runs,tmp_path):
    cpu,gpu=runs
    d=ingest(cpu,gpu,tmp_path/'out')
    assert d['P1C_archive_ingestion']=='PASS'
    assert d['P1C_live_provider_adapter']=='NOT_EXECUTED'
    assert d['matched_run']['positions']['relative_l2_final']==0
    ledger=json.loads((tmp_path/'out'/'result_ledger.json').read_text())
    assert ledger['P1C_complete']=='BLOCKED_LIVE_API_NOT_RUN'
    assert ledger['AS06_full_field_parity']=='NOT_EXECUTED_NO_FULL_FIELD_DATA'

def test_damaged_manifest(runs,tmp_path):
    _,g=runs
    create_archive(tmp_path/'bad.zip','cpu',badhash=True)
    with pytest.raises(ProviderEvidenceError,match='OUTPUT_MEMBER_HASH_MISMATCH'):
        verified_zip(tmp_path/'bad.zip')

def test_checksum_mismatch(runs,tmp_path):
    c,_=runs
    Path(str(c)+'.sha256').write_text('0'*64+'  cpu.zip')
    with pytest.raises(ProviderEvidenceError,match='ARCHIVE_SHA256_MISMATCH'):
        verified_zip(c)

def test_grid_mismatch(runs,tmp_path):
    c,_=runs
    g=create_archive(tmp_path/'other.zip','gpu',n=64)
    with pytest.raises(ProviderEvidenceError,match='GRID_MISMATCH'):
        analyze(verified_zip(c),verified_zip(g))

def test_source_drift(runs,tmp_path):
    c,_=runs
    altered={**EXPECTED_SOURCE,'experiment/ruban.py':'b'*64}
    g=create_archive(tmp_path/'other.zip','gpu',source=altered)
    with pytest.raises(ProviderEvidenceError,match='A075_SOURCE_PIN_MISMATCH'):
        analyze(verified_zip(c),verified_zip(g))

def test_faked_gpu_execution(runs,tmp_path):
    c,_=runs
    g=create_archive(tmp_path/'other.zip','gpu',evidence=False)
    with pytest.raises(ProviderEvidenceError,match='GPU_EVIDENCE_NOT_EXECUTED'):
        analyze(verified_zip(c),verified_zip(g))

def test_requires_live_adapter(runs,tmp_path):
    c,g=runs
    with pytest.raises(ProviderEvidenceError,match='LIVE_PROVIDER_API_REQUIRED'):
        ingest(c,g,tmp_path/'out',require_live=True)
    assert not (tmp_path/'out').exists()

def test_no_overwrite(runs,tmp_path):
    c,g=runs
    ingest(c,g,tmp_path/'out')
    with pytest.raises(ProviderEvidenceError,match='OUTPUT_ALREADY_EXISTS'):
        ingest(c,g,tmp_path/'out')


def test_reject_a075_falsifier_bundle_with_actionable_error(tmp_path):
    z=tmp_path/'A075_Hydrodynamische_Resonante_Invanging_v0.2.9-outputs.zip'
    with zipfile.ZipFile(z,'w') as zz: zz.writestr('falsifier_results.json','{}')
    with pytest.raises(ProviderEvidenceError,match=r'MISSING_REQUIRED_MANIFEST.*EulerTrajectoryResolutionGenerator'):
        verified_zip(z)
