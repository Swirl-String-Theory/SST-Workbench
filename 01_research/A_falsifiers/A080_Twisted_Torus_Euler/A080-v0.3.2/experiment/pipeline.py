"""Framework gate hook. NO physics PASS: CPP Euler present, no convergence/confirmation.
Backend scientific execution is handled by framework_overlay/backend_matrix.py.
"""
from pathlib import Path
import hashlib
from sst_falsifier import progress

def run_scientific_pipeline(root:Path,cfg,ledger,mode):
    root=Path(root)
    ledger.record('G0','PASS',metrics={'mode':mode},reason='Framework checked frozen protocol. G0 does NOT certify physics.')
    def g1():
        required=['configs/smoke.json','configs/full_protocol.json','experiment/euler_twist.py','experiment/euler_cpp.py','experiment/euler_gpu.py','native/cpp/native.cpp','configs/euler_generator_v0.4.0.json','verify_euler_generator.py',
            'science_contract.json','source_contract.json','report/FALSIFIER_REPORT.tex']
        missing=[f for f in required if not (root/f).is_file()]
        if missing:return {'status':'UNRESOLVED','reason':'Missing: '+', '.join(missing)}
        hashes={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in required}
        from verify_euler_generator import locate
        locator=locate()
        return {'status':'PASS','metrics':{'source_sha256':hashes,'euler_generator_locator':locator},'reason':'Identified only locally bundled analytic source; Euler v0.4.0 path is discovery-only and cannot qualify physics.'}
    def unqualified():
        return {'status':'UNRESOLVED','reason':'No spatial/time/core convergence; Intel GPU float32 is screening only; no independently certified physical confirmation. Diagnostic numerical values do not count as physics.'}
    evaluators={'G1':g1,'G2':unqualified,'G3':unqualified,'G4':unqualified,
                'G5':unqualified,'G6':unqualified,'G7':unqualified,'G8':unqualified,'G9':unqualified}
    ledger.run_evaluators(evaluators)
    return {'schema':'SST-BACKEND-MANIFEST-2',
        'note':'CPP FP64 Euler and GPU FP32 Euler implemented; 2-of-3 execution is not precision or physics certification.',
        'cpp_reference':{'actual_backend':'pybind11','precision':'float64','authority':'REFERENCE_DIAGNOSTIC_ONLY'}}
