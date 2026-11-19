"""Fail-closed LOCAL bridge to genuine Framework v1.1.2 RC2 on user's Windows PC.

Never copies a fake _sst_runtime or labels science certified. STAGE uses the
actual v1.1.2 generator and places this self-contained diagnostic as vendor
source in a NEW instance. Framework FULL requires separate backend adapters;
this staging alone does not satisfy that requirement.
"""
from __future__ import annotations
import argparse,hashlib,json,subprocess,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXPECTED_RELEASE='RC2_GPU_AUTOENV_WINDOWS_SUITE'

def verify_framework(root):
 root=Path(root).expanduser().resolve()
 files=['RELEASE_INFO.json','SOURCE_PROVENANCE_v1.1.2_RC2.json','PACKAGE_MANIFEST.json',
        'tools/new_falsifier.py','instance_template/report/FALSIFIER_REPORT.tex']
 missing=[x for x in files if not (root/x).is_file()]
 if missing:raise RuntimeError('FRAMEWORK_V112_RC2_INCOMPLETE: '+', '.join(missing))
 info=json.loads((root/'RELEASE_INFO.json').read_text(encoding='utf8'))
 if info.get('version')!='1.1.2' or info.get('release_candidate')!=EXPECTED_RELEASE or info.get('canonical_frozen') is not False:
  raise RuntimeError('WRONG_FRAMEWORK_VERSION_OR_STATUS')
 return {'framework_root':str(root),'version':'1.1.2','release':EXPECTED_RELEASE,
   'canonical_frozen':False,'source_provenance_sha256':hashlib.sha256((root/'SOURCE_PROVENANCE_v1.1.2_RC2.json').read_bytes()).hexdigest(),
   'full_framework_runtime_has_been_executed':False}

def stage(fr,target):
 fr=Path(fr).resolve();target=Path(target).resolve()
 v=verify_framework(fr)
 if target.exists():raise FileExistsError('CREATE_ONLY_FRAMEWORK_INSTANCE: '+str(target))
 cmd=[sys.executable,str(fr/'tools/new_falsifier.py'),'A075','ruban_jacobian_krylov_v0215',str(target),
      '--profile','gpu','--version','v0.2.15']
 result=subprocess.run(cmd,cwd=fr,text=True,capture_output=True)
 if result.returncode!=0:raise RuntimeError('FRAMEWORK_INSTANCE_GENERATOR_FAILED\n'+result.stdout[-3000:]+'\n'+result.stderr[-3000:])
 if not target.is_dir():raise RuntimeError('FRAMEWORK_GENERATOR_DID_NOT_CREATE_TARGET')
 addon=target/'vendor'/'A075-v0.2.15';addon.mkdir(parents=True)
 # The generated v1.1.2 instance remains authoritative. This addon is staged under
 # vendor and never replaces its framework bootstrap, runtime, manifest or gate files.
 shutil.copytree(ROOT,addon,dirs_exist_ok=True,
    ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','*.pyc','*-outputs','*.zip','.venv'))
 (target/'A075_V0215_STAGING_STATUS.json').write_text(json.dumps({**v,
    'status':'STAGED_NOT_FROZEN_NOT_CERTIFIED','research_backend_python':'EXTERNAL_ADDON_ONLY',
    'cpp_science_backend':'NOT_EXECUTED','gpu_science_backend':'NOT_EXECUTED',
    'framework_freeze':'NOT_RUN','framework_full':'NOT_RUN'},indent=2)+'\n')
 return target

def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=['PREFLIGHT','STAGE']);p.add_argument('--framework-root',required=True)
 p.add_argument('--target');a=p.parse_args()
 v=verify_framework(a.framework_root)
 if a.action=='STAGE':
  if not a.target:raise SystemExit('STAGE requires --target')
  stage(a.framework_root,a.target)
 print(json.dumps(v,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
