"""Create local-only secret material for the official framework FREEZE gate.
NEVER publish, archive, commit or share private/ or preregistration/ from a run.
"""
from pathlib import Path
import os
import json

root=Path(__file__).resolve().parent
private=root/'private'
private.mkdir(exist_ok=True)
for name in ('REVEAL_NONCE.bin','OPAQUE_ID_KEY.bin'):
    p=private/name
    if p.exists():
        if p.stat().st_size!=32:raise SystemExit('REFUSED: unexpected existing private file '+name)
        print('PRESERVED:',p)
        continue
    with p.open('xb') as f:f.write(os.urandom(32))
    print('LOCAL_ONLY_CREATED:',p)
reveal=private/'reveal.json'
if not reveal.exists():
    reveal.write_text(json.dumps({'schema':'SST-PRIVATE-REVEAL-2','mapping':{},'targets':{},'notes':'Local private reveal data; do not include in source/blind releases.'},indent=2)+'\n',encoding='utf-8')
    print('LOCAL_ONLY_CREATED:',reveal)
blind=private/'blind_forbidden_terms.txt'
if not blind.exists():
    blind.write_text('# PRIVATE: one reveal-bearing forbidden term per line.\n',encoding='utf-8')
    print('LOCAL_ONLY_CREATED:',blind)
print('Ready to request FREEZE, subject to source/protocol checks. This is not certification.')
