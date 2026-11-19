"""Read-only A076-v0.3.0 archive SHA, manifest, gate and backend audit."""
from __future__ import annotations
import argparse, hashlib, json, sys, zipfile
from pathlib import Path

p=argparse.ArgumentParser()
g=p.add_mutually_exclusive_group(required=True)
g.add_argument('--instance', type=Path)
g.add_argument('--zip', type=Path)
a=p.parse_args()

if a.zip:
    candidates=[a.zip]
else:
    root=a.instance.resolve()
    candidates=list(root.parent.glob('finite_core_spectral_abc_v0.3.0-outputs__*_BLIND.zip'))
    candidates+=list(root.glob('finite_core_spectral_abc_v0.3.0-outputs__*_BLIND.zip'))
    candidates=sorted(set(candidates), key=lambda x:x.stat().st_mtime,reverse=True)
    if not candidates:
        print('NO ARCHIVE in instance directory or parent. Supply --zip <absolute path>.')
        raise SystemExit(4)
    candidates=candidates[:4]

bad=False
for file in candidates:
    print('\n===',file,'===')
    if not file.is_file():
        print('ARCHIVE_MISSING');bad=True;continue
    checksum=hashlib.sha256(file.read_bytes()).hexdigest()
    sidecar=Path(str(file)+'.sha256')
    print('archive_sha256 =',checksum)
    if sidecar.is_file():
        expected=sidecar.read_text(encoding='utf-8-sig').strip().split()[0].lower()
        ok=expected==checksum
        print('sidecar_match =', 'PASS' if ok else 'FAIL')
        bad|=not ok
    else:
        print('sidecar_match = NOT_FOUND')
    try:
        with zipfile.ZipFile(file) as z:
            damaged=z.testzip()
            if damaged:
                print('ZIP_INTEGRITY = FAIL:',damaged);bad=True
            else: print('ZIP_INTEGRITY = PASS')
            names=set(z.namelist())
            for manifest_name in ['SCIENCE_EVIDENCE_MANIFEST.json','OUTPUT_MANIFEST.json']:
                if manifest_name not in names:
                    print(manifest_name,'NOT_FOUND');bad=True;continue
                manifest=json.loads(z.read(manifest_name))
                invalid=[]
                for record in manifest.get('files',[]):
                    key=record.get('relpath') or record.get('path')
                    if key not in names:
                        invalid.append((key,'not in ZIP'));continue
                    b=z.read(key)
                    if hashlib.sha256(b).hexdigest()!=record.get('sha256') or len(b)!=record.get('size'):
                        invalid.append((key,'hash/size mismatch'))
                print(manifest_name, 'PASS' if not invalid else 'FAIL', 'entries=',len(manifest.get('files',[])))
                for item in invalid[:12]:print(' ',item)
                bad|=bool(invalid)
            def get(key):return json.loads(z.read(key)) if key in names else {}
            summary=get('RUN_SUMMARY.json');matrix=get('AUTO_BACKEND_MATRIX.json')
            verdict=get('abc_science/ABC_VERDICT.json')
            gpu=get('abc_science/GPU_DYNAMICS_EVIDENCE.json')
            ledger=get('GATE_LEDGER.json')
            dyn=get('abc_science/RUBAN_DYNAMICS.json')
            print('run_id =', summary.get('run_id','UNKNOWN'), 'mode=',summary.get('mode','UNKNOWN'))
            print('protocol =',summary.get('protocol_bundle_sha256','UNKNOWN'))
            print('ABC =', {k:verdict.get(k) for k in ('A','B','C')})
            print('backends =',matrix.get('executed_backend_categories'),matrix.get('status'))
            print('G19_gpu =',gpu.get('status','EXECUTED' if gpu.get('executed') else 'UNKNOWN'),
                  'executed=',gpu.get('executed'), 'reason=',gpu.get('reason',''))
            print('gates =', ', '.join(f"{r['gate_id']}:{r['status']}" for r in ledger.get('records',[])))
            print('spatial_errors =',dyn.get('spatial_comparison',{}))
            print('temporal_errors =',dyn.get('temporal_comparison',{}))
            if dyn:
                print('spatial_asymptotic =',dyn.get('spatial_asymptotic'))
            print('note: G10 does not prove G19 or physical Euler stability')
    except (OSError,ValueError,zipfile.BadZipFile,KeyError) as ex:
        print('AUDIT_ERROR:',type(ex).__name__,str(ex));bad=True

raise SystemExit(2 if bad else 0)
