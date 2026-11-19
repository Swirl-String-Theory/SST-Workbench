"""Statistical model falsifier: passive marker length is NOT a vortex-core material boundary.
Only analyze externally computed trajectory files with verified signed output manifests.
"""
from __future__ import annotations
import json,math,hashlib
from pathlib import Path, PurePosixPath
import numpy as np
from scipy.optimize import curve_fit
from scipy.signal import find_peaks

class InvalidEvidence(RuntimeError): pass

def model_exp(t,qsat,tau):
    return qsat*(-np.expm1(-np.asarray(t)/tau))

def polygon_length(trace):
    xyz=np.asarray(trace,float)
    return np.linalg.norm(np.roll(xyz,-1,axis=-2)-xyz,axis=-1).sum(axis=-1)

def nonlocal_minimum(points,skip=4):
    x=np.asarray(points,float);n=len(x)
    if n<2*skip+4:return float('nan')
    j=np.arange(n)
    mask=np.abs(j[:,None]-j[None,:]);mask=np.minimum(mask,n-mask)>skip
    v=x[:,None,:]-x[None,:,:]
    return float(np.sqrt(np.min(np.sum(v*v,axis=-1)[mask])))

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def verify_provider_run(path,requested_backend):
    path=Path(path).resolve()
    man=json.loads((path/'RUN_MANIFEST.json').read_text())
    hashes=json.loads((path/'OUTPUT_MANIFEST.json').read_text())['files']
    if not hashes:raise InvalidEvidence('EMPTY_OUTPUT_MANIFEST')
    for rel,digest in hashes.items():
        # Windows-generated manifests use backslashes even when audited on POSIX.
        # Normalize separators and reject traversal before joining.
        pos=PurePosixPath(rel.replace('\\','/'))
        if pos.is_absolute() or '..' in pos.parts or ':' in str(pos):
            raise InvalidEvidence('UNSAFE_OUTPUT_MANIFEST_PATH '+rel)
        p=path.joinpath(*pos.parts).resolve()
        if not p.is_relative_to(path) or not p.is_file() or sha(p)!=digest:
            raise InvalidEvidence('HASH_MISMATCH '+rel)
    if man.get('provider')!='a075' or man.get('case')!='ruban':raise InvalidEvidence('NOT_A075_RUBAN')
    if requested_backend=='py':
        if man.get('schema')!='SST-EULER-TRAJECTORY-RESOLUTION-1':raise InvalidEvidence('NOT_PINNED_CPU_EULER')
    elif requested_backend=='arc':
        if man.get('schema')!='SST-EULER-XPU-TRAJECTORY-1' or not man.get('actual_xpu_run') or man.get('status')!='GPU_EXECUTED_SCREEN_ONLY':
            raise InvalidEvidence('NO_ACTUAL_ARC_SCIENCE_EXECUTION')
        if man.get('precision_authority')!='FP32_FFT_EULER_SCREENING_ONLY':raise InvalidEvidence('UNEXPECTED_GPU_PRECISION')
    elif requested_backend=='cuda':
        if man.get('schema')!='SST-SATURATION-CUDA-TRAJECTORY-2' or man.get('device_type')!='cuda' or not man.get('actual_cuda_execution'):
            raise InvalidEvidence('NO_ACTUAL_CUDA_SCIENCE_EXECUTION')
    else:raise InvalidEvidence('UNKNOWN_BACKEND')
    with np.load(path/'trial_0000'/'trajectory.npz',allow_pickle=False) as f:
        t=np.asarray(f['times_solver'],float)
        x=np.asarray(f['positions_unwrapped_solver'],float)
        seed=np.asarray(f['initial_seed_positions_solver'],float)
    if len(t)<3 or t[0]!=0 or np.any(np.diff(t)<=0) or x.shape!=(len(t),len(seed),3) or not np.all(np.isfinite(x)):
        raise InvalidEvidence('INVALID_TRAJECTORY_ARRAY')
    if not np.allclose(x[0],seed,rtol=0,atol=5e-7):raise InvalidEvidence('INITIAL_TRACE_MISMATCH')
    return {'manifest':man,'t':t,'x':x,'q':polygon_length(x)/polygon_length(x[0])-1,'source':str(path),
            'sha256':sha(path/'trial_0000'/'trajectory.npz')}

def aicc(y,yhat,k):
    n=len(y)
    if n<=k+1:return float('inf')
    mse=max(float(np.mean((y-yhat)**2)),1e-30)
    return n*np.log(mse)+2*k+2*k*(k+1)/(n-k-1)

def model_selection(t,q,minimum_samples=16,holdout_fraction=.25,delta_aicc=6.,minimum_saturation=.9,minimum_amplitude=.003):
    t=np.asarray(t,float);q=np.asarray(q,float)
    result={'candidate':'Q=Q_sat*(1-exp(-t/tau))','t0':0,'status':'INCONCLUSIVE', 'models':{}}
    if len(t)<minimum_samples:
        result['reason']='INSUFFICIENT_TIME_SAMPLES';return result
    if len(t)!=len(q) or t[0]!=0 or np.any(np.diff(t)<=0) or not np.all(np.isfinite(q)):
        result['status']='INVALID_INPUT';result['reason']='BAD_TIME_OR_Q';return result
    n=max(8,int(len(t)*(1-holdout_fraction)));tr=t[:n];qr=q[:n]
    params={}
    params['zero']=(np.zeros_like(t),0,{})
    coeff=np.dot(tr,qr)/max(np.dot(tr,tr),1e-30)
    params['linear']=(coeff*t,1,{'slope':float(coeff)})
    quad=np.linalg.lstsq(np.column_stack((tr,tr**2)),qr,rcond=None)[0]
    params['quadratic']=(quad[0]*t+quad[1]*t**2,2,{'a':float(quad[0]),'b':float(quad[1])})
    try:
        bounds=max(.0001,20*np.max(abs(q)))
        tau0=max(.1*t[-1],1e-12)
        c,_=curve_fit(model_exp,tr,qr,p0=(float(q[-1]) or 1e-6,tau0),
                      bounds=([-bounds,t[-1]/1000],[bounds,t[-1]*100]),maxfev=30000)
        params['exponential']=(model_exp(t,*c),2,{'Q_sat':float(c[0]),'tau':float(c[1]),'saturation_fraction':float(1-math.exp(-t[-1]/c[1]))})
    except (RuntimeError,ValueError,OverflowError) as e:result['fit_error']=repr(e)
    for name,(pred,k,pp) in params.items():
        result['models'][name]={'aicc_train':aicc(qr,pred[:n],k),'holdout_rmse':float(np.sqrt(np.mean((q[n:]-pred[n:])**2))), 'parameters':pp}
    best=min(result['models'],key=lambda name:result['models'][name]['aicc_train'])
    result['best_aicc']=best
    result['status']='SCREEN_ONLY' if 'exponential' in params else 'FIT_FAILURE'
    if 'exponential' in params:
        e=result['models']['exponential'];others=[v for k,v in result['models'].items() if k!='exponential']
        result['exponential_beats_controls']=bool(min(x['aicc_train'] for x in others)-e['aicc_train']>=delta_aicc and
                  e['holdout_rmse']<min(x['holdout_rmse'] for x in others) and
                  e['parameters']['saturation_fraction']>=minimum_saturation and abs(e['parameters']['Q_sat'])>=minimum_amplitude)
    return result

def events_from_trajectory(x,minimum_events=3):
    values=np.array([nonlocal_minimum(frame) for frame in x]);finite=np.all(np.isfinite(values))
    if not finite:return {'count':0,'status':'NOT_EVALUABLE','reason':'INSUFFICIENT_MARKER_COUNT'}
    base=max(values[0],1e-12)
    events,_=find_peaks(-values,prominence=0.02*base,distance=2)
    return {'count':int(len(events)),'index':events.tolist(),'distance_min_over_initial':float(values.min()/base),
            'status':'SUFFICIENT_INTERACTIONS' if len(events)>=minimum_events else 'NOT_EVALUABLE',
            'definition':'local minima in non-neighbor vertex-to-vertex distance; not collision/reconnection evidence'}

def compare(reference,gpu,framework_root,parity_gate):
    from .contract import framework_parity
    if reference['x'].shape!=gpu['x'].shape or not np.array_equal(reference['t'],gpu['t']):
        raise InvalidEvidence('MISMATCHED_TIMES_OR_MARKERS')
    if not np.allclose(reference['x'][0],gpu['x'][0],atol=5e-7,rtol=0):
        raise InvalidEvidence('MISMATCHED_INITIAL_SEED')
    shared=framework_parity(gpu['x'],reference['x'],parity_gate,framework_root)
    return {'framework_backend_parity':shared,'q_max_absolute_disagreement':float(np.max(abs(gpu['q']-reference['q']))),
            'physical_final_time':float(reference['t'][-1]),'sample_count':len(reference['t']),
            'status':'NUMERICAL_PARITY_SCREEN_PASS' if shared['pass'] else 'NUMERICAL_PARITY_SCREEN_FAIL'}
