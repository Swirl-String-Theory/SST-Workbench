"""Independent FULL screening lane with DD32 energy on Intel Arc; host geometry/FD/optimizer."""
from pathlib import Path
import time, traceback
import numpy as np
from dd32_backend import Worker,use_gpu_energy
from a054_state.energy import energy_matrix
from a054_state.selector import allocate_resample,relax_variational
from a054_state.geometry import normalize_by_reach
from a054_state.utils import write_json,append_jsonl,geometry_sha256,sha256_file
# New screening-only thresholds, fixed in patch manifest; not parent scientific thresholds.
ENERGY_MAX=1e-8
GRADIENT_MAX=2e-6
HESSIAN_MAX=2e-4

def run_gpu(out,entries,cfg):
    out=Path(out); p=out/'DD32_SCREENING.json'; result={'authority':'SCREENING_ONLY','requested_backend':'intel-arc-a770-sycl-dd32','actual_backend':None,'executed':False,'energy_relative_l2_max_threshold':ENERGY_MAX,'gradient_scaled_error_max':GRADIENT_MAX,'hessian_scaled_error_max':HESSIAN_MAX,'rows':[],'scope':'GPU line-energy including DD32 reduction; host projection, finite differences, eigensolve and integration.'}
    try:
        with Worker(out) as w:
            result.update(device=w.device,build=w.build)
            for ent in entries:
                car=ent['carrier']; sid=car['static_seed_id']; row={'static_seed_id':sid,'topology_id':ent['topology_id'],'provider_group':car.get('provider_group')}; t=time.perf_counter(); start=w.calls
                try:
                    comps,_,_=normalize_by_reach(allocate_resample(ent['components'],int(cfg['selector_resolution'])))
                    core=float(cfg['core_scale']); ref=energy_matrix(comps,core); gpu=w.energy_matrix(comps,core)
                    row.update(source_reference_matrix=ref.tolist(),source_dd32_matrix=gpu.tolist(),source_energy_relative_l2=float(np.linalg.norm(gpu-ref)/max(np.linalg.norm(ref),1e-30)))
                    # Compare derivatives of the same constrained objective at identical source geometry.
                    from a054_state.dynamics import constrained_potential_factory,gradient_hessian
                    U,_,B,_,_=constrained_potential_factory(comps,core,int(cfg['selector_modes']))
                    ur,gr,kr=gradient_hessian(U,len(B),float(cfg['fd_eps']))
                    with use_gpu_energy(w):
                        U,_,B,_,_=constrained_potential_factory(comps,core,int(cfg['selector_modes']))
                        ug,gg,kg=gradient_hessian(U,len(B),float(cfg['fd_eps']))
                    row.update(common_state_gradient_scaled_error=float(np.linalg.norm(gg-gr)/max(abs(ur),np.linalg.norm(gr),1e-30)),common_state_hessian_scaled_error=float(np.linalg.norm(kg-kr)/max(abs(ur),np.linalg.norm(kr),1e-30)),common_state_gradient_reference=gr.tolist(),common_state_gradient_dd32=gg.tolist(),common_state_hessian_reference=kr.tolist(),common_state_hessian_dd32=kg.tolist())
                    if not all(np.isfinite(row[k]) for k in ('common_state_gradient_scaled_error','common_state_hessian_scaled_error')):raise RuntimeError('nonfinite derivative parity')
                    # No CPU energy evaluation inside this independent selector trajectory.
                    with use_gpu_energy(w): rr=relax_variational(ent['components'],cfg)
                    final=rr.pop('components'); ref=energy_matrix(final,core); gpu=w.energy_matrix(final,core)
                    row.update(endpoint_reference_matrix=ref.tolist(),endpoint_dd32_matrix=gpu.tolist(),endpoint_energy_relative_l2=float(np.linalg.norm(gpu-ref)/max(np.linalg.norm(ref),1e-30)))
                    if not all(np.isfinite(rr[k]) for k in ('initial_energy','final_energy','final_stationarity')):raise RuntimeError('nonfinite DD32 selector metrics')
                    # Same-state CPU evaluation above is a parity diagnostic, not a fallback.
                    d=out/'dd32_state_candidates';d.mkdir(exist_ok=True); fp=d/(sid+'.npz');np.savez_compressed(fp,**{f'component_{i}':c for i,c in enumerate(final)})
                    row.update(rr,selected_geometry_sha256=geometry_sha256(final),state_file=fp.relative_to(out).as_posix(),state_file_sha256=sha256_file(fp),completed=True)
                except Exception as ex:row.update(completed=False,error=f'{type(ex).__name__}: {ex}')
                row.update(gpu_pair_calls=w.calls-start,elapsed_s=time.perf_counter()-t)
                result['rows'].append(row);append_jsonl(out/'DD32_STATE_SELECTION_RESULTS.jsonl',row)
                result.update(executed=w.calls>0,actual_backend='intel-arc-a770-sycl-dd32' if w.calls else None,gpu_pair_calls=w.calls,kernel_device_ms=w.kernel_ns/1e6,ipc_inclusive_seconds=w.ipc_seconds)
                write_json(p,result)
                if w.proc.poll() is not None:break
    except Exception as e:result.update(error=f'{type(e).__name__}: {e}',traceback=traceback.format_exc())
    completed=[r for r in result['rows'] if r.get('completed') and r.get('gpu_pair_calls',0)>0]
    result['completed_carriers']=len(completed);result['expected_carriers']=len(entries)
    parity=[r[k] for r in completed for k in ('source_energy_relative_l2','endpoint_energy_relative_l2')]
    result['max_relative_l2']=max(parity) if parity else None
    if len(completed)!=len(entries) or not entries or not result['executed']:status='UNRESOLVED'
    elif max(parity)>ENERGY_MAX or any(r['common_state_gradient_scaled_error']>GRADIENT_MAX or r['common_state_hessian_scaled_error']>HESSIAN_MAX for r in completed):status='FAIL'
    elif any(not r.get('optimizer_numerically_resolved') or not r.get('objective_consistency_verified') for r in completed):status='UNRESOLVED'
    else:status='PASS'
    result['max_gradient_scaled_error']=max((r['common_state_gradient_scaled_error'] for r in completed),default=None);result['max_hessian_scaled_error']=max((r['common_state_hessian_scaled_error'] for r in completed),default=None)
    result['status']=status;write_json(p,result)
    return status,{'completed_carriers':len(completed),'expected_carriers':len(entries),'gpu_pair_calls':result.get('gpu_pair_calls',0),'max_energy_relative_l2':result['max_relative_l2'],'energy_threshold':ENERGY_MAX,'gradient_scaled_error_max':result['max_gradient_scaled_error'],'hessian_scaled_error_max':result['max_hessian_scaled_error'],'gradient_threshold':GRADIENT_MAX,'hessian_threshold':HESSIAN_MAX,'device':result.get('device'),'fresh_gpu_execution':result['executed']},'Independent FULL selector with GPU DD32 energy; same-state source/endpoint energy and source finite-difference derivative parity screening; no derivative certification or physical promotion.',{'requested_backend':result['requested_backend'],'actual_backend':result['actual_backend'],'authority':'SCREENING_ONLY','execution_status':'EXECUTED' if result['executed'] else 'NOT_EXECUTED'}
