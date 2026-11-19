"""A075-v0.2.15.2 source-pinned canonical baseline; never creates science PASS by inspection.

No app-local framework fallback. The exact canonical source archive is embedded and verified.
The external E010/Euler generator source must be separately present for physical Euler work.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'STANDARD_BASIS.json'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path):return json.loads(Path(path).read_text(encoding='utf8'))
def check(cond,msg):
 if not cond:raise RuntimeError(msg)

def safe_rel(root,p):
 path=(root/p).resolve()
 check(path.is_relative_to(root.resolve()),'UNSAFE_SOURCE_PATH '+str(p))
 return path

def verify_framework():
 data=load(BASE)['framework']
 zpath=safe_rel(ROOT,data['embedded_zip']);att_path=safe_rel(ROOT,data['freeze_attestation'])
 att=load(att_path)
 check(att.get('status')=='CANONICAL_FROZEN' and att.get('version')=='1.1.2','FRAMEWORK_FREEZE_ATTESTATION_INVALID')
 check(att.get('source_files_expected')==163 and att.get('source_files_verified')==163,'FRAMEWORK_FREEZE_COUNT_MISMATCH')
 check(att.get('package_manifest_sha256')==data['source_manifest_sha256'],'FRAMEWORK_MANIFEST_ATTESTATION_MISMATCH')
 with zipfile.ZipFile(zpath) as z:
  names=set(z.namelist());prefix='SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV/'
  manifest_path=prefix+'PACKAGE_MANIFEST.json'
  check(manifest_path in names,'EMBEDDED_FRAMEWORK_MANIFEST_MISSING')
  manifest_raw=z.read(manifest_path)
  check(hashlib.sha256(manifest_raw).hexdigest()==data['source_manifest_sha256'],'FRAMEWORK_SOURCE_MANIFEST_HASH_MISMATCH')
  m=json.loads(manifest_raw)
  check(len(m.get('files',[]))==163,'FRAMEWORK_FILE_COUNT_MISMATCH')
  checked=0
  for item in m['files']:
   path=item['path']
   check(not path.startswith('/') and '..' not in Path(path).parts,'FRAMEWORK_TRAVERSAL')
   name=prefix+path
   check(name in names,'FRAMEWORK_MISSING_FILE '+name)
   b=z.read(name)
   check(hashlib.sha256(b).hexdigest()==item['sha256'] and len(b)==item['size'],'FRAMEWORK_TAMPER '+path)
   checked+=1
  # Historical RC2 labels inside source are deliberately not rewritten.
  check(json.loads(z.read(prefix+'RELEASE_INFO.json'))['version']=='1.1.2','FRAMEWORK_RELEASE_VERSION_MISMATCH')
 return {'status':'PASS_SOURCE_INTEGRITY','source_files_verified':checked,'framework':'1.1.2-CANONICAL_FROZEN','external_freeze_attestation_sha256':sha(att_path),'embedded_framework_archive_sha256':sha(zpath),'canonical_manifest_sha256':data['source_manifest_sha256'],'hardware_executed_by_this_check':False}

def verify_seed():
 from pathlib import Path
 b=load(BASE)['geometry']
 p=safe_rel(ROOT,b['seed']); manifest=load(safe_rel(ROOT,b['manifest']))
 check(p.is_file() and sha(p)==b['sha256'],'RUBAN_SEED_SHA256_MISMATCH')
 rows=manifest.get('files',[])
 check(any(r.get('sha256')==b['sha256'] and r.get('filename')==p.name for r in rows),'RUBAN_SEED_MANIFEST_MISMATCH')
 origin=safe_rel(ROOT,b['primary_original_file'])
 check(origin.is_file() and sha(origin)==b['parent_original_sha256'],'RUBAN_PARENT_OPERATOR_HASH_MISMATCH')
 return {'status':'PASS_SOURCE_INTEGRITY','seed_sha256':sha(p),'source_operator_sha256':sha(origin),'seed_points':2048,'topology':'T(2,3)','B0_exact':'77/500'}

def verify_generator_manifest(generator_root=None):
 b=load(BASE)['euler_trajectory_generator']
 path=safe_rel(ROOT,b['manifest'])
 check(sha(path)==b['manifest_sha256'],'EULER_PINNED_MANIFEST_TAMPER')
 m=load(path)
 check(m.get('version')=='v0.4.0','EULER_VERSION_MISMATCH')
 rows=m.get('entries',{})
 check(len(rows)>=100,'EULER_MANIFEST_INCOMPLETE')
 if not generator_root:
  return {'status':'PINNED_SOURCE_MANIFEST_ONLY','version':'v0.4.0','source_file_entries':len(rows),'generator_local_runtime':'NOT_VERIFIED_NOT_EXECUTED'}
 root=Path(generator_root).expanduser().resolve()
 check(root.is_dir(),'EULER_GENERATOR_DIRECTORY_NOT_FOUND')
 problems=[]
 for rel,digest in rows.items():
  f=safe_rel(root,rel)
  if not f.is_file() or sha(f)!=digest:problems.append(rel)
 check(not problems,'EULER_GENERATOR_INTEGRITY_FAILURE '+','.join(problems[:12]))
 # Do not claim a runnable Euler source is a measured independent physical implementation.
 return {'status':'PASS_SOURCE_INTEGRITY','version':'v0.4.0','verified_files':len(rows),'local_root':str(root),'euler_scientific_backend_executed':False}

def status(euler_root=None):
 fw=verify_framework();seed=verify_seed();e=verify_generator_manifest(euler_root)
 return {'schema':'A075-BASIS-AUDIT-v0.2.15.2','framework':fw,'ruban_seed':seed,'euler_trajectory_generator':e,
 'scope':'SOURCE_ONLY_STATIC_AUDIT_READ_RUN_EVIDENCE_FOR_BACKEND_PASS',
 'validation_lanes':{'lane_1':{'python_fp64':'RUN_RECEIPT_REQUIRED','cpp_fp64':'RUN_RECEIPT_REQUIRED'},
 'lane_2':{'intel_arc_dd32':'RUN_RECEIPT_REQUIRED','nvidia_cuda_fp64':'RUN_RECEIPT_REQUIRED'}},
 'native_kernel_sources':{'cpp':'native/gl4_field_cpp.cpp','intel':'native/gl4_field_intel_sycl_dd32.cpp',
 'cuda':'native/gl4_field_cuda.cu'},
 'official_framework_full_certify':'NOT_EXECUTED_BY_SOURCE_AUDIT',
 'euler_3d':'NOT_EXECUTED_BY_SOURCE_AUDIT',
 'scientific_status':'READ_PER_RUN_SCIENTIFIC_ASSESSMENT', 'spectrum':'BLOCKED'}

def stage(target):
 """Create a genuine framework instance; its schema accepts only X.Y.Z versions.

Explicit mapped version is stamped alongside, without changing immutable source files.
No FREEZE/CERTIFY until a real A075-specific pipeline/backends is registered.
 """
 verify_framework();target=Path(target).expanduser().resolve()
 check(not target.exists(),'CREATE_ONLY_TARGET_EXISTS')
 rootzip=safe_rel(ROOT,load(BASE)['framework']['embedded_zip'])
 with tempfile.TemporaryDirectory(prefix='sst-framework-canonical-') as t:
  with zipfile.ZipFile(rootzip) as z:z.extractall(t)
  fr=Path(t)/'SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV'
  cmd=[sys.executable,str(fr/'tools/new_falsifier.py'),'A075','ruban_jacobian_krylov_v02152',str(target),'--profile','gpu','--version','v0.2.15']
  proc=subprocess.run(cmd,text=True,capture_output=True,cwd=fr)
  if proc.returncode:raise RuntimeError('CANONICAL_INSTANCE_GENERATOR_FAILED: '+proc.stdout[-500:]+proc.stderr[-2000:])
 addon=target/'vendor'/'A075-v0.2.15.2'
 # Only vendor source, not the parent historical Python caches or embedded zip output archives.
 shutil.copytree(ROOT,addon,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','.venv','*.pyc','*-outputs'))
 mapping={'requested_research_version':'v0.2.15.2','canonical_framework_template_version':'v0.2.15',
   'reason':'Canonical Framework generator enforces exactly vX.Y.Z; do not alter original source.',
   'falsifier_kind':'A075_PATCH_ADDON','framework_source':'1.1.2-CANONICAL_FROZEN',
   'euler':'v0.4.0_NOT_YET_EXECUTED','backend_science_lanes':'NOT_EXECUTED','status':'STAGED_NOT_FROZEN_NOT_CERTIFIED'}
 (target/'A075_v02152_VERSION_MAPPING.json').write_text(json.dumps(mapping,indent=2)+'\n',encoding='utf8')
 return {'status':'STAGED_NOT_FROZEN_NOT_CERTIFIED','target':str(target),**mapping}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('action',choices=['BASIS_VERIFY','FRAMEWORK_VERIFY','EULER_VERIFY','FRAMEWORK_STAGE','LANE_STATUS'])
 p.add_argument('--euler-root',default=os.environ.get('SST_EULER_GENERATOR_ROOT'))
 p.add_argument('--target')
 p.add_argument('--out')
 a=p.parse_args()
 try:
  if a.action=='FRAMEWORK_VERIFY':r=verify_framework()
  elif a.action=='EULER_VERIFY':r=verify_generator_manifest(a.euler_root)
  elif a.action=='FRAMEWORK_STAGE':
   check(a.target is not None,'--target_REQUIRED_FOR_FRAMEWORK_STAGE');r=stage(a.target)
  else:r=status(a.euler_root)
  if a.out:
   dst=Path(a.out).resolve();check(not dst.exists(),'IMMUTABLE_OUT_EXISTS')
   dst.parent.mkdir(parents=True,exist_ok=True);dst.write_text(json.dumps(r,indent=2)+'\n',encoding='utf8')
  print(json.dumps(r,indent=2));return 0
 except Exception as exc:
  print('BASIS_FAIL_CLOSED:',type(exc).__name__,str(exc),file=sys.stderr);return 3
if __name__=='__main__':raise SystemExit(main())
