"""Framework v1.1.2: native Euler C++ science, Python only BASIC reference.

For FULL/CERTIFY the expensive three-dimensional Euler solver is C++ only.
No fake GPU or Python science execution is ever claimed. Scientific qualification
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
            else:
                records[kind]={'executed':False,
                    'reason':('PYTHON_SCIENCE_DISABLED_BY_DEFAULT_CPP_ONLY; opt-in BASIC with A080_BASIC_PYTHON_PARITY=1' if kind=='py' else
                              'NO_INDEPENDENT_NATIVE_GPU_EULER_SCIENCE; FAIL_CLOSED')}
    return records
