"""Optional fail-closed science source checksum validation, run before execution.
Does not supersede the Framework frozen scientific protocol or backend evidence.
"""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'SCIENCE_SOURCE_MANIFEST.json'

def main():
    if not TARGET.is_file():print('BLOCKED_SOURCE_MANIFEST_MISSING');return 3
    obj=json.loads(TARGET.read_text(encoding='utf-8'))
    failed=[]
    for r in obj['files']:
        p=ROOT/r['relative_path'];good=p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
        if not good:failed.append(r['relative_path'])
    print(json.dumps({'status':'PASS' if not failed else 'FAIL','files':len(obj['files']),'bad':failed},indent=2))
    return 0 if not failed else 3
if __name__=='__main__':raise SystemExit(main())
