"""Honest framework/version preflight: no implicit substitution or invented API."""
import os,json,hashlib,re,subprocess,sys
from pathlib import Path

REQUIRED=(('euler_trajectory_generator','SST_EULER_GENERATOR','v0.4.0'),
          ('canonical_framework','SST_CANONICAL_FRAMEWORK','v1.1.2'))


def file_sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1<<20),b''): h.update(block)
    return h.hexdigest()


def tree_sha256(directory):
    h=hashlib.sha256();count=0
    for f in sorted(directory.rglob('*')):
        if not f.is_file() or any(x in f.parts for x in ('.git','__pycache__','.pytest_cache','.venv','node_modules','outputs')): continue
        if f.suffix.lower() not in ('.py','.toml','.json','.yaml','.yml','.cmd','.md','.h','.cpp','.tex','.txt'):continue
        h.update(str(f.relative_to(directory)).replace('\\','/').encode());h.update(bytes.fromhex(file_sha256(f)));count+=1
    return h.hexdigest(),count


def preflight():
    out={};ok=True
    for name,env,version in REQUIRED:
        raw=os.environ.get(env)
        data={'required_version':version,'source_env':env,'provided_path':raw,'status':'BLOCKED_MISSING'}
        if raw:
            path=Path(raw)
            if path.is_dir():
                # Paths are user-supplied; an inferred version from a folder name
                # is insufficient to authenticate a provider's API contract.
                digest,n=tree_sha256(path)
                reported=bool(re.search(r'(?<!\d)'+re.escape(version)+r'(?!\d)',str(path),re.I))
                data.update({'tree_sha256':digest,'source_files_hashed':n,
                             'path_version_matches':reported,'status':'BLOCKED_API_UNVERIFIED'})
                if name=='euler_trajectory_generator':
                    marker=path/'SOURCE_FILE_MANIFEST.json'
                    if marker.is_file():
                        try:
                            meta=json.loads(marker.read_text(encoding='utf-8'))
                            data['manifest_version']=meta.get('version')
                            if meta.get('version')==version and (path/'verify_source.py').is_file():
                                check=subprocess.run([sys.executable,'verify_source.py'],cwd=path,capture_output=True,text=True,timeout=120)
                                data['official_sha_check_stdout_tail']=check.stdout[-600:]
                                data['official_sha_check_returncode']=check.returncode
                                if check.returncode==0:data['status']='SOURCE_VERIFIED_API_UNINTEGRATED'
                        except Exception as exc:data['verification_error']=repr(exc)
                if name=='canonical_framework':
                    freeze=path/'FRAMEWORK_CANONICAL_FREEZE.json'
                    if freeze.is_file():
                        try:
                            meta=json.loads(freeze.read_text(encoding='utf-8'))
                            data['freeze_attested_version']=meta.get('version')
                            if meta.get('version')=='1.1.2' and (path/'framework_preflight.py').is_file():
                                check=subprocess.run([sys.executable,'framework_preflight.py'],cwd=path,capture_output=True,text=True,timeout=120)
                                data['official_preflight_stdout_tail']=check.stdout[-600:]
                                data['official_preflight_returncode']=check.returncode
                                if check.returncode==0:data['status']='SOURCE_VERIFIED_API_UNINTEGRATED'
                        except Exception as exc:data['verification_error']=repr(exc)
                if not reported and data['status']=='BLOCKED_API_UNVERIFIED':data['status']='BLOCKED_VERSION_UNVERIFIED'
            else:data['status']='BLOCKED_INVALID_PATH'
        out[name]=data;ok=False
    return {'status':'PREFLIGHT_BLOCKED' if not ok else 'PASS','frameworks':out,
            'note':'Provider adapter available via provider-import. Generic preflight remains fail-closed until a verified P1C runtime ledger is supplied; P0 source verification does not imply a certified Euler solver.'}
