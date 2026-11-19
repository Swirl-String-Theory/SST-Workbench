"""v1.1.0 2-of-3 execution contract; hardware probes are NOT science evidence.

Categories: Python FP64, C++/pybind11, GPU (Intel XPU default / CUDA opt-in).
An absent adapter is a genuine blocked qualification, never fabricated execution.
"""
from __future__ import annotations
import hashlib, importlib.util, json, math, os, platform, sys
from pathlib import Path
from .util import write_json

BACKENDS=('py','cpp','gpu')
def resolve_gpu_precision(provider, requested='auto'):
    """Freezeable provider policy, never based on the outcome of an attempted kernel.

    auto: Intel -> DD32, NVIDIA -> native IEEE binary64.
    No implicit fallbacks when the selected native worker is unavailable.
    """
    if provider not in ('intel','cuda'):raise ValueError('GPU provider must be intel or cuda')
    if requested=='auto':return 'dd32' if provider=='intel' else 'float64'
    if requested=='float64' and provider!='cuda':
        raise ValueError('Native FP64 requires CUDA; select DD32 for Intel Arc')
    if requested not in ('dd32','float32','float64'):
        raise ValueError('GPU precision must be auto, float32, dd32 or float64')
    return requested

SCHEMA='SST-BACKEND-MATRIX-2OF3-v1.1.0'

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _python_probe():
    try:
        import numpy as np
        x=np.ones((8,8,8),dtype=np.float64); y=np.fft.fftn(x)
        ok=bool(np.isfinite(y).all() and abs(y[0,0,0]-512)<1e-10)
        return {'available':ok,'status':'DEVICE_READY' if ok else 'BLOCKED','actual':'numpy.cpu','precision':'float64','numpy':np.__version__,'scientific_execution':False}
    except Exception as e:return {'available':False,'status':'BLOCKED','reason':f'{type(e).__name__}: {e}','scientific_execution':False}

def _cpp_probe(root):
    try:
        from .native_build import build_pybind
        found=importlib.util.find_spec('pybind11') is not None
        source=root/'native'/'cpp'/'native.cpp'
        if not found or not source.is_file():
            return {'available':False,'status':'BLOCKED','reason':'pybind11 or native.cpp missing','scientific_execution':False}
        build=None
        if os.environ.get('SST_DISABLE_NATIVE_AUTOBUILD','0')!='1':
            try:build=build_pybind(root,verbose=False).to_dict()
            except Exception as ex:build={'success':False,'error':f'{type(ex).__name__}: {ex}'}
        compiled=list((root/'native_ext').glob('_sst_native*.pyd'))+list((root/'native_ext').glob('_sst_native*.so'))
        abi=getattr(sys.implementation,'cache_tag','')
        if platform.system()=='Windows': compiled=[p for p in compiled if ('cp'+abi.replace('cpython-','')) in p.name]
        ready=bool(compiled and (build is None or build.get('success',False)))
        return {'available':ready,'status':'DEVICE_READY' if ready else 'BLOCKED',
                'source_sha256':digest(source),'modules':[{'path':p.name,'sha256':digest(p)} for p in compiled],
                'build':build,'scientific_execution':False,'note':'Compiled module presence does not verify a scientific kernel.'}
    except Exception as e:return {'available':False,'status':'BLOCKED','reason':f'{type(e).__name__}: {e}','scientific_execution':False}

def _gpu_probe(provider, root=None, precision="float32"):
    precision=resolve_gpu_precision(provider,precision)
    if provider not in ('intel','cuda'):return {'available':False,'status':'BLOCKED','reason':'provider must be intel or cuda','scientific_execution':False}
    if precision in ('dd32','float64'):
        if root is None:return {'available':False,'status':'BLOCKED','reason':'DD32 requires an instance root','scientific_execution':False}
        try:
            if provider=='intel':
                if precision=='float64':
                    return {'available':False,'status':'BLOCKED','reason':'Intel Arc FP64 hardware unavailable; select dd32 explicitly','scientific_execution':False}
                from .sycl_worker import probe_worker
                info=probe_worker(root)
                kind='sycl-native-dd32'
                device_type='xpu'
            else:
                from .cuda_dd32 import probe_worker
                info=probe_worker(root,precision=precision)
                kind='cuda-native-fp64' if precision=='float64' else 'cuda-native-dd32'
                device_type='cuda'
            ready=bool(info.get('available'))
            return {'available':ready,'status':'DEVICE_READY' if ready else 'BLOCKED','provider':provider,
                    'device':info.get('device_name'), 'device_type':device_type,'precision':'float64' if precision=='float64' else 'dd32-fp32x2',
                    'actual_backend':kind,'native_worker':info,'scientific_execution':False,
                    'note':'Native worker present; execution of a scientific kernel has NOT yet been proven.'}
        except Exception as ex:return {'available':False,'status':'BLOCKED','provider':provider,
                                     'reason':f'{type(ex).__name__}: {ex}','scientific_execution':False}
    if precision not in ('float32','fp32'):
        return {'available':False,'status':'BLOCKED','reason':'unsupported GPU precision policy','scientific_execution':False}
    try:
        import torch
        if provider=='intel':
            if not getattr(torch.version,'xpu',None) or not hasattr(torch,'xpu') or not torch.xpu.is_available():raise RuntimeError('PyTorch XPU/device unavailable')
            device='xpu:0'; name=str(torch.xpu.get_device_name(0)); sync=torch.xpu.synchronize
        else:
            if not getattr(torch.version,'cuda',None) or not torch.cuda.is_available():raise RuntimeError('PyTorch CUDA/device unavailable')
            device='cuda:0';name=str(torch.cuda.get_device_name(0));sync=torch.cuda.synchronize
        x=torch.ones((8,8,8),device=device,dtype=torch.float32)
        y=torch.fft.fftn(x);sync()
        actual=float(y[0,0,0].real.cpu())
        ok=(abs(actual-512)<0.02 and y.device.type==('xpu' if provider=='intel' else 'cuda'))
        return {'available':bool(ok),'status':'DEVICE_READY' if ok else 'BLOCKED','provider':provider,'device':name,
                'device_type':str(y.device),'torch_version':str(torch.__version__),'precision':'float32',
                'fft_probe':actual,'scientific_execution':False,
                'note':'An FFT smoke-test is not proof of solver execution, parity, or FP64.'}
    except Exception as e:return {'available':False,'status':'BLOCKED','provider':provider,'reason':f'{type(e).__name__}: {e}','scientific_execution':False}

def probe_all(root,provider='intel',precision='float32'):
    return {'py':_python_probe(),'cpp':_cpp_probe(root),'gpu':_gpu_probe(provider,root,precision)}

def _under(path,root):
    p=Path(path)
    p=(p if p.is_absolute() else root/p).resolve()
    if not p.is_relative_to(root.resolve()): raise ValueError('evidence path escapes audited tree')
    if not p.is_file():raise FileNotFoundError(f'missing evidence file: {p}')
    return p

def _record(kind,claimed,probe,root,out,provider,precision_policy="float32"):
    if not isinstance(claimed,dict):return {'status':'UNIMPLEMENTED','scientific_execution':False,'reason':'No executed scientific adapter record'}
    if claimed.get('executed') is not True:return {'status':'NOT_EXECUTED','scientific_execution':False,'reason':'executed != true'}
    actual=str(claimed.get('actual_backend','')).lower()
    if kind=='gpu' and precision_policy in ('dd32','float64'):
        gpu_actual=('sycl-native-dd32' if provider=='intel' else 'cuda-native-dd32') if precision_policy=='dd32' else 'cuda-native-fp64'
    else:
        gpu_actual='torch_xpu' if provider=='intel' else 'torch_cuda'
    types={'py':'python','cpp':'pybind11','gpu':gpu_actual}
    if actual!=types[kind]:return {'status':'REJECTED','scientific_execution':False,'reason':f'{kind} must identify actual_backend={types[kind]}, not {actual!r}'}
    if not probe.get('available'):return {'status':'BLOCKED','scientific_execution':False,'reason':'backend availability check failed'}
    try:
        src=_under(claimed['source_path'],root)
        ev=_under(claimed['evidence_path'],out)
        if claimed.get('source_sha256')!=digest(src):raise ValueError('source hash mismatch')
        if claimed.get('evidence_sha256')!=digest(ev):raise ValueError('execution evidence hash mismatch')
        payload=json.loads(ev.read_text(encoding='utf8'))
        if payload.get('actual_backend')!=types[kind] or payload.get('executed') is not True:raise ValueError('evidence backend/executed mismatch')
        if payload.get('input_sha256')!=claimed.get('input_sha256'):raise ValueError('input identity mismatch')
        observed=payload.get('observable'); expected=claimed.get('observable')
        if not isinstance(observed,list) or observed!=expected or not observed:raise ValueError('observable mismatch/empty')
        if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in observed):raise ValueError('observable not finite')
        if not isinstance(claimed.get('input_sha256'),str) or len(claimed['input_sha256'])!=64:raise ValueError('invalid input SHA-256')
        if not isinstance(payload.get('precision'),str) or not payload['precision']:raise ValueError('missing precision evidence')
        if 'physical_final_time' not in payload: raise ValueError('missing physical final time evidence (null allowed for static checks)')

        if kind=='cpp':
            if src.suffix.lower() not in ('.cpp','.cc','.cxx') or 'native' not in src.parts:
                raise ValueError('C++ source must be a native source file under the instance')
            modules=probe.get('modules',[])
            binary=payload.get('compiled_binary_sha256')
            if not binary or binary not in {m.get('sha256') for m in modules}:
                raise ValueError('Missing binary hash match with preflight-verified native pybind11 module')
        if kind=='gpu':
            required='xpu' if provider=='intel' else 'cuda'
            if payload.get('device_type')!=required:
                raise ValueError('GPU evidence missing required device_type='+required)
            if precision_policy in ('dd32','float64'):
                expected_precision='float64' if precision_policy=='float64' else 'dd32-fp32x2'
                if payload['precision']!=expected_precision:
                    raise ValueError(('DD32 precision policy violated' if precision_policy=='dd32' else 'Native FP64 precision policy violated')+': expected '+expected_precision)
                b=probe.get('native_worker',{}).get('build',{})
                binary=payload.get('compiled_binary_sha256')
                if not binary:
                    raise ValueError('Missing native GPU worker binary hash')
                if provider=='intel':
                    from .sycl_worker import _exe as worker_exe
                else:
                    from .cuda_dd32 import executable as worker_exe
                exe=worker_exe(root)
                if not exe.is_file() or binary!=digest(exe):
                    raise ValueError('Native DD32 GPU binary differs from execution evidence' if precision_policy=='dd32' else 'Native FP64 GPU binary differs from execution evidence')
                if b.get('success') is not True:
                    raise ValueError('GPU worker was not built successfully')
                expected_source=(root/'native'/'cpp'/'sycl_worker.cpp' if provider=='intel' else
                                 root/'native'/'cuda'/'cuda_dd32.cu')
                if src.resolve()!=expected_source.resolve():
                    raise ValueError('GPU worker source not the native implementation')


        return {'status':'EXECUTED','scientific_execution':True,'actual_backend':actual,'observable':observed,
                'input_sha256':claimed['input_sha256'],'source_sha256':digest(src),'evidence_sha256':digest(ev),
                'precision':payload['precision'],'physical_final_time':payload['physical_final_time'],
                'source_path':str(src.relative_to(root)),'evidence_path':str(ev.relative_to(out)),
                'scientific_gate_qualified':False}
    except (KeyError,FileNotFoundError,ValueError,TypeError,json.JSONDecodeError) as e:
        return {'status':'REJECTED','scientific_execution':False,'reason':f'{type(e).__name__}: {e}'}

def _science_adapter(root,cfg,mode,out,devices):
    source=root/'experiment'/'backend_matrix.py'
    if not source.is_file():return {},'UNIMPLEMENTED: experiment/backend_matrix.py missing'
    spec=importlib.util.spec_from_file_location('_sst_instance_science_1100',source)
    if spec is None or spec.loader is None:return {},'INVALID: cannot load adapter'
    mod=importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        fn=getattr(mod,'run_backend_matrix',None)
        if not callable(fn):return {},'UNIMPLEMENTED: run_backend_matrix missing'
        result=fn(root=root,cfg=cfg,mode=mode,output_dir=out/'backend_science',devices=devices)
        if not isinstance(result,dict):raise ValueError('Adapter must return a dictionary keyed by py, cpp, gpu')
        return result,'CALLED'
    except Exception as e:return {},f'ERROR: {type(e).__name__}: {e}'

def run_auto_matrix(root,cfg,mode,out,backend_manifest=None,*,probes=None,science_override=None):
    root=Path(root).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    cfg_backend=cfg.get('auto_backends',{})
    if cfg_backend.get('enabled',True) is not True: raise ValueError('v1.1.0 prohibits disabling the mandatory backend contract')
    minimum=int(cfg_backend.get('minimum_science_backends',2))
    if minimum!=2:raise ValueError('v1.1.0 requires precisely minimum_science_backends=2')
    provider=cfg.get('gpu',{}).get('provider','intel')
    if provider not in ('intel','cuda'): raise ValueError('GPU provider must be intel or cuda')
    configured_precision=cfg.get('gpu',{}).get('precision','float32')
    precision_policy=resolve_gpu_precision(provider,configured_precision)
    devices=probes if probes is not None else probe_all(root,provider,precision_policy)
    from . import progress
    progress.event('SCIENCE_BACKEND_ADAPTER','START')
    resolved_cfg={**cfg,'gpu':{**cfg.get('gpu',{}),'precision':precision_policy}}
    science,adapter_state=(science_override,'TEST_INJECTION') if science_override is not None else _science_adapter(root,resolved_cfg,mode,out,devices)
    progress.event('SCIENCE_BACKEND_ADAPTER','DONE')
    records={k:_record(k,science.get(k),devices.get(k,{}),root,out,provider,precision_policy) for k in BACKENDS}
    qualified=[k for k in BACKENDS if records[k]['scientific_execution']]
    inputs={records[k]['input_sha256'] for k in qualified}
    times={json.dumps(records[k]['physical_final_time'],sort_keys=True) for k in qualified}
    same_inputs=len(inputs)==1 and len(times)==1
    # Refuse to count executions with incompatible input identity or physical final time.
    result_count=len(qualified) if same_inputs else 0
    pairwise={}
    if len(qualified)>=2 and same_inputs:
        import numpy as np
        ref=np.array(records[qualified[0]]['observable'],dtype=float)
        for k in qualified[1:]:
            arr=np.array(records[k]['observable'],dtype=float)
            if arr.shape!=ref.shape:
                pairwise[k]={'status':'INCOMPATIBLE_SHAPE'};continue
            rel=float(np.linalg.norm(arr-ref)/max(np.linalg.norm(ref),1e-30))
            pairwise[k]={'relative_l2':rel,'status':'MEASURED_ONLY','reference':qualified[0]}
    status='EXECUTION_CONTRACT_PASS' if result_count>=2 else 'EXECUTION_CONTRACT_BLOCKED'
    matrix={'schema':SCHEMA,'framework_version':'1.1.2','mode':mode,'policy':{'minimum_science_backends':2,
            'selected_gpu_provider':provider,'gpu_precision':precision_policy,'requested_gpu_precision':configured_precision,'no_implicit_fallback':True},'device_probes':devices,
            'adapter_status':adapter_state,'scientific':records,'executed_backend_categories':qualified,
            'counted_backend_categories':result_count,'same_input_and_time':same_inputs,'parity_diagnostics':pairwise,
            'status':status,'scientific_gate_qualified':False,
            'note':'2/3 establishes verified execution records, not hydrodynamic validity, numerical convergence or independent physical corroboration.'}
    write_json(out/'AUTO_BACKEND_MATRIX.json',matrix)
    return matrix


def assess_numeric_control(matrix, policy):
    """Preregistered 2-of-3 numerical *control*, not a hydrodynamic conclusion.

    Requires Python reference and one non-Python implementation. The generic
    execution contract remains independent of these optional G10 criteria.
    """
    cpp_tol=float(policy.get('numeric_tolerance_cpp',1e-10))
    gpu_tol=float(policy.get('numeric_tolerance_gpu',1e-4))
    if not (math.isfinite(cpp_tol) and 0<cpp_tol<=1e-2 and math.isfinite(gpu_tol) and 0<gpu_tol<=1e-2):
        return {'status':'UNRESOLVED','reason':'Invalid numerical tolerances', 'relative_errors':{}}
    records=matrix.get('scientific',{})
    counted=matrix.get('counted_backend_categories',0)
    if (matrix.get('status')!='EXECUTION_CONTRACT_PASS' or counted<2 or
        records.get('py',{}).get('scientific_execution') is not True):
        return {'status':'UNRESOLVED','reason':'Python reference plus at least one independently executed backend required',
                'counted':counted,'relative_errors':{}}
    import numpy as np
    reference=np.asarray(records['py']['observable'],dtype=np.float64)
    if reference.size==0 or not np.isfinite(reference).all() or np.linalg.norm(reference)<1e-30:
        return {'status':'UNRESOLVED','reason':'Reference is empty, nonfinite or has negligible norm', 'relative_errors':{}}
    errors={}; rejected=[]
    for kind,tol in (('cpp',cpp_tol),('gpu',gpu_tol)):
        rec=records.get(kind,{})
        if rec.get('scientific_execution') is not True:continue
        other=np.asarray(rec['observable'],dtype=np.float64)
        if other.shape!=reference.shape or not np.isfinite(other).all():
            rejected.append(kind);continue
        err=float(np.linalg.norm(other-reference)/np.linalg.norm(reference))
        errors[kind]={'relative_l2':err,'tolerance':tol,'passed':bool(err<tol)}
        if err>=tol:rejected.append(kind)
    if not errors:
        return {'status':'UNRESOLVED','reason':'No independent numerical comparison possible', 'relative_errors':errors}
    status='FAIL' if rejected else 'PASS'
    return {'status':status,'reason':('Numerical parity failed: '+','.join(rejected) if rejected else
                                    'Preregistered 2-of-3 execution and numerical tolerances satisfied; physics not certified'),
            'counted':counted,'relative_errors':errors,'physics_qualified':False}
