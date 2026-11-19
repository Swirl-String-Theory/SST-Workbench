#!/usr/bin/env python3
"""Compare an original A080 diagnostic ZIP to a physically mirrored ZIP.

Verifies source ZIP SHA sidecars when present, internal output manifests,
strict scalar parameters (excluding chirality/n-values), and n -> -n parity.
This is a research diagnostic, NOT a Framework science certification.
"""
from __future__ import annotations
import argparse,hashlib,json,math,sys,zipfile
from pathlib import Path
import numpy as np


def sha(data):return hashlib.sha256(data).hexdigest()

def _loadzip(p:Path):
    if not p.is_file():raise FileNotFoundError(str(p))
    side=Path(str(p)+'.sha256')
    actual=sha(p.read_bytes())
    if side.is_file():
        token=side.read_text('utf8').split()[0].lower()
        if token!=actual:raise ValueError('ZIP_SHA256_MISMATCH '+p.name)
    with zipfile.ZipFile(p) as z:
        bad=z.testzip()
        if bad:raise ValueError('ZIP_CRC_MISMATCH '+bad)
        files=set(z.namelist())
        required={'CAMPAIGN_CONFIG.json','GPU_EXECUTION.json','OUTPUT_MANIFEST.json'}
        if not required<=files:raise ValueError('INCOMPLETE_RUN_ZIP '+str(required-files))
        manifest=json.loads(z.read('OUTPUT_MANIFEST.json'))
        for x in manifest['files']:
            path=x['path']
            if path not in files:raise ValueError('OUTPUT_MANIFEST_MISSING '+path)
            raw=z.read(path)
            if sha(raw)!=x['sha256'] or len(raw)!=x['size']:
                raise ValueError('OUTPUT_MANIFEST_HASH_MISMATCH '+path)
        cfg=json.loads(z.read('CAMPAIGN_CONFIG.json'))
        run=json.loads(z.read('GPU_EXECUTION.json'))
        prov=json.loads(z.read('PROVENANCE.json')) if 'PROVENANCE.json' in files else {}
    if not run.get('executed') or len(run.get('results',[]))==0:
        raise ValueError('RUN_NOT_EXECUTED '+p.name)
    return cfg,run,prov,actual


def compare(original:Path,mirror:Path,*,distance_rtol:float=1e-5,sigma_atol:float=1e-5):
    a,x,pa,ha=_loadzip(original)
    b,y,pb,hb=_loadzip(mirror)
    if a.get('chirality','original')!='original' or b.get('chirality')!='mirror':
        raise ValueError('CHIRALITY_LABELS_REQUIRE_ORIGINAL_AND_MIRROR')
    match_keys=('N','box','core','p','q','b','samples','epsilon','t_end','dt_max','cfl','perturbation_mode')
    mismatched={k:[a.get(k,'k1' if k=='perturbation_mode' else None),b.get(k,'k1' if k=='perturbation_mode' else None)]
                for k in match_keys if a.get(k,'k1' if k=='perturbation_mode' else None)!=b.get(k,'k1' if k=='perturbation_mode' else None)}
    if mismatched:raise ValueError('MISMATCHED_PHYSICAL_INPUTS '+repr(mismatched))
    if x.get('provider')!=y.get('provider') or x.get('precision')!=y.get('precision'):
        raise ValueError('MISMATCHED_BACKENDS_NOT_A_PURE_MIRROR_COMPARISON')
    xa={int(z['n']):z for z in x['results']}; ym={int(z['n']):z for z in y['results']}
    if set(ym)!=set(-n for n in xa):raise ValueError('NONMATCHING_TWIST_PAIRS')
    rows=[]
    for n in sorted(xa):
        u,v=xa[n],ym[-n]
        times=np.asarray(u['times'],dtype=float);mirror_times=np.asarray(v['times'],dtype=float)
        equal_times=bool(len(times)==len(mirror_times) and np.allclose(times,mirror_times,atol=1e-12,rtol=0))
        dist_a=np.asarray(u['distance'],dtype=float);dist_b=np.asarray(v['distance'],dtype=float)
        dist_error=(float(np.max(np.abs(dist_a-dist_b))/max(float(np.max(np.abs(dist_a))),1e-30))
            if dist_a.shape==dist_b.shape else math.inf)
        sig_a=u['fit']['sigma'];sig_b=v['fit']['sigma']
        delta_a=u.get('delta_sigma');delta_b=v.get('delta_sigma')
        err_sigma=abs(sig_a-sig_b) if sig_a is not None and sig_b is not None else math.inf
        err_delta=abs(delta_a-delta_b) if delta_a is not None and delta_b is not None else math.inf
        # Helicity is pseudoscalar under a spatial mirror; check initial states.
        H0=u.get('invariants_initial',{}).get('helicity');Hm=v.get('invariants_initial',{}).get('helicity')
        Herror=(abs(H0+Hm)/max(abs(H0),abs(Hm),1e-10)) if H0 is not None and Hm is not None else None
        ok=(equal_times and dist_error<=distance_rtol and err_sigma<=sigma_atol and err_delta<=sigma_atol
            and Herror is not None and Herror<=distance_rtol)
        rows.append({'original_n':n,'mirror_n':-n,'time_grid_match':equal_times,
             'max_rel_distance_error':dist_error,'abs_sigma_error':err_sigma,
             'abs_delta_sigma_error':err_delta,'relative_odd_helicity_error':Herror,
             'status':'PASS_PARITY_ONLY' if ok else 'FAIL_PARITY'})
    return {'schema':'A080-CHIRALITY-MIRROR-RUN-COMPARE-1',
        'status':'PASS_MIRROR_PARITY_DIAGNOSTIC_ONLY' if all(r['status']=='PASS_PARITY_ONLY' for r in rows) else 'FAIL_MIRROR_PARITY',
        'original_zip_sha256':ha,'mirror_zip_sha256':hb,'original_backend':x.get('actual_backend'),
        'mirror_backend':y.get('actual_backend'),'measurement_contract':'matched physical inputs and actual integrated timestamps',
        'numerical_tolerances':{'relative_distance':distance_rtol,'absolute_sigma':sigma_atol},
        'rows':rows,'physics_certified':False,'framework_native_worker_attested':False,
        'physical_vorticity_line_winding':'UNRESOLVED_NOT_MEASURED',
        'interpretation':'Original twist n is paired with mirror -n. Delta sigma is NOT sign-flipped.'}


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--original',type=Path,required=True)
    ap.add_argument('--mirror',type=Path,required=True)
    ap.add_argument('--output',type=Path,default=None)
    ap.add_argument('--distance-rtol',type=float,default=1e-5)
    ap.add_argument('--sigma-atol',type=float,default=1e-5)
    args=ap.parse_args(argv)
    if not (0<args.distance_rtol<=1e-2 and 0<args.sigma_atol<=1e-2):
        ap.error('invalid tolerances')
    r=compare(args.original,args.mirror,distance_rtol=args.distance_rtol,sigma_atol=args.sigma_atol)
    payload=json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+'\n'
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open('x',encoding='utf8') as f:f.write(payload)
    print(payload)
    return 0 if r['status']=='PASS_MIRROR_PARITY_DIAGNOSTIC_ONLY' else 3

if __name__=='__main__':raise SystemExit(main())
