"""A083-v0.2.0 native Intel Arc SYCL DD32 thermal force/motion control.
Preflight/build the native worker first with run_all.cmd BACKEND_PREFLIGHT.
This is a diagnostic only until an official FULL also registers evidence.
"""
from __future__ import annotations
import json,sys,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'_sst_runtime'))
sys.path.insert(0,str(ROOT))
from experiment.backend_matrix import _science_inputs,reference_matrix,normalized
from experiment.sycl_thermal import run_gpu

def main():
    m,g,c,mech,inp,digest=_science_inputs(ROOT)
    actual,meta=run_gpu(ROOT,inp)
    reference=reference_matrix(m,g,c,mech)
    ref=normalized(reference,inp['grid_n']);val=normalized(actual,inp['grid_n'])
    rel=float(np.linalg.norm(val-ref)/np.linalg.norm(ref))
    tolerance=2e-5
    result={'schema':'A083-INTEL-DD32-PHOTOTHERMAL-1','status':'PASS_NUMERIC_GPU_DIAGNOSTIC' if rel<tolerance else 'FAIL',
      'input_sha256':digest,'relative_l2':rel,'tolerance':tolerance,
      'observable_count':int(len(val)),'device':meta.get('device_name'),
      'device_type':meta.get('device_type'),'actual_backend':meta.get('actual_backend'),
      'precision':'dd32-fp32x2','compiled_binary_sha256':meta.get('compiled_binary_sha256'),
      'kernel_ns':meta.get('kernel_ns'),'sst':'NOT_EVALUABLE',
      'warning':'This standalone diagnostic does not by itself close the official Framework G6/G10 gates.'}
    out=ROOT.parent/'A083-v0.2.0-outputs'/'gpu';out.mkdir(parents=True,exist_ok=True)
    (out/'INTEL_DD32_PHOTOTHERMAL.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2));return 0 if rel<tolerance else 3
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('GPU_NOT_EXECUTED:',type(exc).__name__,str(exc),file=sys.stderr);sys.exit(4)
