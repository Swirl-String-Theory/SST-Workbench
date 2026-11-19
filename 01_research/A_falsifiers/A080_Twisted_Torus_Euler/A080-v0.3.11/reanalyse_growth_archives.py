#!/usr/bin/env python3
"""Read-only, provenance-clean reanalysis of older A080 GPU diagnostic ZIPs.

Produces new v0.3.6-derived evidence. It never alters or inserts data into any
old output archive. Archive hashes and original recorded fit values are kept.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,re,zipfile
from pathlib import Path
from experiment.growth_fit import fit_growth, CONTRACT, CONTRACT_SHA256

ROOT=Path(__file__).resolve().parent
PREFIX='A080_Twisted_Torus_Euler_Growth_v0.3.7-legacy_v036_growth_reanalysis'

def sha(b):return hashlib.sha256(b).hexdigest()

def save_json(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')

def inspect_archive(path):
    if not path.is_file() or path.suffix.lower()!='.zip':raise ValueError('Expected an existing ZIP: '+str(path))
    raw=path.read_bytes();digest=sha(raw)
    sidecar=path.with_suffix(path.suffix+'.sha256')
    if sidecar.is_file():
        parts=sidecar.read_text(encoding='utf-8-sig').strip().split()
        if not parts or parts[0].lower()!=digest:raise ValueError('SOURCE_ZIP_SHA256_MISMATCH: '+str(path))
    with zipfile.ZipFile(path) as z:
        files=z.namelist()
        if not {'CAMPAIGN_CONFIG.json','GPU_EXECUTION.json'}.issubset(files):
            raise ValueError('SOURCE_ZIP_MISSING_EXPECTED_EXECUTION_EVIDENCE: '+str(path))
        cfg=json.loads(z.read('CAMPAIGN_CONFIG.json'))
        source=json.loads(z.read('GPU_EXECUTION.json'))
    if not source.get('executed') or len(source.get('results',[]))<2:
        raise ValueError('SOURCE_ZIP_HAS_NO_COMPLETED_GPU_SCIENCE: '+str(path))
    if not {'provider','precision','physical_final_time','results','device_name'}.issubset(source):
        raise ValueError('SOURCE_ZIP_MISSING_BACKEND_PROVENANCE: '+str(path))
    if abs(float(cfg['t_end'])-float(source['physical_final_time']))>1e-12:
        raise ValueError('SOURCE_ZIP_INCONSISTENT_T_END: '+str(path))
    rows=[]
    for case in source['results']:
        times=case['times'];distances=case['distance']
        if len(times)!=len(distances):raise ValueError('SOURCE_ZIP_INCOMPLETE_RAW_TRAJECTORY')
        measured=fit_growth(times,distances,t_end=float(cfg['t_end']))
        rows.append({'n':int(case['n']),'old_fit_preserved':case['fit'],'fit_v036':measured,
                     'raw_sample_count':len(times),
                     'raw_trajectory_sha256':sha(json.dumps({'times':times,'distance':distances},sort_keys=True,separators=(',',':')).encode())})
    if len({r['n'] for r in rows})!=len(rows) or 0 not in {r['n'] for r in rows}:
        raise ValueError('SOURCE_ZIP_MISSING_OR_DUPLICATE_N0')
    zero=next(r for r in rows if r['n']==0)
    for r in rows:
        s=r['fit_v036']['sigma'];b=zero['fit_v036']['sigma']
        r['delta_sigma_qualified_diagnostic']=s-b if s is not None and b is not None else None
        s=r['fit_v036']['sigma_sparse_diagnostic'];b=zero['fit_v036']['sigma_sparse_diagnostic']
        r['delta_sigma_sparse_only']=s-b if s is not None and b is not None else None
    return {'schema':'A080-READONLY-GROWTH-REANALYSIS-1','source_archive_name':path.name,
            'source_archive_sha256':digest,'source_sidecar_sha256_verified':sidecar.exists(),
            'config':cfg,'original_backend':source['actual_backend'],'original_device':source['device_name'],
            'original_precision':source['precision'],'growth_fit_contract_sha256':CONTRACT_SHA256,
            'rows':rows,'scientific_status':'UNRESOLVED_REANALYSIS_ONLY',
            'note':'Post-hoc observable reanalysis; no new Euler or hardware execution. Sparse fits are not comparable primary results.'}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',required=True,type=Path,action='append',help='Repeatable; original diagnostic ZIP; read-only')
    parser.add_argument('--output-parent',type=Path,default=ROOT.parent)
    args=parser.parse_args(argv)
    archives=[]
    for path in args.archive:
        archives.append(inspect_archive(path.resolve()))  # fail before making destination
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    dest=args.output_parent/(PREFIX+'_'+stamp+'-outputs')
    dest.mkdir(parents=True,exist_ok=False)
    combined={'schema':'A080-FIXED-GROWTH-REANALYSIS-1','version':'v0.3.6',
              'growth_fit_contract':CONTRACT,'growth_fit_contract_sha256':CONTRACT_SHA256,
              'source_archives':archives,'original_archives_unchanged':True,
              'new_euler_execution':False,'gpu_execution_from_reanalysis':False,
              'scientific_status':'UNRESOLVED_REANALYSIS_ONLY'}
    save_json(dest/'GROWTH_REANALYSIS.json',combined)
    lines=['# A080-v0.3.6 fixed-time growth reanalysis','','The original results were **not** replaced or rerun. FIT VALID means only the observation sampling gate, not any physical stability claim.','',
           '| Archive | Device | N | dt_max | n | Raw fit points | New status | New sigma | New delta sigma | Sparse-only candidate delta |','|---|---|---:|---:|---:|---:|---|---:|---:|---:|']
    for a in archives:
        for r in a['rows']:
            f=r['fit_v036'];v=lambda x: '—' if x is None else f'{x:.12g}'
            lines.append(f"| {a['source_archive_name']} | {a['original_device']} | {a['config']['N']} | {a['config']['dt_max']} | {r['n']} | {f['actual_points_in_window']} | {f['status']} | {v(f['sigma'])} | {v(r['delta_sigma_qualified_diagnostic'])} | {v(r['delta_sigma_sparse_only'])} |")
    (dest/'SUMMARY.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    archive=Path(str(dest)+'.zip')
    # deterministic contents and no sensitive private key files
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(dest).as_posix())
    checksum=sha(archive.read_bytes())
    (archive.with_suffix('.zip.sha256')).write_text(checksum+'  '+archive.name+'\n',encoding='utf8')
    print(json.dumps({'status':'REANALYSIS_ONLY','source_archives':len(archives),'output_root':str(dest),
                      'zip':str(archive),'sha256':checksum,'science_executed':False},indent=2))
    return 0

if __name__=='__main__':raise SystemExit(main())
