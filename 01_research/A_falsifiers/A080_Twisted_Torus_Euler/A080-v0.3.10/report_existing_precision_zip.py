#!/usr/bin/env python3
"""Read-only, post-hoc PDF publication for original v0.3.7 diagnostic ZIPs.

Creates a fresh independent report+manifest folder and ZIP. Source archives and
checksums remain untouched; all generated reports say POSTHOC DIAGNOSTIC ONLY.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,secrets,sys,zipfile
from pathlib import Path
from precision_report import ROOT,publish_precision_report

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive',required=True,type=Path)
    args=ap.parse_args()
    original=args.archive.resolve()
    if not original.is_file():ap.error('archive missing: '+str(original))
    digest=sha(original)
    sidecar=original.with_suffix(original.suffix+'.sha256')
    if sidecar.exists():
        expected=sidecar.read_text(encoding='utf8').split()[0]
        if digest!=expected:raise SystemExit('REFUSED: original archive SHA256 mismatch')
    now=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    dest=ROOT.parent/f'A080_v0.3.8_REPORT_REANALYSIS_{now}-{secrets.token_hex(4)}-outputs'
    dest.mkdir(exist_ok=False)
    allowed={'CAMPAIGN_CONFIG.json','GPU_EXECUTION.json','FAILURE.json','PROVENANCE.json'}
    try:
        with zipfile.ZipFile(original) as z:
            listed=set(z.namelist())
            if 'PROVENANCE.json' not in listed or 'CAMPAIGN_CONFIG.json' not in listed:
                raise ValueError('archive lacks required original provenance or configuration')
            for filename in sorted(allowed & listed):
                (dest/filename).write_bytes(z.read(filename))
        orig=json.loads((dest/'PROVENANCE.json').read_text('utf8'))
        version=orig.get('version')
        if version!='v0.3.7':
            raise ValueError('only version-matched v0.3.7 archives currently supported, got '+str(version))
        (dest/'REANALYSIS_PROVENANCE.json').write_text(json.dumps({
            'schema':'A080-POSTHOC-REPORT-1','original_archive_name':original.name,
            'original_archive_sha256':digest,'original_run_version':version,
            'new_reanalysis_release':ROOT.name,'posthoc':True,
            'science_rerun':False,'source_archive_modified':False,
            'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY'},indent=2)+'\n','utf8')
        receipt=publish_precision_report(ROOT,dest,run_version=version,historical_archive=digest)
        files=[{'path':f.relative_to(dest).as_posix(),'size':f.stat().st_size,'sha256':sha(f)}
               for f in sorted(dest.rglob('*')) if f.is_file()]
        (dest/'OUTPUT_MANIFEST.json').write_text(json.dumps({'schema':'A080-POSTHOC-OUTPUT-MANIFEST-1','files':files},indent=2)+'\n','utf8')
        output=ROOT.parent/(dest.name+'.zip')
        with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for f in sorted(dest.rglob('*')):
                if f.is_file():z.write(f,f.relative_to(dest).as_posix())
        output.with_suffix(output.suffix+'.sha256').write_text(sha(output)+'  '+output.name+'\n',encoding='utf8')
        print(json.dumps({'status':'POSTHOC_DIAGNOSTIC_PUBLISHED','output':str(dest),
            'pdf':str(ROOT.parent/receipt['external_sidecar_pdf']),
            'report_kind':receipt['status'],'zip':str(output),
            'source_archive_sha256':digest},indent=2))
    except Exception:
        # Never delete incomplete evidence; the user can inspect failures.
        raise
if __name__=='__main__':main()
