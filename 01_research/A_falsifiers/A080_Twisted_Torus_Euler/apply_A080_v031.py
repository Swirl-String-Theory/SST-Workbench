#!/usr/bin/env python3
"""Create-only A080-v0.3.1 upgrade from local v0.3.0. No Drive or template lookup."""
import argparse,hashlib,json,secrets,shutil,sys,zipfile
from pathlib import Path

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',default='A080-v0.3.0');ap.add_argument('--destination',default='A080-v0.3.1');a=ap.parse_args()
    src=Path(a.source).resolve();dst=Path(a.destination).resolve()
    if not (src/'_sst_runtime/RUNTIME_SNAPSHOT_MANIFEST.json').is_file():
        sys.exit('REFUSED: source does not contain frozen embedded runtime')
    if dst.exists():sys.exit('REFUSED: destination already exists (create-only)')
    shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','*.pyc','*.pyd','*.so','*.exe','.venv','build','dist','*.egg-info','*outputs*','RUN_PROGRESS*','FROZEN_PROTOCOL.json','AUTO_*'))
    try:
        with zipfile.ZipFile(__file__.replace('apply_A080_v031.py','A080-v0.3.1-PAYLOAD.zip')) as z:
            for f in z.namelist():
                p=dst/f
                if '..' in Path(f).parts or Path(f).is_absolute():raise RuntimeError('Unsafe patch member')
                p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(f))
        # Do not reuse private reveal keys or prior preregistration commitments
        for k in ('OPAQUE_ID_KEY.bin','REVEAL_NONCE.bin'):(dst/'private'/k).write_bytes(secrets.token_bytes(32))
        for k in ('REVEAL_COMMITMENT.json','BLIND_TERMS_COMMITMENT.json','FROZEN_PROTOCOL.json'):(dst/'preregistration'/k).unlink(missing_ok=True)
        import subprocess
        check=subprocess.run([sys.executable,str(dst/'verify_selfcontained.py')],cwd=dst)
        if check.returncode:raise RuntimeError('Patch verification failed; inspect new version')
    except Exception:
        raise
    print('CREATED',dst)
if __name__=='__main__':main()
