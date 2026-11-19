"""Framework scientific gate adapter. CPU numerics qualified ONLY as synthetic control."""
from pathlib import Path
import json,numpy as np
from experiment.magnetostatics import (config_objects,field_numpy,gravity_force,
    lift_force,mag_potential,Magnet)
from sst_falsifier.gates import GateInputsUnavailable
from experiment.gate_parity import eval_cpp_gate, eval_intel_gate
from experiment.photothermal import read_input,linearized_mechanics,simulate_coupled,simulate_thermal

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
        th=read_input(root)[1]
        heat=simulate_thermal(g,th)
        mech=linearized_mechanics(m,g,th)
        demo=simulate_coupled(m,g,th,mech)
        no_laser=simulate_thermal(g,th,override_power=0.0)
        temp_ok=(0<float(heat['deltaT_final_K'].max())<th['susceptibility']['valid_deltaT_K']
                 and abs(heat['energy_balance_relative'])<th['validation']['thermal_energy_rel_tolerance']
                 and np.max(abs(no_laser['deltaT_final_K']))<=th['validation']['zero_laser_abs_max_K'])
        ok=(up>grav>down and rel<1e-11 and temp_ok and abs(demo['energy_balance_relative'])<1e-8)

        return {'status':'PASS' if ok else 'FAIL','metrics':{'synthetic_control':True,'z_bracket_m':z0,'weight_N':grav,'pole_reversal_B_relative':rel,'thermal_peak_delta_K':float(heat['deltaT_final_K'].max()),'thermal_energy_error':heat['energy_balance_relative'],'six_dof_endpoint':demo['dof_endpoint'],'yaw_static_eigenvalue_per_s2':float(mech['eigenvalues_of_normalized_K_s2'].min())},
                'reason':'Synthetic Maxwell/thermal and mechanics numerical control only; yaw mode can be unstable; NOT SST evidence',
                'authority':'NUMERIC_CONTROL_ONLY'}
    def unknown_sst():
        return {'status':'UNRESOLVED','reason':'Independent SST force/constitutive law does not exist in registered sources; do not import Maxwell energy as SST evidence','execution_status':'NOT_EXECUTED'}
    def no_measurements():
        return {'status':'UNRESOLVED','reason':'No admitted, independently witnessed real held-out trajectories in the official frozen evidence; G3 remains unresolved','execution_status':'NOT_EXECUTED'}
# Do not run ledger.run_evaluators() here: it would prematurely record G10
    # UNRESOLVED, disabling the framework's post-matrix G10 evaluator.
    for gate_id,fn in [('G2',reference_gate),('G3',no_measurements),('G8',unknown_sst)]:
        result=fn()
        ledger.record(gate_id,result['status'],metrics=result.get('metrics',{}),
                      reason=result.get('reason',''),authority=result.get('authority'),
                      execution_status=result.get('execution_status',
                          'NOT_EXECUTED' if result['status']=='UNRESOLVED' else 'EXECUTED'))
    # G5/G6 are a separate, genuinely executed pre-gate backend pass. The
    # immutable framework subsequently executes its own independent official
    # backend matrix and G10. Source hashes, inputs and numerical tolerances
    # are checked separately, and never inferred from device probes alone.
    from sst_falsifier.auto_backend_matrix import run_auto_matrix
    evidence_root=root/(cfg['project']['name']+'_'+cfg['project']['version']+'-outputs')
    preliminary=run_auto_matrix(root,cfg,mode,evidence_root/'GATE_PRECHECK')
    for gate_id,decision in [('G5',eval_cpp_gate(preliminary,cfg)),
                             ('G6',eval_intel_gate(preliminary,cfg))]:
        ledger.record(gate_id,decision['status'],metrics=decision.get('metrics',{}),
                      reason=decision['reason'],authority='NUMERIC_CONTROL_ONLY',
                      requested_backend=decision.get('requested_backend'),
                      actual_backend=decision.get('actual_backend'),
                      execution_status='EXECUTED' if decision['status'] in ('PASS','FAIL') else 'NOT_EXECUTED')
    # G10 is intentionally unrecorded at this point.
    return {'schema':'SST-BACKEND-MANIFEST-2','status':'DEVELOPMENT_SYNTHETIC_ONLY','note':'Pre-gate thermal CPU/GPU evaluations recorded; official G10 still requires post-matrix numerical comparison. No SST claim.',
         'python_reference':{'actual_backend':'python-numpy-fp64','precision':'float64','authority':'REFERENCE_NUMERIC_ONLY'}}
