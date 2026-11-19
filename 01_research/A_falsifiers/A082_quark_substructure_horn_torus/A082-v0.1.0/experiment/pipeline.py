"""Framework run_instance integration: no silent passing of physical gates."""
from __future__ import annotations
from pathlib import Path
import json
from core.formfactor import analytical_ring,compute_np,ring_exact
import numpy as np

def run_scientific_pipeline(root,cfg,ledger,mode):
    data=json.loads((Path(root)/'configs/experiment.json').read_text())
    ledger.record('G0','PASS',reason='Canonical Framework 1.1.2 approved entrypoint executed',authority='SOURCE_INTEGRITY_ONLY')
    r=data['canonical_core_radius_m'];o=data['geometric_outer_radius_m']
    ledger.record('G1','PASS' if r<=o else 'FAIL',metrics={'ratio':r/o},reason='Literal core/outer-radius check',authority='GEOMETRY_ONLY')
    x=analytical_ring(256,o/2);q=np.array([0.,1e14,1e15]);vec=np.stack([q,0*q,0*q],axis=1)
    a=compute_np(x,vec,data['proxy_gaussian_sigma_m']);b=ring_exact(q,o/2,data['proxy_gaussian_sigma_m'])
    err=float(max(abs(a-b)));ledger.record('G2','PASS' if err<1e-8 else 'FAIL',metrics={'error':err},reason='J0 ring control',authority='PROXY_CONTROL')
    ledger.run_evaluators({})
    return {'schema':'SST-BACKEND-MANIFEST-2','python_reference':{'executed':True,'actual_backend':'python-numpy-fp64','precision':'float64','authority':'PROXY_REFERENCE_ONLY'},'science_limit':'NO_DERIVED_QUARK_CURRENT'}
