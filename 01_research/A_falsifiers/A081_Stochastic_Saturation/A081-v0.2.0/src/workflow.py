"""Two independent execution paths, fail closed: CPU Python/NumPy and actual Arc/CUDA.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,os,subprocess,sys,traceback,zipfile
from pathlib import Path
import numpy as np
from .analysis import verify_provider_run,model_selection,events_from_trajectory,compare,InvalidEvidence
from .contract import checked_sources,sha
BASE=Path(__file__).resolve().parents[1]
CONFIG=json.loads((BASE/'configs'/'pilot.json').read_text())

def unique_root(base):
    when=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    p=Path(base).resolve()/f'SST_Stochastic_Saturation_v0.2.0-outputs'/when
    p.mkdir(parents=True,exist_ok=False)
    return p

def invoke(cmd,working,env,log):
    with Path(log).open('w',encoding='utf-8') as f:
        f.write('ARGV: '+json.dumps(cmd)+'\n');f.flush()
        p=subprocess.run(cmd,cwd=working,env=env,stdout=f,stderr=subprocess.STDOUT)
        f.write(f'\nEXIT_STATUS={p.returncode}\n')
    print(('PASS' if p.returncode==0 else 'BLOCKED')+': '+str(log),flush=True)
    return p.returncode

def detect_one_run(parent):
    manifests=list(Path(parent).rglob('RUN_MANIFEST.json'))
    if len(manifests)!=1:raise InvalidEvidence('EXPECTED_EXACTLY_ONE_RUN '+str(len(manifests)))
    return manifests[0].parent

def get_drifts(entry):
    s=entry['manifest'].get('trials_summary',[{}])[0]
    return {'relative_energy_drift':s.get('energy_drift_max_rel'), 'max_cfl':s.get('max_cfl')}

def execute(args):
    output=unique_root(args.output_parent)
    ledger={'schema':'SST-STOCHASTIC-SATURATION-EULER-2','version':'v0.2.0',
       'status':'IN_PROGRESS','physical_status':'NOT_EVALUATED',
       'requirements':{'reference':'py_actual_full_euler','gpu':'intel_arc_xpu_or_nvidia_cuda_actual_full_euler'},
       'paths':{'reference':None,'gpu':None},'run_errors':{},'gates':{k:'NOT_EXECUTED' for k in ['G0_PINNED_RUBAN_FRAMEWORK','G1_ACTUAL_PY_EULER','G2_ACTUAL_GPU_EULER','G3_INDEPENDENT_BACKEND_PARITY','G4_ENERGY_DRIFT','G5_SPATIAL_TEMPORAL_CORE_BOX_CONVERGENCE','G6_REPEATED_INTERACTIONS','G7_MATERIAL_VORTEX_TUBE','G8_OFFICIAL_FRAMEWORK_FREEZE_CERTIFY']},'source':None,
       'configuration':{**CONFIG,'gpu_requested':args.gpu},
       'notes':['Passive markers are not material vortex cores','No physical charge computed',
                '2 backends do not establish spatial convergence','No synthetic execution is a science PASS']}
    def commit(): (output/'result_ledger.json').write_text(json.dumps(ledger,indent=2,default=str,allow_nan=False)+'\n')
    def finish():
        from .run_report import generate,package
        generate(output);package(output)
    commit()
    try:ledger['source']=checked_sources(args.generator,args.a075)
    except Exception as exc:
        ledger['status']='BLOCKED_SOURCE_INTEGRITY';ledger['run_errors']['preflight']=repr(exc);commit();finish();print(output);return 3
    ledger['gates']['G0_PINNED_RUBAN_FRAMEWORK']='PASS';commit()
    if args.plan:
        ledger['status']='PLAN_ONLY_NOT_EXECUTED';commit();finish();print(output);return 0
    env=os.environ.copy();env['PYTHONPATH']=str(Path(args.generator).resolve())+os.pathsep+env.get('PYTHONPATH','')
    base=[sys.executable,'-m','resolver.run','--provider','a075','--source',str(Path(args.a075).resolve()),
        '--geometry','ruban','--grid',str(CONFIG['grid']),'--time',str(CONFIG['final_time']),
        '--dt',str(CONFIG['dt']),'--markers',str(CONFIG['markers']),'--trials','1',
        '--seed',str(CONFIG['seed']),'--core',str(CONFIG['core']),'--box-length',str(CONFIG['box_length'])]
    p_cpu=output/'backend_py';p_cpu.mkdir()
    c=invoke(base+['--output-parent',str(p_cpu)],str(args.generator),env,output/'reference.log')
    if c==0:
        try:
            cpu_path=detect_one_run(p_cpu)
            cpu=verify_provider_run(cpu_path,'py');ledger['paths']['reference']=str(cpu_path)
            ledger['gates']['G1_ACTUAL_PY_EULER']='PASS'
        except Exception as e:c=3;ledger['run_errors']['reference_integrity']=repr(e)
    if c!=0:ledger['gates']['G1_ACTUAL_PY_EULER']='BLOCKED';ledger['run_errors']['reference_run']=f'exit {c}'
    commit()
    p_gpu=output/'backend_gpu';p_gpu.mkdir()
    if args.gpu=='arc':
        command=[sys.executable,'-m','resolver.gpu_run','--provider','a075','--source',str(Path(args.a075).resolve()),
          '--geometry','ruban','--grid',str(CONFIG['grid']),'--time',str(CONFIG['final_time']),
          '--dt',str(CONFIG['dt']),'--markers',str(CONFIG['markers']), '--trials','1',
          '--seed',str(CONFIG['seed']),'--core',str(CONFIG['core']),'--box-length',str(CONFIG['box_length']),
          '--precision',CONFIG['arc_precision'],'--device','xpu','--execute','--output-parent',str(p_gpu)]
    else:
        command=[sys.executable,'-m','src.cuda_worker','--generator',str(Path(args.generator).resolve()),
          '--a075',str(Path(args.a075).resolve()),'--grid',str(CONFIG['grid']),
          '--time',str(CONFIG['final_time']),'--dt',str(CONFIG['dt']),
          '--markers',str(CONFIG['markers']),'--seed',str(CONFIG['seed']),
          '--core',str(CONFIG['core']),'--box-length',str(CONFIG['box_length']),
          '--output-parent',str(p_gpu)]
    g_env=env.copy();g_env['PYTHONPATH']=str(BASE)+os.pathsep+env['PYTHONPATH']
    g=invoke(command,str(BASE) if args.gpu=='cuda' else str(args.generator),g_env,output/'gpu.log')
    if g==0:
        try:
            gpu_path=detect_one_run(p_gpu)
            gpu=verify_provider_run(gpu_path,args.gpu);ledger['paths']['gpu']=str(gpu_path)
            ledger['gates']['G2_ACTUAL_GPU_EULER']='PASS'
        except Exception as e:g=3;ledger['run_errors']['gpu_integrity']=repr(e)
    if g!=0:ledger['gates']['G2_ACTUAL_GPU_EULER']='BLOCKED';ledger['run_errors']['gpu_run']=f'exit {g}; no CPU/device fallback'
    commit()
    if c==0 and g==0:
        try:
            comparison=compare(cpu,gpu,ledger['source']['framework']['root'],CONFIG['parity_relative_l2_max'])
            ledger['parity']=comparison
            ledger['gates']['G3_INDEPENDENT_BACKEND_PARITY']='PASS' if comparison['framework_backend_parity']['pass'] else 'FAIL'
            for tag,trace in [('py',cpu),('gpu',gpu)]:
                fit=model_selection(trace['t'],trace['q'],CONFIG['minimum_time_samples'])
                ev=events_from_trajectory(trace['x'],CONFIG['minimum_events'])
                ledger.setdefault('observations',{})[tag]={
                  'q_final':float(trace['q'][-1]),'fit':fit,'events':ev,'conservation':get_drifts(trace),
                  'trajectory_sha256':trace['sha256']}
            energy=[ledger['observations'][tag]['conservation']['relative_energy_drift'] for tag in ['py','gpu']]
            ledger['gates']['G4_ENERGY_DRIFT']='PASS' if all(x is not None and x<=CONFIG['energy_drift_max'] for x in energy) else 'FAIL'
            ledger['gates']['G5_SPATIAL_TEMPORAL_CORE_BOX_CONVERGENCE']='NOT_EXECUTED'
            ledger['gates']['G6_REPEATED_INTERACTIONS']='NOT_EVALUABLE' if any(ledger['observations'][s]['events']['status']!='SUFFICIENT_INTERACTIONS' for s in ['py','gpu']) else 'SCREEN_ONLY'
            ledger['gates']['G7_MATERIAL_VORTEX_TUBE']='NOT_EXECUTED'
            ledger['gates']['G8_OFFICIAL_FRAMEWORK_FREEZE_CERTIFY']='NOT_EXECUTED'
            ledger['physical_status']='UNRESOLVED'
            ledger['status']='DUAL_BACKEND_PARITY_SCREEN_COMPLETE' if ledger['gates']['G3_INDEPENDENT_BACKEND_PARITY']=='PASS' else 'DUAL_BACKEND_DISAGREEMENT'
        except Exception as ex:
            ledger['status']='BLOCKED_ANALYSIS';ledger['run_errors']['analysis']=repr(ex)
    else:
        ledger['status']='BLOCKED_DUAL_VALIDATION_NOT_EXECUTED'
        ledger['gates']['G3_INDEPENDENT_BACKEND_PARITY']='NOT_EVALUABLE'
    commit();finish()
    print('OUTPUT_ROOT:',output,flush=True)
    return 0 if ledger['status']=='DUAL_BACKEND_PARITY_SCREEN_COMPLETE' else 3

def main(argv=None):
    p=argparse.ArgumentParser(description='SST v0.2.0 canonical Euler 1 CPU + 1 hardware GPU run; no fallback.')
    p.add_argument('--generator',default=os.environ.get('SST_EULER_GENERATOR'))
    p.add_argument('--a075',default=os.environ.get('SST_A075_ROOT'))
    p.add_argument('--gpu',choices=['arc','cuda'],default='arc')
    p.add_argument('--output-parent',default=str(BASE.parent))
    p.add_argument('--plan',action='store_true')
    a=p.parse_args(argv)
    if not a.generator or not a.a075:p.error('Set SST_EULER_GENERATOR and SST_A075_ROOT to pinned source paths')
    return execute(a)
if __name__=='__main__':raise SystemExit(main())
