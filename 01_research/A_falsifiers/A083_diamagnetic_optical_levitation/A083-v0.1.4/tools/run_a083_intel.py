"""A083 native Intel SYCL scientific field parity on target machine."""
from pathlib import Path
import sys,math,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"_sst_runtime"))
from experiment.backend_matrix import _inputs,ORDER
from experiment.sycl_magnet import field_intel_native_dd32
from experiment.magnetostatics import field_numpy
from sst_falsifier import sycl_worker

def main():
    mag,src,query,ident=_inputs(ROOT)
    value,meta=field_intel_native_dd32(ROOT,src,query,mag.remanence_T/(4*math.pi))
    ref=field_numpy(query,mag,ORDER)
    error=float(np.linalg.norm(value-ref)/max(np.linalg.norm(ref),1e-30))
    tol=2e-5
    out=ROOT.parent/'A083-v0.1.4-outputs'/'intel_native'
    out.mkdir(parents=True,exist_ok=True)
    result={'schema':'A083-INTEL-NATIVE-SCIENCE-1','status':'PASS_NUMERIC_DIAGNOSTIC' if error<tol else 'FAIL_NUMERIC_DIAGNOSTIC',
            'executed':True,'evidence_class':'synthetic_control','device':meta,'input_sha256':ident,
            'relative_l2':error,'tolerance':tol,'SST':'NOT_EVALUABLE'}
    (out/'INTEL_NATIVE_RESULT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))
    return 0 if error<tol else 2
if __name__=='__main__':raise SystemExit(main())
