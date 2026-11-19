"""Archive actual official evidence separately; never silently promote a technical PASS."""
from __future__ import annotations
import argparse,json,zipfile
from pathlib import Path
from .campaign import jsonwrite,hashfile,OUTPUT_PREFIX,VERSION

def finalize(out):
    out=Path(out);sources=[out/'official_euler',out/'volume_fields',out/'qualification']
    evidence=[]
    for root in sources:
        if root.is_dir():
            evidence.extend(p for p in root.rglob('*') if p.is_file() and '.venv' not in p.parts)
    manifest={'requested_euler':'v0.4.0','requested_framework':'v1.1.2',
              'execution_receipts':[{ 'file':str(p.relative_to(out)), 'sha256':hashfile(p)} for p in sorted(evidence)],
              'cpu_gpu_validation':'NOT_AUTOMATICALLY_CERTIFIED',
              'physical_stability':'UNRESOLVED','material_tube':'UNRESOLVED','phase_holonomy':'UNRESOLVED',
              'interpretation':'Tracer parity, source hashing, or numerical persistence does not establish SST physical claims.'}
    jsonwrite(out/'EULER_EVIDENCE_MANIFEST.json',manifest)
    dst=out.parent/f'{OUTPUT_PREFIX}_{VERSION}_EULER_EVIDENCE.zip'
    if dst.exists():raise FileExistsError(dst)
    with zipfile.ZipFile(dst,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.write(out/'EULER_EVIDENCE_MANIFEST.json','EULER_EVIDENCE_MANIFEST.json')
        for p in sorted(evidence):z.write(p,p.relative_to(out))
    (Path(str(dst)+'.sha256')).write_text(hashfile(dst)+'  '+dst.name+'\n')
    return manifest,dst

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    result,dst=finalize(Path(a.out));print('EVIDENCE:',dst,'FILES:',len(result['execution_receipts']))
if __name__=='__main__':main()
