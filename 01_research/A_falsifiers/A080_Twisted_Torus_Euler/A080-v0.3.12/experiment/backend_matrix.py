"""Framework v1.1.2: native C++ FP64 reference plus actual PyTorch GPU FFT/RK4 science.

For FULL/CERTIFY the 3D Euler solver runs in C++ and on the explicitly selected GPU.
Intel XPU FP32 is screening only (not the framework native DD32 policy).
No fake GPU, precision fallback or Python CPU emulation is claimed. Scientific qualification
is UNRESOLVED until the required independent second backend and convergence.
"""
from __future__ import annotations
import hashlib
import os
import json
from pathlib import Path
from sst_falsifier import progress
from experiment.euler_cpp import execute as execute_cpp


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    root=Path(root)
    out=Path(output_dir)
    science=out  # already output_root/backend_science from Framework adapter
    science.mkdir(parents=True,exist_ok=True)
    full=mode.upper() in {'FULL','CERTIFY'}
    config=root/'configs'/('full_protocol.json' if full else 'smoke.json')
    c=json.loads(config.read_text(encoding='utf-8'))
    records={}
    for idx,kind in enumerate(('cpp','py','gpu')):
        with progress.phase('BACKEND',completed=idx,total=3,backend=kind):
            if kind=='cpp':
                # Native module is compiled/hashed by BACKEND_PREFLIGHT; no fallback.
                from native_ext import _sst_native
                binary=Path(_sst_native.__file__)
                src=root/'native'/'cpp'/'native.cpp'
                from experiment.euler_cpp import execute
                result=execute(c,case_dir=science/'cpp_cases')
                obs=[x['fit']['sigma'] for x in result['results']]
                if any(x is None for x in obs):
                    # Missing slopes are valid diagnostic data but cannot count as
                    # certified scientific observable. Explicitly fail-closed.
                    records[kind]={'executed':False,'reason':'INSUFFICIENT_GROWTH_FIT_POINTS'}
                    (science/'cpp_diagnostic.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
                    continue
                ev={'executed':True,'actual_backend':'pybind11','precision':'float64',
                    'physical_final_time':c['t_end'],'input_sha256':sha(config),
                    'compiled_binary_sha256':sha(binary),'observable':obs,
                    'kernel_source_sha256':sha(src),
                    'scientific_qualification':'UNRESOLVED_DIAGNOSTIC_ONLY',
                    'result':result}
                evidence=science/'cpp.json'
                evidence.write_text(json.dumps(ev,indent=2,sort_keys=True)+'\n',encoding='utf-8')
                records['cpp']={'executed':True,'actual_backend':'pybind11','precision':'float64',
                    'source_path':'native/cpp/native.cpp','source_sha256':sha(src),
                    'evidence_path':'backend_science/cpp.json','evidence_sha256':sha(evidence),
                    'input_sha256':sha(config),'observable':obs}
            elif kind=='py' and not full and os.environ.get('A080_BASIC_PYTHON_PARITY','0')=='1':
                # Short matched N=16 parity reference; never run costly N=128 Python.
                from experiment.euler_twist import execute
                data=execute(c)
                obs=[x['fit']['sigma'] for x in data['results']]
                if any(x is None for x in obs):
                    records['py']={'executed':False,'reason':'INSUFFICIENT_GROWTH_FIT_POINTS'}
                    continue
                src=root/'experiment'/'euler_twist.py'
                ev={'executed':True,'actual_backend':'python','precision':'float64',
                    'physical_final_time':c['t_end'],'input_sha256':sha(config),
                    'observable':obs,'scientific_qualification':'DIAGNOSTIC_PARITY_ONLY',
                    'result':data}
                evidence=science/'py.json'
                evidence.write_text(json.dumps(ev,indent=2,sort_keys=True)+'\n',encoding='utf-8')
                records['py']={'executed':True,'actual_backend':'python','precision':'float64',
                    'source_path':'experiment/euler_twist.py','source_sha256':sha(src),
                    'evidence_path':'backend_science/py.json','evidence_sha256':sha(evidence),
                    'input_sha256':sha(config),'observable':obs}
            elif kind=='gpu':
                provider=str(cfg.get('gpu',{}).get('provider','intel'))
                precision=str(cfg.get('gpu',{}).get('precision','unknown'))
                # No silent FP32 fallback from a DD32/FP64 frozen precision policy.
                if precision!='float32':
                    records[kind]={'executed':False,'reason':
                        'GPU_PRECISION_POLICY_UNSUPPORTED_BY_A080_TORCH_KERNEL; expected explicit float32, got '+precision}
                    continue
                if not devices.get('gpu',{}).get('available',False):
                    records[kind]={'executed':False,'reason':
                        'GPU_DEVICE_NOT_READY; no CPU fallback; see BACKEND_PREFLIGHT'}
                    continue
                try:
                    from experiment.euler_gpu import execute_gpu
                    result=execute_gpu(c,provider=provider,case_dir=science/'gpu_cases')
                    obs=[x['fit']['sigma'] for x in result['results']]
                    if any(x is None for x in obs):
                        records[kind]={'executed':False,'reason':'GPU_INSUFFICIENT_GROWTH_FIT_POINTS'}
                        (science/'gpu_diagnostic.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
                        continue
                    device_type='xpu' if provider=='intel' else 'cuda'
                    if result.get('device_type')!=device_type or result.get('precision')!='float32':
                        raise RuntimeError('GPU device/precision attestation mismatch')
                    src=root/'experiment'/'euler_gpu.py'
                    actual='torch_xpu' if provider=='intel' else 'torch_cuda'
                    ev={'executed':True,'actual_backend':actual,'precision':'float32',
                        'device_type':device_type,'device_name':result['device_name'],
                        'physical_final_time':c['t_end'],'input_sha256':sha(config),
                        'observable':obs,'scientific_qualification':'SCREENING_ONLY_NOT_DD32',
                        'result':result}
                    evidence=science/'gpu.json'
                    evidence.write_text(json.dumps(ev,indent=2,sort_keys=True)+'\n',encoding='utf8')
                    records[kind]={'executed':True,'actual_backend':actual,'precision':'float32',
                        'source_path':'experiment/euler_gpu.py','source_sha256':sha(src),
                        'evidence_path':'backend_science/gpu.json','evidence_sha256':sha(evidence),
                        'input_sha256':sha(config),'observable':obs}
                except Exception as ex:
                    # Keep actual CPP results. Never claim a GPU run if any GPU kernel fails.
                    err={'status':'GPU_KERNEL_FAILURE_FAIL_CLOSED',
                        'type':type(ex).__name__,'message':str(ex)}
                    (science/'gpu_error.json').write_text(json.dumps(err,indent=2)+'\n',encoding='utf8')
                    records[kind]={'executed':False,'reason':'GPU_KERNEL_FAILURE_FAIL_CLOSED: '+str(ex)}
            else:
                records[kind]={'executed':False,
                    'reason':'PYTHON_SCIENCE_DISABLED_BY_DEFAULT; opt-in BASIC with A080_BASIC_PYTHON_PARITY=1'}
    return records
