"""A078-v0.2.0 scientific pipeline on the unchanged Framework v1.1.0 runtime.
All diagnostics run even when an upstream source/convergence gate is blocked.
A positive G3 only supports the *designed reduced-model* conditional test.
"""
from __future__ import annotations
from pathlib import Path
import json,hashlib
import numpy as np
from .e010_seed import get_seed
from .matched_history import run as run_history
from .convergence import run as run_convergence
from .ring_model import ring_state,base_circulations,exact_match_pair,evolve
from .torch_gpu import evolve_torch

EXPECTED_E010_INDEX='70af49e67406e26187607eef5c624a88989e8fd5938d0c6f42ba3b2d23b75341'

def _save(path,datum):
    Path(path).parent.mkdir(exist_ok=True,parents=True)
    Path(path).write_text(json.dumps(datum,sort_keys=True,indent=2)+'\n',encoding='utf8')

def _atlas_intake(root,cfg,sd):
    manifest_path=root/f"{cfg['project']['name']}_{cfg['project']['version']}-outputs"/'SOURCE_MANIFEST.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf8')) if manifest_path.is_file() else {}
    rows=manifest.get('sources',[])
    contract_ok=bool(len(rows)==1 and rows[0].get('exists') and rows[0].get('catalog_id')=='E010')
    info={'status':'BLOCKED','source_contract_exists':contract_ok,
          'source_manifest_entry':rows[0] if rows else None,
          'pin_expected_index_sha256':EXPECTED_E010_INDEX,
          'dynamics_admission':False,'geometry_role':'read-only trefoil 3_1 intake; NOT the analytic ring-model initial geometry'}
    try:
        seed=get_seed(root,cfg,identity=None,allow_research=False)
        rec=seed['record'];arrays=seed['arrays']
        idx_ok=seed['index_sha256']==EXPECTED_E010_INDEX
        info.update({'adapter_load':'PASS','atlas_record_id':seed['id'],
                     'record_geometry_sha256':rec.get('geometry_sha256'),
                     'atlas_index_sha256':seed['index_sha256'],
                     'geometry_point_counts':[len(x) for x in arrays],
                     'research_only':seed['research_only'],
                     'actual_atlas_path':seed['source_path'],
                     'actual_atlas_is_zip':str(seed['source_path']).lower().endswith('.zip'),
                     'index_pin_ok':idx_ok,
                     'status':'AVAILABLE_QUALIFIED_INTAKE' if idx_ok and contract_ok and not seed['research_only'] else 'SOURCE_CONTRACT_MISMATCH'})
        # Do not conflate ordered-f64 digest with E010's own geometry hashing algorithm.
        h=hashlib.sha256()
        for g in arrays:h.update(np.asarray(g,dtype='<f8').tobytes())
        info['ordered_f64_digest_diagnostic']=h.hexdigest()
    except Exception as exc:
        info.update({'status':'BLOCKED','reason':type(exc).__name__+': '+str(exc),
                     'adapter_load':'NOT_EXECUTED_OR_FAILED'})
    _save(sd/'E010_SOURCE_RECONCILIATION.json',info)
    return info


def _gpu_science_diagnostic(root,cfg,sd):
    provider=cfg.get('gpu',{}).get('provider','intel')
    x,gm,gp,matched=exact_match_pair()
    gstatus={'status':'UNRESOLVED','provider':provider,
             'actual_gpu_execution':False,'no_fallback':True,
             'scope':'finite-time coaxial-ring dynamics; does NOT qualify Euler'}
    try:
        import torch
        if provider=='intel':
            if not hasattr(torch,'xpu') or not torch.xpu.is_available():raise RuntimeError('Intel XPU unavailable')
            device='xpu:0'
        elif provider=='cuda':
            if not torch.cuda.is_available():raise RuntimeError('NVIDIA CUDA unavailable')
            device='cuda:0'
        else:raise ValueError('invalid provider')
        ref=np.concatenate([evolve(x,g,.40,.02,32,.16)[:2].ravel() for g in (gm,gp)])
        candidate=np.concatenate([evolve_torch(x,g,.40,.02,32,.16,device=device,precision='float32')[:2].ravel() for g in (gm,gp)])
        e=float(np.linalg.norm(candidate-ref)/max(np.linalg.norm(ref),1e-15))
        gstatus.update({'status':'PASS' if e<3e-4 else 'FAIL','relative_l2':e,
                        'parity_threshold':3e-4,'device_type':provider,'precision':'float32',
                        'actual_gpu_execution':True,'input_identical':True})
    except Exception as exc:
        gstatus['reason']=type(exc).__name__+': '+str(exc)
    _save(sd/'GPU_DYNAMIC_VALIDATION.json',gstatus)
    return gstatus


def run_scientific_pipeline(root:Path,cfg:dict,ledger,mode:str)->dict:
    root=Path(root);p=cfg['project'];out=root/f"{p['name']}_{p['version']}-outputs"
    sd=out/'science';sd.mkdir(parents=True,exist_ok=True)
    ledger.record('G0','PASS',reason='Unchanged hash-verified Framework v1.1.0 runtime and v0.2.0 frozen protocol',metrics={'mode':mode})
    atlas=_atlas_intake(root,cfg,sd)
    history=run_history(sd/'matched_history')
    convergence=run_convergence(sd/'convergence')
    gpu=_gpu_science_diagnostic(root,cfg,sd)
    energy=history['energy_surrogate'];
    numerical_sanity=(history['matching_initial_ring_velocity_inf']<1e-11 and
       all(z['initial']['closure_residual']<1e-12 and z['final']['closure_residual']<1e-12 for z in energy)
       and max(z['relative_total_energy_drift'] for z in energy)<.002)
    checks={
        'G1':lambda:{'status':'PASS' if atlas['status']=='AVAILABLE_QUALIFIED_INTAKE' else 'UNRESOLVED',
            'reason':'Pinned E010 geometry and source manifest agree (intake only)' if atlas['status']=='AVAILABLE_QUALIFIED_INTAKE' else 'E010 provenance incomplete; no substitution',
            'metrics':{k:atlas.get(k) for k in ('status','atlas_record_id','atlas_index_sha256','source_contract_exists','research_only','actual_atlas_is_zip')}},
        'G2':lambda:{'status':'PASS' if numerical_sanity else 'FAIL',
            'reason':'Algebraic/sanity checks of reduced ring model only',
            'metrics':{'matching_velocity_inf':history['matching_initial_ring_velocity_inf'],
                       'energy_drift_max':max(z['relative_total_energy_drift'] for z in energy),
                       'max_algebraic_closure':max(z['final']['closure_residual'] for z in energy)}},
        'G3':lambda:{'status':'PASS' if history['screening_pass'] else 'FAIL',
            'reason':'Controlled reduced ring-model history statistic; no Euler or bath-memory claim',
            'metrics':{'model_only':True,'matched_state_velocity_inf':history['matching_initial_ring_velocity_inf'],
                       'JS':history['statistic']['JS_observed'],
                       'permutation_p':history['statistic']['permutation_p'],
                       'identical_hidden_control_p':history['identical_hidden_negative_control']['permutation_p'],
                       'n_by_history':history['n_by_history']}},
        'G4':lambda:{'status':'UNRESOLVED','execution_status':'NOT_EXECUTED',
           'reason':'No independent experimental/geometry provider used for the reduced ring construction'},
        'G5':lambda:{'status':'PASS' if convergence['temporal_gate'] and convergence['spatial_gate'] else 'FAIL',
           'reason':'Temporal and spatial finite-quadrature checks; core limit is a separate unresolved physics gate',
           'metrics':{'temporal_gate':convergence['temporal_gate'],'spatial_gate':convergence['spatial_gate'],
                      'spatial_difference_32_to_64_l2':convergence['spatial'][1]['difference_to_next_l2'],
                      'spatial_ratio':convergence['spatial_error_ratio_16_32_to_32_64'],
                      'time_order':convergence['temporal_error_reduction_order']}},
        'G6':lambda:{'status':gpu['status'],
           'execution_status':'EXECUTED' if gpu['actual_gpu_execution'] else 'NOT_EXECUTED',
           'reason':'Actual torch device science kernel (not smoke probe)' if gpu['actual_gpu_execution'] else gpu.get('reason','GPU not available'),
           'metrics':{'provider':provider if (provider:=gpu['provider']) else '',
                      'actually_executed':gpu['actual_gpu_execution'],'relative_l2':gpu.get('relative_l2')}},
        'G7':lambda:{'status':'UNRESOLVED','execution_status':'NOT_EXECUTED',
           'reason':'No disjoint E010 embedding family provides dynamic replication; same analytic model is not independent'},
        'G8':lambda:{'status':'UNRESOLVED','execution_status':'NOT_EXECUTED',
           'reason':'No converged fully coupled 3D incompressible Euler solution, no work extraction test, no source-independent confirmation'},
    }
    ledger.run_evaluators(checks)
    return {'schema':'A078-v0.2.0-SCIENTIFIC-PIPELINE','science_status':'DEVELOPMENT_ONLY',
            'matched_history':'science/matched_history/MATCHED_HISTORY_METRICS.json',
            'convergence':'science/convergence/CONVERGENCE.json',
            'atlas':'science/E010_SOURCE_RECONCILIATION.json',
            'gpu':'science/GPU_DYNAMIC_VALIDATION.json',
            'exact_match_first':True,'physical_euler_qualification':False}
