"""v0.3.1 scientific backend matrix - thermomagnetic transient, not static field reuse.
All lanes share hashed magnetostatic response coefficients from the v0.1.4
reference; independent lanes solve the time integration, thermal susceptibility
force/torque coupling and 6DOF linear motion. No measured data or SST closure.
"""
from __future__ import annotations
import hashlib,json,sys
from pathlib import Path
import numpy as np
from experiment.magnetostatics import config_objects
from experiment.photothermal import read_input,linearized_mechanics,simulate_coupled,thermal_arrays

def _hash(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _science_inputs(root):
    base,cfg=read_input(root);mag,g=config_objects(base)
    mech=linearized_mechanics(mag,g,cfg);th=thermal_arrays(g,cfg)
    n=int(cfg['heat']['grid_n']);dt=float(cfg['heat']['dt_s'])
    cp=np.asarray([round(t/dt) for t in cfg['heat']['checkpoint_times_s']],dtype=np.int32)
    d=np.array([cfg['mechanics']['damping_translation_N_s_m']]*3+
             [cfg['mechanics']['damping_rotation_N_m_s_rad']]*3)
    inp={'grid_n':n,'diff':float(th['diff']),'loss_rate':float(th['loss_rate']),
      'dx':float(th['dx']),'dy':float(th['dy']),'dt':dt,'steps':int(th['steps']),
      'on_step':int(round(cfg['laser']['turn_on_s']/dt)),
      'off_step':int(round(cfg['laser']['turn_off_s']/dt)),
      'checkpoints':cp,'heat_source_K_s':np.ascontiguousarray(th['heat_source_K_s'],float),
      'sensitivity':np.ascontiguousarray(mech['sensitivity'],float),
      'K':np.ascontiguousarray(mech['K'],float),
      'mass_inertia':np.ascontiguousarray(mech['mass_inertia'],float),
      'damping':np.ascontiguousarray(d,float),
      'baseline_residual':np.ascontiguousarray(mech['baseline_residual'],float)}
    digest=hashlib.sha256(b'A083-v0.3.1 photothermal science\0')
    digest.update((Path(root)/'configs'/'baseline.json').read_bytes())
    digest.update((Path(root)/'configs'/'photothermal.json').read_bytes())
    for key in sorted(inp):digest.update(key.encode()+b'\0'+np.ascontiguousarray(inp[key]).tobytes())
    return mag,g,cfg,mech,inp,digest.hexdigest()

def reference_matrix(mag,g,cfg,mech):
    out=simulate_coupled(mag,g,cfg,mech)
    q=np.array([x['displacement_m']+x['rotation_rad'] for x in out['checkpoints']])
    f=np.array([x['thermal_force_N']+x['thermal_torque_Nm'] for x in out['checkpoints']])
    return np.column_stack([out['temperatures_K'],q,f])

def normalized(arr,n):
    out=np.asarray(arr,dtype=np.float64).copy()
    if out.ndim!=2 or out.shape[1]!=n*n+12:raise ValueError('photothermal observable must be checkpoints x (N^2+12)')
    out[:,:n*n]/=1.0 # K
    qsc=np.array([1e-6,1e-6,1e-6,1e-4,1e-4,1e-4])
    fsc=np.array([1e-8,1e-8,1e-8,1e-13,1e-13,1e-13])
    out[:,n*n:n*n+6]/=qsc
    out[:,n*n+6:]/=fsc
    return out.ravel()

def _record(root,out,kind,backend,src,digest,data,meta=None):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    obs=normalized(data,int(round(np.sqrt(data.shape[1]-12))))
    if not np.isfinite(obs).all():raise RuntimeError('nonfinite scientific vector')
    evidence={'schema':'A083-PHOTOTHERMAL-BACKEND-2','evidence_class':'synthetic_control',
      'scope':'thermal grid + susceptibility-induced forces/torques + linearized six-DOF trajectory',
      'actual_backend':backend,'executed':True,'input_sha256':digest,
      'physical_final_time':float(data.shape[0]) if False else 0.08,
      'observable':obs.tolist(),'precision':'dd32-fp32x2' if kind=='gpu' else 'float64',
      'normalization':{'temperature_K':1.0,'translations_m':1e-6,
                       'angles_rad':1e-4,'forces_N':1e-8,'torques_Nm':1e-13},
      'kernel_source_sha256':_hash(src)}
    if meta:evidence.update(meta)
    dest=out/(kind+'.json');dest.write_text(json.dumps(evidence,sort_keys=True,indent=2,allow_nan=False)+'\n')
    return {'executed':True,'actual_backend':backend,'source_path':str(src),
      'source_sha256':_hash(src),'evidence_path':str(dest),'evidence_sha256':_hash(dest),
      'observable':evidence['observable'],'input_sha256':digest}

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    root=Path(root).resolve();out=Path(output_dir)
    magnet,graphite,thermal,mech,inp,digest=_science_inputs(root)
    result={}; n=inp['grid_n']
    for kind in ('py','cpp','gpu'):
        dev=devices.get(kind,{})
        if not dev.get('available'):
            result[kind]={'executed':False,'reason':'backend/hardware not available','probe_status':dev.get('status')}
            continue
        try:
            if kind=='py':
                data=reference_matrix(magnet,graphite,thermal,mech)
                result[kind]=_record(root,out,kind,'python',root/'experiment'/'photothermal.py',digest,data,
                      {'python':sys.version.split()[0],'device_type':'cpu'})
            elif kind=='cpp':
                from native_ext import _sst_native
                if not hasattr(_sst_native,'photothermal_dynamics'):raise RuntimeError('C++ photothermal kernel absent')
                data=_sst_native.photothermal_dynamics(inp['heat_source_K_s'],inp['sensitivity'],
                   inp['K'],inp['mass_inertia'],inp['damping'],inp['baseline_residual'],n,inp['dt'],inp['steps'],
                   inp['on_step'],inp['off_step'],inp['diff'],inp['loss_rate'],inp['dx'],inp['dy'],inp['checkpoints'])
                binary=dev.get('modules',[{}])[0].get('sha256')
                if not binary:raise RuntimeError('compiler binary not attested')
                result[kind]=_record(root,out,kind,'pybind11',root/'native'/'cpp'/'native.cpp',digest,data,
                     {'compiled_binary_sha256':binary,'device_type':'cpu'})
            else:
                if cfg.get('gpu',{}).get('provider','intel')!='intel' or cfg.get('gpu',{}).get('precision','dd32') not in ('dd32','auto'):
                    raise RuntimeError('A083-v0.3.1 supports native Intel DD32 only, no fallback')
                from experiment.sycl_thermal import run_gpu
                data,meta=run_gpu(root,inp)
                result[kind]=_record(root,out,kind,'sycl-native-dd32',root/'native'/'cpp'/'sycl_worker.cpp',digest,data,meta)
        except Exception as e:
            result[kind]={'executed':False,'reason':'scientific kernel NOT executed/failed',
                          'error':type(e).__name__+': '+str(e)}
    return result
