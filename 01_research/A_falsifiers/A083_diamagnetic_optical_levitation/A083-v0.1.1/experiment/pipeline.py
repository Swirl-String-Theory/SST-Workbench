"""Framework scientific gate adapter. CPU numerics qualified ONLY as synthetic control."""
from pathlib import Path
import json,numpy as np
from experiment.magnetostatics import (config_objects,field_numpy,gravity_force,
    lift_force,mag_potential,Magnet)
from sst_falsifier.gates import GateInputsUnavailable

def run_scientific_pipeline(root:Path,cfg,ledger,mode):
    ledger.record('G0','PASS',metrics={'mode':mode},reason='Embedded runtime and frozen protocol checked upstream by framework')
    c=json.loads((root/'configs'/'baseline.json').read_text(encoding='utf8'))
    m,g=config_objects(c)
    ledger.record('G1','PASS',metrics={'evidence_class':'synthetic_control','no_external_measurements':True},reason='Deterministic explicit synthetic SI inputs, not experimental source')
    def reference_gate():
        z0=.000542295
        up=lift_force(z0-20e-6,m,g,20,15)
        down=lift_force(z0+20e-6,m,g,20,15)
        grav=gravity_force(g)
        inv=Magnet(m.side_m,m.gap_m,m.thickness_m,m.remanence_T,m.lattice_side,True)
        pts=np.array([[.0008,.0004,.0008],[.0004,-.0005,.0012]])
        rel=float(np.linalg.norm(field_numpy(pts,m,16)+field_numpy(pts,inv,16))/max(np.linalg.norm(field_numpy(pts,m,16)),1e-30))
        ok=(up>grav>down and rel<1e-11)
        return {'status':'PASS' if ok else 'FAIL','metrics':{'synthetic_control':True,'z_bracket_m':z0,'weight_N':grav,'pole_reversal_B_relative':rel},
                'reason':'Synthetic Maxwell/material reference sanity only; not SST proof or empirical confirmation',
                'authority':'NUMERIC_CONTROL_ONLY'}
    def unknown_sst():
        return {'status':'UNRESOLVED','reason':'Independent SST force/constitutive law does not exist in registered sources; do not import Maxwell energy as SST evidence','execution_status':'NOT_EXECUTED'}
    def no_measurements():
        return {'status':'UNRESOLVED','reason':'No held-out real measurement; synthetic inputs cannot reject a physical null','execution_status':'NOT_EXECUTED'}
    ledger.run_evaluators({'G2':reference_gate,'G3':no_measurements,'G8':unknown_sst})
    return {'schema':'SST-BACKEND-MANIFEST-2','status':'DEVELOPMENT_SYNTHETIC_ONLY','note':'Python direct synthetic control evaluated. G10 requires real independent native or GPU scientific execution; not claimed here.',
         'python_reference':{'actual_backend':'python-numpy-fp64','precision':'float64','authority':'REFERENCE_NUMERIC_ONLY'}}
