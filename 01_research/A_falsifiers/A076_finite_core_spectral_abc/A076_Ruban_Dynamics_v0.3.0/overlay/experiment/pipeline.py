"""A076-v0.3.0: A/B prior FULL scientific re-audit + A007 Ruban dynamics.

NO automatic science promotion from short-time trajectories. FULL is a
filament-model dynamics pilot. No 3-D Euler or topological certification.
"""
from __future__ import annotations
import json,os
from pathlib import Path
from sst_falsifier.runner import instance_output_root
from .prior_audit import inspect_prior
from .dynamics_engine import spatial_temporal_diagnostics,load_seed,decimate,evolve_np,evolve_gpu,sha_obj


def run_scientific_pipeline(root,cfg,ledger,mode):
    root=Path(root);out=instance_output_root(root,cfg);dst=out/'abc_science';dst.mkdir(parents=True,exist_ok=True)
    ledger.record('G0','PASS',reason='Frozen protocol verified before scientific work by Framework v1.1.0')
    # Fail closed before any source/integrity gate is marked PASS.
    seed0,seed_meta=load_seed(root)
    prior=inspect_prior(root)
    ledger.record('G1','PASS',metrics={'source_seed_sha256':seed_meta['seed_sha256'],
        'prior_full_sha256':prior['prior_zip_sha256']},
        reason='Exact pinned A007 source and complete prior FULL ZIP successfully re-read')
    ledger.record('G2','PASS',metrics={'R0':1.,'B0':77/500,'delta':.05,'Gamma':2*__import__('math').pi,
        'dimensionless':True},reason='Dimensionless Ruban-model geometry, delta vs xi separated')
    (dst/'PRIOR_FULL_REAUDIT.json').write_text(json.dumps(prior,indent=2,allow_nan=False)+'\n')
    if prior.get('raw_m2_growth_events'):
        ledger.record('G3','PASS',metrics={'count_by_N':{n:len(x) for n,x in prior['raw_m2_growth_events'].items()}},
                      reason='Measured resolved m=2 events persist at high N; this is not global stability')
    else:
        ledger.record('G3','UNRESOLVED',reason='Prior FULL source unavailable or invalid')
    ledger.record('G4','UNRESOLVED',metrics={'prior_corrected_A':prior.get('corrected_A'),
                  'prior_corrected_B':prior.get('corrected_B')},
                  reason='High-N branch multiplicity and q-bracket convergence not resolved by v0.2.0 FULL')
    ledger.record('G5','UNRESOLVED',reason='No free 3D Euler equilibrium or naturally selected periodic L computed')
    # Crucial: run real geometric source before emitting any dynamical PASS.
    try:
        dynamics=spatial_temporal_diagnostics(root,mode)
        (dst/'RUBAN_DYNAMICS.json').write_text(json.dumps(dynamics,indent=2,allow_nan=False)+'\n')
        seed_ok=True
    except Exception as e:
        seed_ok=False
        dynamics={'schema':'A076-RUBAN-DYNAMICS-v0.3.0','status':'UNRESOLVED',
                  'error':f'{type(e).__name__}: {e}','physics_stability':'UNRESOLVED'}
        (dst/'RUBAN_DYNAMICS.json').write_text(json.dumps(dynamics,indent=2)+'\n')
    ledger.record('G6','PASS' if seed_ok and dynamics.get('spatial_asymptotic') and dynamics.get('temporal_monotone') else 'UNRESOLVED',
        metrics={'spatial_monotone':dynamics.get('spatial_monotone'),
            'spatial_asymptotic':dynamics.get('spatial_asymptotic'),
            'spatial_orders':dynamics.get('spatial_orders'),
            'temporal_monotone':dynamics.get('temporal_monotone'),
            'spatial_comparison':dynamics.get('spatial_comparison'),
            'temporal_comparison':dynamics.get('temporal_comparison')},
        reason='Short-time Ruban filament model spatial/time convergence only; no Euler physical claim')
    if ledger.defs['G7'].enabled:
        ledger.record('G7','UNRESOLVED',reason='A007 and E010 geometry carriers are not independently validated dynamic sources')
    else:
        ledger.record('G7','NOT_APPLICABLE',reason='Multilibrary control disabled; no independence allowed')
    ledger.record('G8','UNRESOLVED',reason='No validated coupled multi-topology eigenmodes or two autonomous scales')
    ledger.record('G11','UNRESOLVED',metrics={'prior_zoom':prior.get('zoom')},
         reason='Prior FULL has multiple/missing branch brackets; no unique q∞ established')
    ledger.record('G12','UNRESOLVED',reason='q_ring differs from B0 and Lambda; periodic embedding not justified')
    ledger.record('G13','PASS' if seed_ok else 'UNRESOLVED',
        metrics={'source_sha256':dynamics.get('source',{}).get('seed_sha256')},
        reason='Exact verified A007 1024-point paper-orientation Ruban seed loaded, not a reconstructed surrogate')
    ledger.record('G14','PASS' if prior.get('retraction',{}).get('incorrect_A_positive') else 'UNRESOLVED',
        reason='Detect and quarantine prior invalid A-positive classification; never reinterpret it as B')
    ledger.record('G15','PASS' if seed_ok else 'UNRESOLVED',
        reason='Source exact bytes, original 1024 vertices and geometry parameters readback')
    ledger.record('G16','PASS' if seed_ok and dynamics.get('temporal_monotone') else 'UNRESOLVED',
        metrics={'dt_ladder':dynamics.get('temporal_comparison',{})},
        reason='Equal-final-time temporal 3-level diagnostic in FULL only; NOT long-time stability')
    ledger.record('G17','PASS' if seed_ok and dynamics.get('spatial_monotone') else 'UNRESOLVED',
        metrics={'n_ladder':dynamics.get('spatial_comparison',{})},
        reason='Fixed-final-time spatial 3-level diagnostic, vertex decimations are not independent sources')
    # Separate mandatory GPU trajectory path: never infer GPU science from a device probe.
    try:
        x=decimate(seed0,128);T=.01 if mode.upper() in ('FULL','CERTIFY') else .002;dt=.0005
        gpu_provider=cfg.get('gpu',{}).get('provider','intel')
        cpu_end=evolve_np(x,T,dt)
        gpu_end=evolve_gpu(x,T,dt,gpu_provider)
        import numpy as np
        relative_error=float(np.linalg.norm(gpu_end-cpu_end)/max(np.linalg.norm(cpu_end),1e-30))
        input_hash=sha_obj({'seed_sha256':seed_meta['seed_sha256'],'n':128,'time':T,'dt':dt,
           'parameter_set':'RUBAN_2018_EQ9','gpu_provider':gpu_provider})
        gpu={'schema':'A076-GPU-DYNAMICS-1','executed':True,'actual_backend':gpu_provider,
          'device_type':'xpu' if gpu_provider=='intel' else 'cuda',
          'precision':'float32','N':128,'T':T,'dt':dt,'input_sha256':input_hash,
          'relative_l2':relative_error,'pass_tolerance':3e-3,
          'source_seed_sha256':seed_meta['seed_sha256'],'physics_qualified':False}
        status='PASS' if relative_error<3e-3 else 'FAIL'
        execution='EXECUTED'
    except Exception as e:
        gpu={'schema':'A076-GPU-DYNAMICS-1','executed':False,'status':'NOT_RUN',
            'reason':f'{type(e).__name__}: {e}','physics_qualified':False}
        status='UNRESOLVED';execution='NOT_EXECUTED'
    (dst/'GPU_DYNAMICS_EVIDENCE.json').write_text(json.dumps(gpu,indent=2)+'\n')
    ledger.record('G19',status,metrics=gpu,
       reason='Genuine Intel/CUDA full Ruban trajectory numerical parity; not GPU-availability smoke or Euler stability',
       execution_status=execution)
    ledger.record('G18','UNRESOLVED',metrics={'perturbations':dynamics.get('perturbations',{})},
        reason='Finite-time perturbation response computed; no Lyapunov spectrum, long-time, reconnection or topology proof')
    status={'schema':'ABC-SPECTRAL-SCALE-v0.3.0','A':prior.get('corrected_A','UNRESOLVED'),
      'B':prior.get('corrected_B','UNRESOLVED'),'C':'C_NOT_EVALUATED',
      'prior_full_sha256':prior.get('prior_zip_sha256'),
      'source_geometry':'A007 1024-point T(2,3) B0=77/500 paper orientation',
      'ruban_dynamics':'SHORT_TIME_FILAMENT_MODEL_DIAGNOSTIC' if seed_ok else 'NOT_EXECUTED',
      'executed_model':'Ruban 2018 regularized filament with local induction',
      'actual_E010_geometry_pinned':(root/'input'/'C_PKLSA_PIN.json').exists(),
      'full_Euler_3D':'NOT_EXECUTED',
      'physical_scale_hierarchy':'UNRESOLVED',
      'three_backend_dynamics_status':'evaluated by Framework G10 after this stage',
      'note':'A/B nonpromotion cannot imply A. Full spectrum not fully stable. C requires true coupled dynamics.'}
    (dst/'ABC_VERDICT.json').write_text(json.dumps(status,indent=2)+'\n')
    return {'schema':'ABC-SPECTRAL-SCALE-v0.3.0','results_file':'abc_science/ABC_VERDICT.json',
      'A':status['A'],'B':status['B'],'C':status['C'],
      'source_geometry':status['source_geometry'],'independent_physical_source_groups':0,
      'science_scope':'REAL A007 RUBAN FILAMENT DYNAMICS; NOT 3D EULER'}
