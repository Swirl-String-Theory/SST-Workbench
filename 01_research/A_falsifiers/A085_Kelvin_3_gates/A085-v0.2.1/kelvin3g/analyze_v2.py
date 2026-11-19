"""Pair two exact-origin Euler velocity datasets; report no science without gates."""
from __future__ import annotations
import argparse,csv,datetime,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from .physics import cascade_metrics,core_match,force_orientation_metrics
from .bridge import digest,verify_seeds

def read_case(folder):
    p=Path(folder).resolve();md=json.loads((p/'RUN_METADATA.json').read_text())
    f=p/'SNAPSHOTS.npz'
    if digest(f)!=md['dataset_sha256']:raise ValueError('DATASET_SHA256_MISMATCH')
    if md.get('provider')!='a075' or md.get('geometry')!='ruban':raise ValueError('WRONG_PROVIDER')
    with np.load(f,allow_pickle=False) as raw:
        fields=np.asarray(raw['velocity']);t=np.asarray(raw['time']);events=np.asarray(raw['encounter_count'])
        box=float(raw['box_length']);k=float(raw['cutoff_k']);rho=float(raw['density'])
    if fields.ndim!=5 or not np.isfinite(fields).all() or not np.isfinite(t).all():raise ValueError('INVALID_FIELDS')
    if md.get('n')!=fields.shape[1] or md.get('box_length')!=box:raise ValueError('INCORRECT_GRID_METADATA')
    if len(t)!=len(fields) or np.any(np.diff(t)<=0):raise ValueError('MISMATCHED_TIMESTAMPS')
    return {'folder':str(p),'metadata':md,'velocity':fields,'time':t,'encounters':events,'box':box,'k':k,'rho':rho,'sha':digest(f)}

def analyze(reference,arc,forces_csv=None,*,planes=10,theta_points=32):
    verify_seeds()
    r=read_case(reference);g=read_case(arc)
    if r['metadata']['actual_backend']!='CPU_REFERENCE_NUMPY_FP64':raise ValueError('REFERENCE_LANE_NOT_CPU_FP64')
    if g['metadata']['actual_backend']!='INTEL_ARC_XPU_EULER_FP32_TRACER_DD32':raise ValueError('ARC_LANE_NOT_UPSTREAM_XPU')
    for key in ['n','box_length','a075_gaussian_core_width','t_final','dt','seed_sha256','steps']:
        if r['metadata'][key]!=g['metadata'][key]:raise ValueError(f'UNMATCHED_PAIR_{key}')
    if r['velocity'].shape!=g['velocity'].shape or not np.allclose(r['time'],g['time'],rtol=0,atol=1e-12):raise ValueError('MISMATCHED_SNAPSHOT_SAMPLING')
    if abs(r['k']-g['k'])>1e-12:raise ValueError('DIFFERENT_PHYSICAL_CUTOFF_K')
    rel=[float(np.linalg.norm(a.astype(np.float64)-b.astype(np.float64))/max(np.linalg.norm(a),1e-30)) for a,b in zip(r['velocity'],g['velocity'])]
    k_ref=cascade_metrics(r['velocity'],r['box'],r['k'],r['rho']);k_gpu=cascade_metrics(g['velocity'],g['box'],g['k'],g['rho'])
    k_ref['time']=r['time'].tolist();k_gpu['time']=g['time'].tolist()
    # Real Ruban seed, not passive tracer path. Initial geometry is not material core.
    from tools.extract_core_profile import extract
    seed=Path(__file__).resolve().parents[1]/'seeds/RUBAN_T23_B0_0p154_N2048_EQUAL_ARCLENGTH.xyz'
    xyz=np.loadtxt(seed,usecols=(0,1,2))
    a=r['metadata']['a075_gaussian_core_width']
    radii=np.linspace(.3*a,2.2*a,48)
    rprof=extract(r['velocity'][0],xyz,radii,r['box'],origin='centered_cell',planes=planes,theta_points=theta_points)
    gprof=extract(g['velocity'][0],xyz,radii,g['box'],origin='centered_cell',planes=planes,theta_points=theta_points)
    c_ref=core_match(rprof['r'],rprof['vtheta'],a)
    c_gpu=core_match(gprof['r'],gprof['vtheta'],a)
    out={'schema':'KELVIN-THREE-GATES-MATCHED-DIAGNOSTIC-2','version':'v0.2.1',
       'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'overall_scientific_status':'UNRESOLVED',
       'evidence':{'reference':{'path':r['folder'],'sha256':r['sha']},'arc':{'path':g['folder'],'sha256':g['sha']}},
       'backend_paths':{'reference':r['metadata']['actual_backend'],'arc':g['metadata']['actual_backend']},
       'precision':{'reference':'Euler FP64 NumPy','arc':'Euler FP32/complex64; DD32 tracer position ONLY',
                    'full_euler_dd32_verified':False},
       'parity':{'relative_l2_by_snapshot':rel,'max_relative_l2':max(rel),'scientific_independent_fp64_vs_DD32_euler':'BLOCKED'},
       'K01':{'status':'BLOCKED','reason':'Only isolated Ruban: 0 observed encounters. No localized intrinsic mode decomposition or fully-DD32 GPU Euler.',
             'reference':k_ref,'arc':k_gpu,'encounter_count':r['encounters'].tolist()},
       'K02':{'status':'UNRESOLVED','reason':'Local cross-section diagnostic only. No independent material core or inner/outer interface; overlap and curvature not controlled.',
             'reference':{'core_match':c_ref,'profile':rprof},'arc':{'core_match':c_gpu,'profile':gprof}},
       'K03':{'status':'BLOCKED','reason':'No independent physical force law derived from Euler: cross-energy proxy invalid for gravity.', 'force_metrics':None}}
    if forces_csv:
        with Path(forces_csv).open(newline='',encoding='utf-8-sig') as fh:rows=list(csv.DictReader(fh))
        out['K03']['force_metrics']=force_orientation_metrics(rows)
        out['K03']['status']='UNRESOLVED'
        out['K03']['reason']='Force statistics computed; source authority, kernel parity, universality and asymptotic convergence not independently certified.'
        out['evidence']['forces']={'path':str(Path(forces_csv).resolve()),'sha256':digest(forces_csv)}
    return out

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',required=True);p.add_argument('--arc',required=True)
    p.add_argument('--forces-csv');p.add_argument('--out',required=True)
    p.add_argument('--planes',type=int,default=10);p.add_argument('--theta-points',type=int,default=32)
    args=p.parse_args(argv)
    try:
        out=Path(args.out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
        if out.exists():raise FileExistsError('CREATE_ONLY_OUTPUT')
        z=analyze(args.reference,args.arc,args.forces_csv,planes=args.planes,theta_points=args.theta_points)
        out.write_text(json.dumps(z,indent=2,allow_nan=False,default=str)+'\n',encoding='utf-8')
        print(json.dumps({'status':'METRICS_COMPUTED','science':'UNRESOLVED','result':str(out)},indent=2))
    except Exception as exc:print(f'BLOCKED {type(exc).__name__}: {exc}',file=sys.stderr);return 3
    return 0
if __name__=='__main__':raise SystemExit(main())
