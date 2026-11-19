import hashlib,json,zipfile
from pathlib import Path
import pytest
from resolver.framework_report import scan_dir,scan_zip,generate
from framework_bootstrap import resolve_framework_root,FrameworkBootstrapError

def small_run(tmp_path):
 p=tmp_path/'single';p.mkdir()
 payload={
  'provider':'a077','case':'toroidal_plus','grid':24,'status':'GPU_EXECUTED_SCREEN_ONLY',
  'actual_xpu_run':True,'t_final':.02,'dt':.002,'trials_summary':[
    {'spectral_effective_cells_per_smallest_radius':.38,
     'min_core_width_grid_cells':.57,'energy_drift_max_rel':0.,
     'max_divergence_Linf':1e-7,'max_cfl':.03}]}
 gpu={'executed':True,'actual_backend':'torch_xpu','precision':'FP32_COMPLEX64_FFT'}
 (p/'RUN_MANIFEST.json').write_text(json.dumps(payload))
 (p/'GPU_BACKEND_EVIDENCE.json').write_text(json.dumps(gpu))
 files={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in p.iterdir()}
 (p/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':files}))
 return p

def test_canonical_framework_runtime_integrity():
 assert (resolve_framework_root()/'PACKAGE_MANIFEST.json').is_file()

def test_canonical_report_works_for_run(tmp_path):
 p=small_run(tmp_path)
 r,e,v=scan_dir(p)
 assert len(r)==1 and e==[]
 result=generate(run_dir=p,output_dir=tmp_path/'pdf',allow_reportlab=True)
 assert result.read_bytes().startswith(b'%PDF-')
 s=json.loads((tmp_path/'pdf'/'AUDIT_SUMMARY.json').read_text())
 assert s['framework_1_1_2_FREEZE_CERTIFY']=='NOT_EXECUTED_FOR_ETG_TOOL'
 assert s['n_runs_verified']==1

def test_manifest_tamper_rejected(tmp_path):
 p=small_run(tmp_path); (p/'RUN_MANIFEST.json').write_text('{}')
 with pytest.raises(ValueError,match='HASH_MISMATCH'):scan_dir(p)

def test_false_gpu_evidence_rejected(tmp_path):
 p=small_run(tmp_path)
 (p/'GPU_BACKEND_EVIDENCE.json').write_text(json.dumps({'executed':False,'actual_backend':'torch_cpu_test','precision':'FP32_COMPLEX64_FFT'}))
 files={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in p.iterdir() if f.name!='OUTPUT_MANIFEST.json'}
 (p/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':files}))
 with pytest.raises(ValueError,match='GPU_EVIDENCE_INCONSISTENT'):scan_dir(p)

def test_zip_with_windows_manifest_paths(tmp_path):
 p=small_run(tmp_path)
 (p/'trial_0000').mkdir();(p/'trial_0000'/'trajectory.npz').write_bytes(b'data')
 j=json.loads((p/'OUTPUT_MANIFEST.json').read_text());j['files'][r'trial_0000\trajectory.npz']=hashlib.sha256(b'data').hexdigest()
 (p/'OUTPUT_MANIFEST.json').write_text(json.dumps(j))
 path=tmp_path/'portable.zip'
 with zipfile.ZipFile(path,'w') as z:
  for f in p.rglob('*'):
   if f.is_file():z.write(f,arcname='run/'+f.relative_to(p).as_posix())
 r,e,_=scan_zip(path)
 assert len(r)==1 and not e
