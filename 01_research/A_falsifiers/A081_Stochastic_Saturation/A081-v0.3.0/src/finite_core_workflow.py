"""A081-v0.3.0: independent Python and Arc/CUDA finite-width vorticity lanes.

This is a NEW material-field research workflow, not v0.2.x passive-marker reuse.
Zero silent GPU fallback. No scientific PASS on plan, preflight, smoke, or unrun lanes.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,os,sys,tempfile,traceback,zipfile
from pathlib import Path
import numpy as np
from .finite_core import simulate,resolution
from .contract import checked_sources
from .generator_baseline import run_generator_baseline

VERSION='v0.3.0'
BASE=Path(__file__).resolve().parents[1]
GATES=['G0_SOURCE_GEOMETRY','G1_PYTHON_MATERIAL_EULER','G2_GPU_MATERIAL_EULER',
    'G3_BACKEND_PARITY','G4_CONSERVATION','G5_FINITE_CORE_CONVERGENCE',
    'G6_REPEATED_NONLOCAL_ENCOUNTERS','G7_CAUCHY_MATERIAL_VORTICITY',
    'G8_FRAMEWORK_CERTIFICATION','G9_SATURATION_FALSIFICATION']


def scenario(identifier,n,box,sigma,T,dt,*,pair='isolated',stride=2,profile='gaussian'):
    if n<16 or n%2:raise ValueError('N_MUST_BE_EVEN_16_OR_GREATER')
    if T<=0 or dt<=0 or abs(T/dt-round(T/dt))>1e-8:raise ValueError('INVALID_TIME_GRID')
    return {'id':identifier,'n':n,'box_length':box,'sigma':sigma,
      'pair':pair,'profile_family':profile,'final_time':T,'dt':dt,'markers':96 if n>=128 else 48,
      'sample_stride':stride,'ring_radius':1.0,'ring_z':0.35,'ring_gamma':2*np.pi,
      'dimensionless_units':True,'regulator':'GAUSSIAN_SPECTRAL_SIGMA_NOT_RUBAN_DELTA'}


def suite_cases(name):
    if name=='smoke':
        return [scenario('isolated_n032',32,4.,.10,.006,.002,stride=1)]
    if name=='pilot':
        return [scenario('isolated_n064',64,4.,.10,.04,.002),
                scenario('isolated_n096',96,4.,.10,.04,.002),
                scenario('paired_n096',96,4.,.10,.04,.002,pair='trefoil_ring')]
    if name=='qualification':
        # N256, 288, 320 are potentially memory- and time-intensive; always require CONFIRM.
        return [scenario(f'grid_n{n}',n,4.,.10,.08,.002,stride=2) for n in (256,288,320)]+[
            scenario('sigma_090_n288',288,4.,.09,.08,.002,stride=2),
            scenario('sigma_110_n288',288,4.,.11,.08,.002,stride=2),
            scenario('box_5_n320',320,5.,.10,.08,.002,stride=2),
            scenario('profile_mixture_n288',288,4.,.10,.08,.002,stride=2,profile='bi_gaussian'),
            scenario('time_dt004_n288',288,4.,.10,.08,.004,stride=1),
            scenario('time_dt001_n288',288,4.,.10,.08,.001,stride=4)]
    if name=='interaction':
        return [scenario('long_trefoil_ring_n256',256,4.,.10,1.0,.002,pair='trefoil_ring',stride=5)]
    raise ValueError('UNKNOWN_SUITE')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_paths(base,work,stamp):
    final=Path(base or os.environ.get('A081_OUTPUT_BASE') or (BASE.parent/'A081-v0.3.0_outputs')).resolve()
    staging=Path(work or os.environ.get('A081_WORK_BASE') or (Path(tempfile.gettempdir())/'a081w')).resolve()/stamp
    target=final/f'A081-v0.3.0-{stamp}.zip'
    if os.name=='nt' and len(str(staging/'qualification'/'backend_gpu'/'diagnostics.json'))>=200:
        raise ValueError('WORK_DIRECTORY_TOO_LONG_USE_C:\\a081w')
    if target.exists() or (Path(str(target)+'.sha256')).exists():raise FileExistsError('NO_OVERWRITE')
    final.mkdir(parents=True,exist_ok=True)
    staging.mkdir(parents=True,exist_ok=False)
    return staging,target


def seal(staging,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(staging.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(staging).as_posix())
    digest=sha(target)
    Path(str(target)+'.sha256').write_text(f'{digest}  {target.name}\n',encoding='utf8')
    return digest


def verify_lane(folder):
    folder=Path(folder)
    d=json.loads((folder/'diagnostics.json').read_text(encoding='utf8'))
    for name,expect in d['files_sha256'].items():
        if sha(folder/name)!=expect:raise RuntimeError('LANE_MANIFEST_HASH_MISMATCH')
    with np.load(folder/'timeseries.npz',allow_pickle=False) as z:
        t=np.array(z['t']);q=np.array(z['q']);modes=np.array(z['modes'])
        if len(t)<2 or len(q)!=len(t) or np.any(np.diff(t)<=0):raise RuntimeError('INVALID_TRACE')
        if not np.isfinite(q).all() or not np.isfinite(modes).all():raise RuntimeError('NONFINITE_TRACE')
        return {'diagnostics':d,'time':t,'q':q,'modes':modes}


def parity(a,b,threshold=0.025):
    if a['time'].shape!=b['time'].shape or not np.allclose(a['time'],b['time'],rtol=0,atol=1e-10):
        return {'status':'FAIL_TIME_AXIS'}
    denom=max(np.linalg.norm(a['q']),np.linalg.norm(b['q']),1e-12)
    qerror=float(np.linalg.norm(a['q']-b['q'])/denom)
    modeserr=float(np.linalg.norm(a['modes']-b['modes'])/max(np.linalg.norm(a['modes']),1e-12))
    return {'status':'SCREEN_PASS' if qerror<=threshold and modeserr<=threshold else 'SCREEN_FAIL',
      'relative_q_l2':qerror,'relative_low_modes_l2':modeserr,
      'tolerance':threshold,'note':'spectral-field parity + material-curve Q, NOT independent solver certification'}


def gate_assessment(sc,ref,gpu,comparison):
    d1=ref['diagnostics'];d2=gpu['diagnostics']
    resolved=resolution(sc['n'],sc['box_length'],sc['sigma'])['resolution_screen']
    E=max(d1['energy_drift_rel'],d2['energy_drift_rel'])
    H=max(d1['helicity_drift_rel'],d2['helicity_drift_rel'])
    cfl=max(d1['cfl_max'],d2['cfl_max'])
    C=max(d1['cauchy_residual_max'],d2['cauchy_residual_max'])
    div=max(d1['divergence_rms_max'],d2['divergence_rms_max'])
    profile=max(d1['core_profile']['rms_mismatch'],d2['core_profile']['rms_mismatch'])
    return {'G3_BACKEND_PARITY':comparison['status'],
      'G4_CONSERVATION':'SCREEN_PASS' if E<=.02 and H<=.03 and cfl<.3 else 'SCREEN_FAIL',
      'G5_FINITE_CORE_CONVERGENCE':'RESOLUTION_SCREEN_ONLY' if resolved else 'UNDERRESOLVED',
      'G6_REPEATED_NONLOCAL_ENCOUNTERS':'EVENT_SCREEN_ONLY' if all(
        d['events']['count']>=3 for d in [d1,d2]) else 'NOT_EVALUABLE',
      'G7_CAUCHY_MATERIAL_VORTICITY':'CAUCHY_PROXY_SCREEN_PASS' if C<.15 and div<.0005 and resolved
           else 'NOT_QUALIFIED',
      'G8_FRAMEWORK_CERTIFICATION':'NOT_EXECUTED',
      'G9_SATURATION_FALSIFICATION':'NOT_EVALUABLE',
      'diagnostics_summary':{'max_energy_drift':E,'max_helicity_drift':H,
          'max_cfl':cfl,'max_cauchy_residual':C,'max_divergence':div,
          'max_profile_rmse':profile,'profile_screen_pass':profile<.25,
          'candidate_only':True}}


def finite_core_ladder_audit(stage, scenarios, *, min_samples=16, tolerance=.05):
    """Compare stored, independently solved Python and Arc/CUDA Euler fields.

    This is a numerical research screen, not G8 framework certification.
    Core profile and box checks remain *sensitivity* checks, not convergence.
    """
    available={c['id']:c for c in scenarios}
    required=('grid_n256','grid_n288','grid_n320',
              'sigma_090_n288','sigma_110_n288','box_5_n320',
              'profile_mixture_n288','time_dt004_n288','time_dt001_n288')
    if any(k not in available for k in required):
        return {'status':'NOT_EVALUABLE_PARTIAL_SUITE',
                'missing':sorted(set(required)-set(available))}
    results={}
    for backend in ('reference','gpu'):
        source={k:verify_lane(stage/k/backend) for k in required}
        def q_pair(id1,id2):
            a=source[id1];b=source[id2]
            if len(a['time'])<min_samples or len(b['time'])<min_samples:
                return {'status':'NOT_EVALUABLE_INSUFFICIENT_SAMPLES'}
            end1=float(a['time'][-1]);end2=float(b['time'][-1])
            if abs(end1-end2)>1e-12:
                return {'status':'NOT_EVALUABLE_UNEQUAL_TIME_HORIZON'}
            tt=np.linspace(0,end1,101)
            va=np.interp(tt,a['time'],a['q']);vb=np.interp(tt,b['time'],b['q'])
            err=float(np.max(np.abs(va-vb)))
            scale=max(np.max(np.abs(va)),np.max(np.abs(vb)),1e-12)
            return {'status':'COMPUTED','absolute_max':err,'relative_max':float(err/scale)}
        sp1=q_pair('grid_n256','grid_n288')
        sp2=q_pair('grid_n288','grid_n320')
        tm1=q_pair('time_dt001_n288','grid_n288')
        tm2=q_pair('grid_n288','time_dt004_n288')
        sigma1=q_pair('sigma_090_n288','grid_n288')
        sigma2=q_pair('grid_n288','sigma_110_n288')
        box=q_pair('grid_n256','box_5_n320')
        profile=q_pair('grid_n288','profile_mixture_n288')
        spatial_ok=(sp1['status']=='COMPUTED' and sp2['status']=='COMPUTED'
                    and sp2['relative_max']<=tolerance
                    and sp2['absolute_max']<=sp1['absolute_max']
                    and all(available[f'grid_n{n}']['n']==n for n in (256,288,320))
                    and all(resolution(available[f'grid_n{n}']['n'],4.,.1)['resolution_screen']
                            for n in (256,288,320)))
        temporal_ok=(tm1['status']=='COMPUTED' and tm2['status']=='COMPUTED'
                     and tm1['relative_max']<=tolerance
                     and tm1['absolute_max']<=tm2['absolute_max'])
        results[backend]={
         'spatial':{'status':'SCREEN_PASS' if spatial_ok else 'NOT_QUALIFIED',
                    'coarse_medium':sp1,'medium_fine':sp2},
         'temporal':{'status':'SCREEN_PASS' if temporal_ok else 'NOT_QUALIFIED',
                     'fine_medium':tm1,'medium_coarse':tm2},
         'sigma_sensitivity':{'status':'SENSITIVITY_RECORDED','sigma09_vs_10':sigma1,
                              'sigma10_vs_11':sigma2},
         'box_sensitivity':{'status':'SENSITIVITY_RECORDED','L4_n256_vs_L5_n320':box,
                            'note':'same dx; different periodic image interactions'},
         'profile_family':{'status':'SENSITIVITY_RECORDED',
                           'gaussian_vs_bigaussian':profile},
         'profile_measurements':{key:source[key]['diagnostics']['core_profile']
                                for key in required}}
    both=all(results[b][axis]['status']=='SCREEN_PASS'
             for b in ('reference','gpu') for axis in ('spatial','temporal'))
    return {'status':'NUMERICAL_SPACE_TIME_SCREEN_ONLY' if both else 'NOT_QUALIFIED',
            'two_independent_evolution_backends':True,
            'source_pins_must_match':True,
            'profile_robustness':'SENSITIVITY_ONLY_NOT_CERTIFIED',
            'framework_certification':'NOT_EXECUTED',
            'backends':results}

def gpu_preflight(backend):
    """Hardware availability is a prerequisite, not evidence of scientific solving."""
    import torch
    if backend=='arc':
        if not hasattr(torch,'xpu') or not torch.xpu.is_available():
            raise RuntimeError('XPU_NOT_AVAILABLE_NO_CPU_FALLBACK')
        name=torch.xpu.get_device_name(0)
        if 'intel' not in name.lower() and 'arc' not in name.lower():
            raise RuntimeError('INVALID_XPU_DEVICE_NAME '+name)
    elif backend=='cuda':
        if not torch.cuda.is_available():raise RuntimeError('CUDA_NOT_AVAILABLE_NO_CPU_FALLBACK')
        name=torch.cuda.get_device_name(0)
        if 'nvidia' not in name.lower() and not any(x in name.lower() for x in ('rtx','gtx','tesla','quadro')):
            raise RuntimeError('INVALID_CUDA_DEVICE_NAME '+name)
    else:raise ValueError('GPU_BACKEND_MUST_BE_ARC_OR_CUDA')
    return {'status':'DEVICE_PREFLIGHT_ONLY_NOT_VALIDATION','device_name':name,'backend':backend}


def run(args):
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    stage,target=run_paths(args.output_base,args.work_base,stamp)
    all_cases=suite_cases(args.suite)
    cases=all_cases
    if args.only:
        wants=set(args.only.split(','));cases=[c for c in all_cases if c['id'] in wants]
        if not cases or len(cases)!=len(wants):raise ValueError('UNKNOWN_SCENARIO_IN_ONLY')
    ledger={'schema':'A081-FINITE-CORE-WORKFLOW-0.3.0','version':VERSION,
        'suite':args.suite,'gpu_requested':args.gpu,'run_id':stamp,
        'status':'NOT_EXECUTED','physics_status':'UNRESOLVED','sources':None,
        'mode':'PLAN' if args.plan else 'PREFLIGHT' if args.preflight else 'EXECUTION',
        'gates':{k:'NOT_EXECUTED' for k in GATES},'scenarios':{},'errors':{},
        'strict_no_gpu_fallback':True,'old_v024_evidence':'NOT_PROMOTED_TO_V030','generator_baseline':{'status':'NOT_EXECUTED'}}
    for sc in cases:
        ledger['scenarios'][sc['id']]={'plan':sc,'resolution':resolution(sc['n'],sc['box_length'],sc['sigma']),
            'reference':{'status':'NOT_EXECUTED'},'gpu':{'status':'NOT_EXECUTED'},
            'pair_gate':{'status':'NOT_EXECUTED'}}
    def commit():
        (stage/'result_ledger.json').write_text(json.dumps(ledger,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
    try:
        if args.plan:
            ledger['status']='PLAN_ONLY_NOT_EXECUTED'
        elif not args.generator or not args.a075:
            ledger['status']='BLOCKED_REQUIRED_EXTERNAL_SOURCES'
            ledger['errors']['source']='SST_EULER_GENERATOR and SST_A075_ROOT are required'
        else:
            ledger['sources']=checked_sources(args.generator,args.a075)
            ledger['gates']['G0_SOURCE_GEOMETRY']='PASS'
            if args.preflight:ledger['status']='SOURCE_PREFLIGHT_ONLY_NO_SOLVERS'
            elif args.suite!='smoke' and not args.confirm_cost:
                ledger['status']='BLOCKED_HIGH_COST_REQUIRES_CONFIRM_COST'
            else:
                ledger['device_preflight']=gpu_preflight(args.gpu)
                ledger['status']='IN_PROGRESS'
                commit()
                # v0.4.0 is actually EXECUTED for an isolated Ruban scenario,
                # not merely found on disk. It stays a separate legacy tracer baseline.
                isolated=next((case for case in cases if case['pair']=='isolated'),None)
                if isolated is not None:
                    try:
                        ledger['generator_baseline']=run_generator_baseline(
                            isolated,args.generator,args.a075,stage/'generator_baseline',
                            confirmed_cost=args.confirm_cost)
                    except Exception as e:
                        ledger['generator_baseline']={'status':'BLOCKED','error':repr(e)}
                        ledger['errors']['generator_baseline']=traceback.format_exc()
                    commit()
                else:
                    ledger['generator_baseline']={'status':'NOT_COMPARABLE_PAIRED_ONLY'}
                    commit()
                for sc in cases:
                    rec=ledger['scenarios'][sc['id']]
                    # Estimate bytes conservatively for many complex spectral temporaries.
                    rec['memory_estimate_bytes']=int(400*sc['n']**3)
                    for name,backend in [('reference','python'),('gpu',args.gpu)]:
                        out=stage/sc['id']/name
                        try:
                            # A missing GPU is a hard error, never a silent CPU replacement.
                            result=simulate(sc,args.a075,backend,out)
                            evidence=verify_lane(out)
                            rec[name]={'status':'ACTUAL_SOLVE_COMPLETED',
                              'execution':'FULL_3D_EULER_VORTICITY_FIELD_EVOLVED',
                              'backend':backend,'diagnostics_sha256':sha(out/'diagnostics.json'),
                              'timeseries_sha256':sha(out/'timeseries.npz'),
                              'source_seed_sha256':result['source']['seed_sha256']}
                        except Exception as ex:
                            rec[name]={'status':'BLOCKED','backend':backend,'error':repr(ex)}
                            ledger['errors'][sc['id']+'_'+name]=traceback.format_exc()
                        commit()
                    if all(rec[name]['status']=='ACTUAL_SOLVE_COMPLETED' for name in ('reference','gpu')):
                        a=verify_lane(stage/sc['id']/'reference');b=verify_lane(stage/sc['id']/'gpu')
                        p=parity(a,b);rec['pair_gate']=gate_assessment(sc,a,b,p)
                        if p['status']!='SCREEN_PASS':ledger['status']='BLOCKED_PARITY';commit();break
                    else:
                        ledger['status']='BLOCKED_DUAL_EXECUTION';commit();break
                else:
                    ledger['gates']['G1_PYTHON_MATERIAL_EULER']='EXECUTED_SCREEN_ONLY'
                    ledger['gates']['G2_GPU_MATERIAL_EULER']='EXECUTED_SCREEN_ONLY'
                    ledger['gates']['G3_BACKEND_PARITY']='SCREEN_PASS'
                    ledger['gates']['G4_CONSERVATION']='SCREEN_PASS' if all(
                        rec['pair_gate']['G4_CONSERVATION']=='SCREEN_PASS' for rec in ledger['scenarios'].values()) else 'SCREEN_FAIL'
                    ledger['finite_core_ladder']=finite_core_ladder_audit(stage,cases) if args.suite=='qualification' and not args.only else {'status':'NOT_EVALUABLE_PARTIAL_SUITE'}
                    ledger['gates']['G5_FINITE_CORE_CONVERGENCE']=ledger['finite_core_ladder']['status']
                    ledger['gates']['G6_REPEATED_NONLOCAL_ENCOUNTERS']='NOT_EVALUABLE' if any(
                        rec['pair_gate']['G6_REPEATED_NONLOCAL_ENCOUNTERS']!='EVENT_SCREEN_ONLY'
                        for rec in ledger['scenarios'].values()) else 'EVENT_SCREEN_ONLY'
                    ledger['gates']['G7_CAUCHY_MATERIAL_VORTICITY']='CAUCHY_PROXIES_ONLY_NOT_CERTIFIED'
                    ledger['gates']['G9_SATURATION_FALSIFICATION']='NOT_EVALUABLE'
                    ledger['gates']['G8_FRAMEWORK_CERTIFICATION']='NOT_EXECUTED'
                    ledger['status']='DUAL_EULER_FIELDS_SCREENED_UNCERTIFIED' if ledger['generator_baseline']['status'] in ('EXECUTED_PASSIVE_BASELINE_ONLY','NOT_COMPARABLE_PAIRED_ONLY') else 'BLOCKED_GENERATOR_BASELINE'
    except Exception as ex:
        ledger['errors']['workflow']=traceback.format_exc()
        ledger['status']='BLOCKED_WORKFLOW_EXCEPTION'
    finally:
        commit()
        digest=seal(stage,target)
        print('A081_ARCHIVE='+str(target))
        print('A081_SHA256='+digest)
        print('A081_STATUS='+ledger['status'])
    return 0 if ledger['status'] in ('DUAL_EULER_FIELDS_SCREENED_UNCERTIFIED',
         'PLAN_ONLY_NOT_EXECUTED','SOURCE_PREFLIGHT_ONLY_NO_SOLVERS') else 3


def main(argv=None):
    p=argparse.ArgumentParser(description='A081-v0.3.0 finite-core coupled full Euler (Python + Arc/CUDA)')
    p.add_argument('--generator',default=os.environ.get('SST_EULER_GENERATOR'))
    p.add_argument('--a075',default=os.environ.get('SST_A075_ROOT'))
    p.add_argument('--gpu',choices=['arc','cuda'],default='arc')
    p.add_argument('--suite',choices=['smoke','pilot','qualification','interaction'],default='smoke')
    p.add_argument('--only',help='Comma-separated scenario IDs; this cannot qualify a complete suite')
    p.add_argument('--plan',action='store_true')
    p.add_argument('--preflight',action='store_true')
    p.add_argument('--confirm-cost',action='store_true')
    p.add_argument('--output-base',default=None)
    p.add_argument('--work-base',default=None)
    return run(p.parse_args(argv))

if __name__=='__main__':raise SystemExit(main())
