"""Create-only A080 install overlay into an ACTUAL local Framework v1.1.2 RC2.

Requires framework's new_falsifier.py. Does not copy or alter release candidate.
Does not claim Canonical status or bypass two independent science backends.
"""
from __future__ import annotations
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    pa=argparse.ArgumentParser()
    pa.add_argument('--framework',required=True,help='Existing exact local v1.1.2 RC2 framework directory')
    pa.add_argument('--workbench',required=True,help='SST-Workbench root')
    pa.add_argument('--catalog-id',default='A080')
    pa.add_argument('--profile',default='cpu',choices=['cpu','gpu','minimal','multilibrary_gpu'])
    args=pa.parse_args()
    fw=Path(args.framework).resolve();wb=Path(args.workbench).resolve()
    source=Path(__file__).resolve().parent
    relfile=fw/'RELEASE_INFO.json'
    if not relfile.is_file() or not (fw/'tools/new_falsifier.py').is_file():
        raise SystemExit('FAIL_CLOSED: Framework files missing')
    release=json.loads(relfile.read_text(encoding='utf-8'))
    if release.get('version')!='1.1.2' or release.get('release_candidate')!='RC2_GPU_AUTOENV_WINDOWS_SUITE':
        raise SystemExit('FAIL_CLOSED: requires exact Framework v1.1.2 RC2; not the generic 1.1.2 branch')
    if release.get('canonical_frozen') is not False:
        raise SystemExit('FAIL_CLOSED: release status changed; revalidate the installation contract')
    catalog=args.catalog_id
    if catalog!='A080':raise SystemExit('FAIL_CLOSED: change candidate metadata before selecting different catalog ID')
    # No silent catalog collision. Project registry ownership must be checked locally.
    for name in ('family_hierarchy.json','catalog_index.json'):
        path=wb/name
        if not path.exists():raise SystemExit(f'FAIL_CLOSED: missing Workbench catalog file {path}')
        txt=path.read_text(encoding='utf-8')
        if '"A080"' in txt or 'A080_' in txt:
            raise SystemExit(f'FAIL_CLOSED: {catalog} appears in {name}; manually resolve collision and do not overwrite')
    fam=wb/'01_research'/'A_falsifiers'/'A080_twisted_torus_euler_growth'
    dst=fam/'A080-v0.1.0'
    if fam.exists():raise SystemExit(f'CREATE_ONLY: family exists already: {fam}')
    fam.parent.mkdir(parents=True,exist_ok=True)
    cmd=[sys.executable,str(fw/'tools/new_falsifier.py'),catalog,'twisted_torus_euler_growth',str(dst),
         '--profile',args.profile,'--version','v0.1.0']
    print('Creating framework-generated standalone instance:',dst,flush=True)
    subprocess.run(cmd,check=True)
    for entry in ('requirements.txt','run_science.py','run_campaign.py'):
        shutil.copy2(source/entry,dst/entry)
    for d in ('configs','experiment'):
        (dst/d).mkdir(parents=True,exist_ok=True)
        for f in (source/d).iterdir():
            if f.is_file():shutil.copy2(f,dst/d/f.name)
    ov=source/'framework_overlay'
    shutil.copy2(ov/'pipeline.py',dst/'experiment/pipeline.py')
    shutil.copy2(ov/'backend_matrix.py',dst/'experiment/backend_matrix.py')
    shutil.copy2(ov/'science_contract.json',dst/'science_contract.json')
    shutil.copy2(ov/'source_contract.json',dst/'source_contract.json')
    shutil.copy2(ov/'gate_plan.json',dst/'gate_plan.json')
    shutil.copy2(ov/'falsifier_report.tex',dst/'report/FALSIFIER_REPORT.tex')
    shutil.copytree(source/'tests',dst/'tests_a080',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    (fam/'FAMILY.yaml').write_text('catalog_id: A080\nslug: twisted_torus_euler_growth\ncategory: A_falsifiers\nstatus: DEVELOPMENT_UNRESOLVED\n')
    (dst/'project.json').write_text(json.dumps({'catalog_id':'A080','version':'v0.1.0',
      'name':'twisted_torus_euler_growth','framework_version':'1.1.2',
      'framework_candidate':'RC2_GPU_AUTOENV_WINDOWS_SUITE',
      'scientific_status':'UNRESOLVED','native_backend_science':'NOT_IMPLEMENTED'},indent=2)+'\n')
    pin={'source_framework_path_at_install':str(fw),'release_info_sha256':sha(relfile),
        'framework_version':'1.1.2','canonical_frozen':False,
        'overlay_files_sha256':{p.relative_to(dst).as_posix():sha(p) for p in dst.rglob('*')
                  if p.is_file() and '._sst_runtime/' not in p.as_posix() and '_sst_runtime' not in p.parts}}
    (dst/'A080_FRAMEWORK_PIN.json').write_text(json.dumps(pin,indent=2,sort_keys=True)+'\n')
    print('A080 installed. PHYSICS UNRESOLVED; original Framework run_all.cmd retained.')
    print('Next: cd',dst,'&& python -m pytest -q tests_a080; run_all.cmd BACKEND_PREFLIGHT; run_all.cmd FREEZE; run_all.cmd BASIC; run_all.cmd FULL')

if __name__=='__main__':main()
