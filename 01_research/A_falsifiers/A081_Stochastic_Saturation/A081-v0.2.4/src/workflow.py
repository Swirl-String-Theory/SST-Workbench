"""A081-v0.2.4 adversarial two-backend Euler trajectory suite.

An output directory with manifests is not a solver: the scientific computation
always runs in the user's source-pinned generator and GPU backend.
"""
from __future__ import annotations
import argparse,json,os,subprocess,sys
from pathlib import Path
import numpy as np
from .analysis import verify_provider_run,model_selection,events_from_trajectory,compare,InvalidEvidence
from .contract import checked_sources,sha
from .suite import scenarios,convergence_summary,VERSION,PREFIX,RUBAN_MINOR_RADIUS
from .output_paths import new_run_paths
from .resume import read_verified_prior, reuse_from_archive

BASE=Path(__file__).resolve().parents[1]
GATES=('G0_PINNED_SOURCE_FRAMEWORK_SEED','G1_REFERENCE_PYTHON_EULER','G2_DEVICE_GPU_EULER',
       'G3_BACKEND_PARITY','G4_ENERGY','G5_SPACE_TIME_CORE_BOX','G6_NONLOCAL_REENCOUNTERS',
       'G7_MATERIAL_VORTICITY','G8_FRAMEWORK_CERTIFICATION','G9_SATURATION_FALSIFICATION')


def invoke(argv, cwd, env, logfile):
    with Path(logfile).open('w',encoding='utf-8') as out:
        out.write('ARGV='+json.dumps(argv)+'\n');out.flush()
        proc=subprocess.run(argv,cwd=str(cwd),env=env,stdout=out,stderr=subprocess.STDOUT)
        out.write(f'\nEXIT_STATUS={proc.returncode}\n')
    return proc.returncode


def actual_run_path(folder):
    roots=sorted(Path(folder).rglob('RUN_MANIFEST.json'))
    if len(roots)!=1:raise InvalidEvidence(f'EXPECTED_ONE_RUN_MANIFEST_FOUND_{len(roots)}')
    return roots[0].parent


def attest_device(gpu):
    """Pre-run device probe; NEVER counts as a scientific GPU execution."""
    import torch
    if gpu=='arc':
        if not hasattr(torch,'xpu') or not torch.xpu.is_available():
            raise RuntimeError('INTEL_XPU_NOT_AVAILABLE')
        name=torch.xpu.get_device_name(0)
        if 'intel' not in name.lower() and 'arc' not in name.lower():
            raise RuntimeError('XPU_DEVICE_NOT_VERIFIED '+name)
    elif gpu=='cuda':
        if not torch.cuda.is_available():raise RuntimeError('NVIDIA_CUDA_NOT_AVAILABLE')
        name=torch.cuda.get_device_name(0)
        if not any(w in name.lower() for w in ('nvidia','rtx','gtx','tesla','quadro','a100','h100','l40')):
            raise RuntimeError('CUDA_DEVICE_NOT_VERIFIED '+name)
    else:raise ValueError(gpu)
    return {'device_name':name,'requested_backend':gpu,'status':'DEVICE_PROBE_ONLY_NOT_VALIDATION'}


def analysis_entry(trace, scenario, cfg):
    fit=model_selection(trace['t'],trace['q'], cfg['minimum_time_samples'],
                       cfg['holdout_fraction'],cfg['model_delta_aicc'],
                       cfg['fit_saturation_fraction'],cfg['fit_min_amplitude'])
    events=events_from_trajectory(trace['x'], cfg['minimum_events'])
    summary=(trace['manifest'].get('trials_summary') or [{}])[0]
    return {'q_final':float(trace['q'][-1]), 'model':fit,'nonlocal_events':events,
            'energy_drift_max_rel':summary.get('energy_drift_max_rel'),
            'max_cfl':summary.get('max_cfl'),
            'raw_trajectory_sha256':trace['sha256'], 'samples':len(trace['t']),
            'retained_spectral_core_cells':scenario.to_dict()['retained_spectral_core_cells'],
            'material_vorticity':'NOT_COMPUTED_PASSIVE_MARKERS'}


def command_cpu(sc, a075, output_parent, *, confirmed_cost=False):
    """The pinned resolver/run.py requires --allow-large for grid > 96.

    The A081 --confirm-cost gate is independent and must be satisfied before
    propagating this provider override.  N<=96 never gets the override.
    """
    cmd=[sys.executable,'-m','resolver.run','--provider','a075',
       '--source',str(a075),'--geometry','ruban','--grid',str(sc.grid),
       '--time',str(sc.final_time),'--dt',str(sc.dt),
       '--markers',str(sc.markers),'--trials','1','--seed',str(sc.seed),
       '--core',str(sc.core),'--box-length',str(sc.box_length),
       '--output-parent',str(output_parent)]
    if sc.grid>96:
        if not confirmed_cost:
            raise ValueError('CPU_LARGE_GRID_REQUIRES_CONFIRM_COST')
        cmd.append('--allow-large')
    return cmd


def command_gpu(sc, gpu, generator, a075, output_parent):
    if gpu=='arc':
        return [sys.executable,'-m','resolver.gpu_run','--provider','a075',
           '--source',str(a075),'--geometry','ruban','--grid',str(sc.grid),
           '--time',str(sc.final_time),'--dt',str(sc.dt),
           '--markers',str(sc.markers),'--trials','1','--seed',str(sc.seed),
           '--core',str(sc.core),'--box-length',str(sc.box_length),
           '--precision','dd32-tracer','--device','xpu','--execute',
           '--output-parent',str(output_parent)]
    return [sys.executable,'-m','src.cuda_worker','--generator',str(generator),
       '--a075',str(a075),'--grid',str(sc.grid),'--time',str(sc.final_time),
       '--dt',str(sc.dt),'--markers',str(sc.markers),'--seed',str(sc.seed),
       '--core',str(sc.core),'--box-length',str(sc.box_length),
       '--output-parent',str(output_parent)]


def execute(args):
    runs=scenarios(args.suite)
    if args.only:
        names=set(args.only.split(','))
        unknown=names-{s.id for s in runs}
        if unknown:raise ValueError(f'UNKNOWN_SCENARIOS {sorted(unknown)}')
        runs=[s for s in runs if s.id in names]
    full_suite=(len(runs)==len(scenarios(args.suite)))
    root,final_base,archive_target=new_run_paths(BASE,output=args.output_base,work=args.work_base)
    cfg=json.loads((BASE/'configs'/'falsifier.json').read_text(encoding='utf8'))
    ledger={'schema':'SST-A081-V0.2.4-EVIDENCE-1','catalog_id':'A081',
      'version':VERSION,'suite':args.suite,'run_id':root.name,'status':'INITIALIZED',
      'output_base':str(final_base),'archive_target':str(archive_target),
      'solver_work_root':str(root),
      'physics_status':'NOT_EVALUATED','source':None,'gpu_requested':args.gpu,
      'device_preflight':'NOT_EXECUTED','gates':{k:'NOT_EXECUTED' for k in GATES},
      'scenarios_requested':[s.to_dict() for s in runs],
      'scenarios':{},'convergence':{},'errors':{},
      'resume':{'status':'NOT_REQUESTED'},'full_suite_requested':full_suite,
      'notes':['All computation through pinned Euler Generator v0.4.0',
          'A075-v0.2.9 Ruban T(2,3) seed pinned; 0.2.14 addon not substituted',
          'Legacy CPU internal VERSION v0.2.0 is NOT generator source version',
          'Passively advected markers are NOT a material vortex core',
          'Unit convention is inherited from generator; no SI calibration asserted',
          'Numerical parity never implies physical saturation or vortex stability']}
    def commit():
        (root/'result_ledger.json').write_text(json.dumps(ledger,indent=2,allow_nan=False,default=str)+'\n',encoding='utf8')
    def finalize():
        from .run_report import generate,package
        commit()
        report=generate(root)
        archive=package(root,final_base,archive_target)
        print('A081_OUTPUT_BASE='+str(final_base),flush=True)
        print('A081_OUTPUT_ROOT='+str(final_base),flush=True)
        print('A081_WORK_ROOT='+str(root),flush=True)
        print('A081_ARCHIVE='+str(archive),flush=True)
        print('A081_STATUS='+ledger['status'],flush=True)
    commit()
    if args.resume_from and (args.plan or args.preflight):
        ledger['status']='BLOCKED_INVALID_RESUME_MODE'
        ledger['errors']['resume']='--resume-from requires real suite execution, not --plan/--preflight'
        finalize();return 3
    if args.plan:
        ledger['status']='PLAN_ONLY_NOT_EXECUTED';finalize();return 0
    if not args.generator or not args.a075:
        ledger['status']='BLOCKED_REQUIRED_EXTERNAL_SOURCES'
        ledger['errors']['source']='SST_EULER_GENERATOR and SST_A075_ROOT required';finalize();return 3
    try:
        ledger['source']=checked_sources(args.generator,args.a075)
        ledger['gates']['G0_PINNED_SOURCE_FRAMEWORK_SEED']='PASS'
    except Exception as ex:
        ledger['status']='BLOCKED_SOURCE_INTEGRITY';ledger['errors']['source']=repr(ex)
        finalize();return 3
    if args.preflight:
        ledger['status']='SOURCE_PREFLIGHT_ONLY_NO_VALIDATIONS';finalize();return 0
    if args.suite!='smoke' and not args.confirm_cost:
        ledger['status']='BLOCKED_HIGH_COST_REQUIRES_CONFIRM_COST'
        ledger['errors']['cost']='Pass --confirm-cost after inspecting --plan; high memory/time'
        finalize();return 3
    try:ledger['device_preflight']=attest_device(args.gpu)
    except Exception as ex:
        ledger['status']='BLOCKED_GPU_PREFLIGHT'
        ledger['errors']['device_preflight']=repr(ex);finalize();return 3
    # Validate, extract, and verify EVERY reusable backend before executing any
    # new solver.  The prior run's status strings are never sufficient evidence.
    reused={}
    if args.resume_from:
        try:
            prior_path,prior_sha,prior_id,prior=read_verified_prior(args.resume_from)
            reused=reuse_from_archive(prior_path,prior_sha,prior_id,prior,
                ledger['source'],args.suite,args.gpu,runs,root)
            ledger['resume']={'status':'VERIFIED_REUSE_READY',
                'prior_run_id':prior_id,'prior_archive_sha256':prior_sha,
                'prior_archive':str(prior_path),
                'reused_backends':[f'{sid}/{bk}' for sid,bk in sorted(reused)]}
        except Exception as ex:
            ledger['status']='BLOCKED_RESUME_INTEGRITY'
            ledger['errors']['resume']=repr(ex)
            ledger['resume']={'status':'REJECTED','origin':str(args.resume_from)}
            finalize();return 3
    commit()
    gen=Path(args.generator).resolve();a075=Path(args.a075).resolve()
    env=os.environ.copy()
    env['PYTHONPATH']=os.pathsep.join((str(BASE),str(gen),env.get('PYTHONPATH','')))
    ref_traces={};gpu_traces={}
    for sc in runs:
        scenario_root=root/sc.id
        p_cpu=scenario_root/'backend_py';p_gpu=scenario_root/'backend_gpu'
        p_cpu.mkdir(parents=True,exist_ok=True);p_gpu.mkdir(parents=True,exist_ok=True)
        rec={'scenario':sc.to_dict(),'backend_py':{'status':'NOT_EXECUTED'},
             'backend_gpu':{'status':'NOT_EXECUTED'},'parity':{'status':'NOT_EXECUTED'},
             'physics_status':'UNRESOLVED'}
        ledger['scenarios'][sc.id]=rec;commit()
        # For a resumed backend use only independently verified prior evidence.
        # A missing backend still executes normally and stays independently gated.
        for backend,runfolder,cwd,mode in [
            ('backend_py',p_cpu,gen,'py'),
            ('backend_gpu',p_gpu,gen if args.gpu=='arc' else BASE,args.gpu)]:
            imported=reused.get((sc.id,backend))
            log=scenario_root/(backend+'.log')
            try:
                if imported is not None:
                    trace=imported['trace']
                    path=imported['path']
                    label='REUSED_VERIFIED_PREVIOUS_SOLVE'
                else:
                    runfolder.mkdir(parents=True,exist_ok=True)
                    command=(command_cpu(sc,a075,runfolder,confirmed_cost=args.confirm_cost)
                        if backend=='backend_py' else
                        command_gpu(sc,args.gpu,gen,a075,runfolder))
                    rc=invoke(command,cwd,env,log)
                    if rc:raise RuntimeError(f'SOLVER_EXIT_{rc}; see {log.name}')
                    path=actual_run_path(runfolder)
                    trace=verify_provider_run(path,mode)
                    label='ACTUAL_EULER_SOLVE'
                if len(trace['t'])!=sc.to_dict()['samples'] or not np.isclose(trace['t'][-1],sc.final_time,rtol=0,atol=1e-9):
                    raise InvalidEvidence('WRONG_TIME_GRID_OR_FINAL_TIME')
                if trace['x'].shape[1]!=sc.markers:raise InvalidEvidence('WRONG_MARKER_COUNT')
                rec[backend]={'status':'PASS','execution':label,
                              'source_output':str(path),
                              'diagnostics':analysis_entry(trace,sc,cfg)}
                if imported is not None:
                    rec[backend]['resume_origin']=imported['origin']
                (ref_traces if mode=='py' else gpu_traces)[sc.id]={'scenario':sc,'trace':trace}
            except Exception as ex:
                rec[backend]={'status':'BLOCKED','error':repr(ex),'log':str(log)}
                ledger['errors'][sc.id+'_'+backend]=repr(ex)
            commit()
        if sc.id in ref_traces and sc.id in gpu_traces:
            try:
                parity=compare(ref_traces[sc.id]['trace'],gpu_traces[sc.id]['trace'],
                         ledger['source']['framework']['root'],cfg['parity_relative_l2_max'])
                rec['parity']=parity
                rec['parity']['status']='SCREEN_PASS' if parity['framework_backend_parity']['pass'] else 'SCREEN_FAIL'
            except Exception as ex:
                rec['parity']={'status':'BLOCKED','error':repr(ex)}
            commit()
        if any(rec[k]['status']!='PASS' for k in ('backend_py','backend_gpu')):
            ledger['status']='BLOCKED_DUAL_EXECUTION'
            break
        if rec['parity']['status']!='SCREEN_PASS':
            ledger['status']='BLOCKED_BACKEND_PARITY'
            break
    complete=(len(ref_traces)==len(runs) and len(gpu_traces)==len(runs)
              and all(r['parity']['status']=='SCREEN_PASS' for r in ledger['scenarios'].values()))
    if complete:
        ledger['gates']['G1_REFERENCE_PYTHON_EULER']='PASS' if full_suite else 'PARTIAL_SUITE_PASS'
        ledger['gates']['G2_DEVICE_GPU_EULER']='PASS' if full_suite else 'PARTIAL_SUITE_PASS'
        ledger['gates']['G3_BACKEND_PARITY']='SCREEN_PASS' if all(
            r['parity']['status']=='SCREEN_PASS' for r in ledger['scenarios'].values()) else 'SCREEN_FAIL'
        drift=[]
        for r in ledger['scenarios'].values():
            for name in ('backend_py','backend_gpu'):
                drift.append(r[name]['diagnostics']['energy_drift_max_rel'])
        ledger['gates']['G4_ENERGY']='SCREEN_PASS' if all(
            v is not None and np.isfinite(v) and abs(v)<=cfg['energy_drift_max'] for v in drift) else 'SCREEN_FAIL'
        ledger['convergence']={'python':convergence_summary(ref_traces,threshold=cfg['convergence_relative_tolerance'],
                              minimum_samples=cfg['minimum_time_samples']),
                              'gpu':convergence_summary(gpu_traces,threshold=cfg['convergence_relative_tolerance'],
                              minimum_samples=cfg['minimum_time_samples'])}
        cv=ledger['convergence']
        if full_suite and all(cv[b][fam]['status']=='SCREEN_PASS' for b in ('python','gpu') for fam in ('spatial','temporal')):
            ledger['gates']['G5_SPACE_TIME_CORE_BOX']='Q_CONVERGENCE_SCREEN_ONLY'
        else:ledger['gates']['G5_SPACE_TIME_CORE_BOX']='NOT_QUALIFIED'
        if all(r['backend_py']['diagnostics']['nonlocal_events']['status']=='SUFFICIENT_INTERACTIONS'
               and r['backend_gpu']['diagnostics']['nonlocal_events']['status']=='SUFFICIENT_INTERACTIONS'
               for r in ledger['scenarios'].values()):
            ledger['gates']['G6_NONLOCAL_REENCOUNTERS']='EVENT_SCREEN_ONLY'
        else:ledger['gates']['G6_NONLOCAL_REENCOUNTERS']='NOT_EVALUABLE'
        ledger['gates']['G7_MATERIAL_VORTICITY']='NOT_EXECUTED'
        ledger['gates']['G8_FRAMEWORK_CERTIFICATION']='NOT_EXECUTED'
        ledger['gates']['G9_SATURATION_FALSIFICATION']='NOT_EVALUABLE'
        ledger['status']='DUAL_BACKEND_SCREENS_COMPLETED' if full_suite else 'PARTIAL_SUITE_SCREENS_COMPLETED'
        ledger['physics_status']='UNRESOLVED'
    else:
        ledger['gates']['G1_REFERENCE_PYTHON_EULER']='PARTIAL' if ref_traces else 'NOT_EXECUTED'
        ledger['gates']['G2_DEVICE_GPU_EULER']='PARTIAL' if gpu_traces else 'NOT_EXECUTED'
        ledger['gates']['G3_BACKEND_PARITY']='PARTIAL' if gpu_traces and ref_traces else 'NOT_EXECUTED'
    finalize()
    return 0 if ledger['status'] in ('DUAL_BACKEND_SCREENS_COMPLETED','PARTIAL_SUITE_SCREENS_COMPLETED') else 3


def main(argv=None):
    parser=argparse.ArgumentParser(description='A081-v0.2.4: pinned reference + Arc/CUDA, never silent fallback')
    parser.add_argument('--generator',default=os.environ.get('SST_EULER_GENERATOR'))
    parser.add_argument('--output-base',help='Archive destination; default A081_OUTPUT_BASE or ../A081-v0.2.4_outputs relative to version root')
    parser.add_argument('--work-base',help='Short solver staging directory; default A081_WORK_BASE or system TEMP/a081w')
    parser.add_argument('--a075',default=os.environ.get('SST_A075_ROOT'))
    parser.add_argument('--gpu',choices=('arc','cuda'),default='arc')
    parser.add_argument('--suite',choices=('smoke','convergence','qualification'),default='smoke')
    parser.add_argument('--only',help='Optional comma-separated scenario IDs; partial suites NEVER certify convergence')
    parser.add_argument('--plan',action='store_true',help='Emit run plan without dependencies or solving')
    parser.add_argument('--preflight',action='store_true',help='Verify pinned external source only')
    parser.add_argument('--confirm-cost',action='store_true',help='Required for 3D multi-run suites')
    parser.add_argument('--resume-from',help='Prior A081 ZIP with matching .zip.sha256 sidecar; reuse only verified PASS backends')
    return execute(parser.parse_args(argv))

if __name__=='__main__':raise SystemExit(main())
