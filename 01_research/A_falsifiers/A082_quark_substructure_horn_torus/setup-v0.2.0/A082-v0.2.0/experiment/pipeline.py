"""Canonical Framework v1.1.2 admission path: lightweight tests only.

No physical claim/qualification is inherited from the separate run_all.py campaign.
"""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
from core.formfactor import analytical_ring,compute_np,ring_exact
from core.coupling import passive_shear_continuity

def run_scientific_pipeline(root,cfg,ledger,mode):
    root=Path(root)
    data=json.loads((root/'configs/experiment.json').read_text())
    ledger.record('G0','PASS',reason='Canonical Framework v1.1.2 official entrypoint executed; runtime source verification active',authority='SOFTWARE_ONLY')
    sep=not data['length_scales']['literal_containment_required']
    ledger.record('G1','PASS' if sep else 'FAIL',reason='Separate environment and candidate localized current explicitly modelled; not physical geometry certification',authority='MODEL_DEFINITION_ONLY')
    R=data['length_scales']['hadronic_environment_outer_radius_m']/2
    sigma=data['proxy']['gaussian_sigma_m'];q=np.array([0.,1e14,1e15]);qq=np.column_stack((q,0*q,0*q))
    a=compute_np(analytical_ring(512,R),qq,sigma);b=ring_exact(q,R,sigma)
    err=float(np.max(abs(a-b)))
    ledger.record('G2','PASS' if err<1e-8 else 'FAIL',metrics={'error':err},reason='Analytic J0 ring proxy control',authority='PROXY_ONLY')
    ledger.record('G3','UNRESOLVED',reason='Direct high-q numerical resolution cannot be qualified by this admission route',execution_status='NOT_EXECUTED')
    ledger.record('G4','NOT_RUN_PREREQUISITE',reason='Official framework admission does not execute source-pinned A075 numerical ladder; use run_all.cmd and independent evidence',execution_status='NOT_EXECUTED')
    ledger.record('G5','NOT_RUN_PREREQUISITE',reason='Official 2-of-3 native GPU worker does not implement A082 full-field Euler; no technical GPU probe counts as science',execution_status='NOT_EXECUTED')
    ledger.record('G6','NOT_RUN_PREREQUISITE',reason='No independent official full-field GPU science evidence',execution_status='NOT_EXECUTED')
    c=passive_shear_continuity()
    if ledger.defs['G7'].enabled:
        ledger.record('G7','UNRESOLVED',reason='Passive-scalar transport continuity verified mathematically; no derived gauge-coupled quark current',metrics={'residual':c['dimensionless_max_residual']},authority='MATHEMATICS_ONLY')
    else:
        ledger.record('G7','NOT_APPLICABLE',reason='Canonical Framework run policy disabled G7 for this mode; standalone math control is not physical G7 evidence',execution_status='DISABLED')
    if ledger.defs['G8'].enabled:
        ledger.record('G8','UNRESOLVED',reason='No derived physical likelihood: G3/G4/G6/G7 unqualified',execution_status='NOT_EXECUTED')
    else:
        ledger.record('G8','NOT_APPLICABLE',reason='Disabled by canonical Framework run policy',execution_status='DISABLED')
    return {'schema':'SST-BACKEND-MANIFEST-2','python_reference':{'executed':True,'actual_backend':'numpy-scipy-fp64','authority':'PROXY_CONTROL_ONLY'},'science_limit':'NO_DERIVED_QUARK_CURRENT'}
