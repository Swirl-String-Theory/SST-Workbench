"""A083-v0.1.3 independent science execution for framework 1.1.2 G10.

Only actual independently executed kernels can set executed=True.
The comparison is synthetic magnetostatic parity, NOT empirical SST support.
"""
from __future__ import annotations
import hashlib,json,math,sys,platform
from pathlib import Path
import numpy as np
from experiment.magnetostatics import config_objects,magnetic_face_nodes,field_numpy
from sst_falsifier import progress

ORDER=16

def _hash(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _inputs(root):
    root=Path(root)
    cf=root/'configs'/'baseline.json'
    cfg=json.loads(cf.read_text(encoding='utf8'))
    magnet,_=config_objects(cfg)
    sources,weights=magnetic_face_nodes(magnet,ORDER)
    source4=np.ascontiguousarray(np.column_stack((sources,weights)),dtype='<f8')
    grid=np.linspace(-0.0011,0.0011,5)
    points=np.array([(x,y,z) for z in (.00065,.00130) for x in grid for y in grid],dtype='<f8')
    digest=hashlib.sha256(b'A083-v0.1.3 scientific finite-face field\0'
              +cf.read_bytes()+ORDER.to_bytes(4,'little')+source4.tobytes()+points.tobytes()).hexdigest()
    return magnet,source4,points,digest

def _evidence(root,out,kind,actual,source,input_id,value,extras=None):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    observable=np.asarray(value,dtype=np.float64).reshape(-1).tolist()
    if len(observable)!=150 or not np.isfinite(observable).all():
        raise ValueError('invalid scientific observable shape/nonfinite')
    data={'schema':'A083-SCIENTIFIC-BACKEND-1','experiment':'SYNTHETIC_MAXWELL_FIELD_ONLY',
          'actual_backend':actual,'executed':True,'input_sha256':input_id,
          'precision':('dd32-fp32x2' if kind=='gpu' else 'float64'),
          'physical_final_time':None,'observable':observable,
          'evidence_class':'synthetic_control','framework_science_claim':'NUMERICAL_PARITY_ONLY',
          'kernel_source_sha256':_hash(source)}
    if extras:data.update(extras)
    path=out/(kind+'.json')
    path.write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf8')
    return {'executed':True,'actual_backend':actual,'source_path':str(source),
            'source_sha256':_hash(source),'evidence_path':str(path),
            'evidence_sha256':_hash(path),'observable':observable,'input_sha256':input_id}

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    root=Path(root).resolve();out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    magnet,sources,points,input_id=_inputs(root)
    scale=magnet.remanence_T/(4*math.pi)
    result={}
    for kind in ('py','cpp','gpu'):
        dev=devices.get(kind,{})
        if not dev.get('available'):
            result[kind]={'executed':False,'reason':'backend unavailable; no hardware claim',
                          'probe_status':dev.get('status','BLOCKED')}
            continue
        try:
            if kind=='py':
                value=field_numpy(points,magnet,ORDER)
                source=root/'experiment'/'magnetostatics.py'
                result[kind]=_evidence(root,out,kind,'python',source,input_id,value,
                      {'precision':'float64','device_type':'cpu','python':sys.version.split()[0]})
            elif kind=='cpp':
                from native_ext import _sst_native
                if not hasattr(_sst_native,'magnet_field'):
                    raise RuntimeError('A083 native pybind science kernel missing')
                value=_sst_native.magnet_field(sources,points,scale)
                binary=dev.get('modules',[{}])[0].get('sha256')
                if not binary:raise RuntimeError('preflight pybind binary identity missing')
                source=root/'native'/'cpp'/'native.cpp'
                result[kind]=_evidence(root,out,kind,'pybind11',source,input_id,value,
                     {'compiled_binary_sha256':binary,'device_type':'cpu','precision':'float64'})
            else:
                provider=cfg.get('gpu',{}).get('provider','intel')
                precision=cfg.get('gpu',{}).get('precision','dd32')
                if provider!='intel' or precision!='dd32':
                    raise RuntimeError('only native Intel Arc SYCL DD32 scientific implementation exists in v0.1.3')
                from experiment.sycl_magnet import field_intel_native_dd32
                value,meta=field_intel_native_dd32(root,sources,points,scale)
                source=root/'native'/'cpp'/'sycl_worker.cpp'
                result[kind]=_evidence(root,out,kind,'sycl-native-dd32',source,input_id,value,meta)
        except Exception as e:
            result[kind]={'executed':False,'error':f'{type(e).__name__}: {e}',
                          'reason':'scientific kernel failed; not counted'}
    return result
