"""Run exploratory free-space static and 3-D Euler tasks with clear gate statuses."""
from __future__ import annotations
import argparse,datetime,hashlib,json,sys,os,zipfile
from pathlib import Path
import numpy as np
from .geometry import load_xyz,ring,analytic_torus_integrals,bending_asymptotic,length
from .static_energy import profile,static_record,energy_components
from .free_space import FreeSpaceNumPy,gaussian_vorticity
from .provenance import preflight,file_sha256

ROOT=Path(__file__).resolve().parent.parent
VERSION='v0.2.5'
PREFIX='Euler3D_FreeSpace_Simulator'
OUT=ROOT/f'{PREFIX}_{VERSION}-outputs'
SEEDS=ROOT/'seeds'


def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False,default=lambda x:float(x) if isinstance(x,np.number) else str(x)),encoding='utf-8')


def new_run(task,backend='numpy-fp64'):
    from time import time_ns
    ident=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(time_ns()%10**10)
    path=OUT/f'{ident}_{task}'
    path.mkdir(parents=True,exist_ok=False)
    seed=SEEDS/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz'
    p={'project':PREFIX,'version':VERSION,'run':ident,'task':task,'backend':backend,
       'primary_ruban_seed':str(seed.relative_to(ROOT)),
       'seed_sha256':file_sha256(seed),
       'main_canon_sha256':file_sha256(ROOT/'docs'/'CANON_SECTOR_EXCERPT.md'),
       'framework_reference_versions':['Euler Trajectory Generator v0.4.0','Canonical Framework v1.1.2'],
       'preflight':preflight()}
    write_json(path/'provenance.json',p)
    return path


def run_coupling(args):
    # Four-term Euler accounting, not four independent stored-energy sectors.
    from .geometry import resample_closed
    from .static_energy import pair_energy
    run=new_run('coupling_four_term')
    knot=resample_closed(load_xyz(SEEDS/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz'),args.samples)
    background=ring(radius=args.background_radius,n=args.samples,z=args.background_height)
    p=profile(args.profile,args.sigma)
    EKK=pair_energy(knot,knot,p,rho=args.rho,gamma1=args.gamma_knot,gamma2=args.gamma_knot)
    EBB=pair_energy(background,background,p,rho=args.rho,gamma1=args.gamma_background,gamma2=args.gamma_background)
    EKB=2*pair_energy(knot,background,p,rho=args.rho,gamma1=args.gamma_knot,gamma2=args.gamma_background)
    L=length(knot)
    Elog=args.rho*args.gamma_knot**2*L/(4*np.pi)*np.log(args.R0/args.sigma)
    Efinite=EKK-Elog
    total=EKK+EBB+EKB
    data={'rho':args.rho,'gamma_knot':args.gamma_knot,'gamma_background':args.gamma_background,
          'profile':args.profile,'sigma':args.sigma,'R0':args.R0,'length_knot':L,
          'E_total_exact_discrete':total,'four_term_accounting':{'E_BB':EBB,'E_KB':EKB,'E_log':Elog,'E_finite':Efinite},
          'check_four_term_sum':EBB+EKB+Elog+Efinite,
          'E_KK':EKK,'warning':'E_finite is a subtraction residue, not additional energy. Bend, twist, and core are NOT appended.'}
    write_json(run/'coupling_results.json',data)
    write_json(run/'result_ledger.json',{'scientific_status':'EXPLORATORY_QUADRATIC_IDENTITY',
        'framework_preflight':preflight()['status'],'AS04':'UNRESOLVED'})
    print(f'COUPLING {args.profile} EKK={EKK:.9g} EBB={EBB:.9g} EKB={EKB:.9g} Elog={Elog:.9g} Efinite={Efinite:.9g} stored={run}')
    return run


def run_ring_benchmark(args):
    # Axis velocity has an exact thin-ring reference. A finite Gaussian core adds
    # O((sigma/R)^2)-type corrections; agreement is screening, not convergence.
    run=new_run('ring_axis_benchmark')
    R=args.radius
    w=gaussian_vorticity([ring(radius=R,n=512)],n=args.grid,box=args.box,
                         sigma=args.sigma,gamma=args.gamma,max_samples=256)
    solver=FreeSpaceNumPy(n=args.grid,box=args.box)
    solver.set_omega(w,enforce_solenoidal=False)
    _,u=solver.fields()
    j=args.grid//2
    measured=float(u[2,j-1:j+1,j-1:j+1,j-1:j+1].mean())
    ref=args.gamma/(2*R)
    err=abs(measured-ref)/abs(ref)
    data={'reference_equation':'u_z(0,0)=Gamma/(2R), ideal zero-core vortex ring',
          'grid_n':args.grid,'box':args.box,'R':R,'sigma':args.sigma,'Gamma':args.gamma,
          'sigma_over_dx':args.sigma/(args.box/args.grid),
          'axis_velocity_measured_center_8_cell_average':measured,'thin_ring_reference':ref,
          'relative_error':err,'status':'SCREENING_WITHIN_5PCT' if err<.05 else 'SCREENING_OUTSIDE_5PCT',
          'scientific_certification':'NOT_CERTIFIED',
          'note':'Comparing a finite-core ring to a zero-core analytic reference is not a spatial convergence test.'}
    write_json(run/'ring_axis_benchmark.json',data)
    write_json(run/'result_ledger.json',{'G2_ring_screening':data['status'],
         'G2_full_euler':'UNRESOLVED','framework_preflight':preflight()['status']})
    print('RING_AXIS',data['status'],'u_z',measured,'reference',ref,'error',err,'output',run)
    return run


def run_static(args):
    run=new_run('static_AS01_AS04')
    records=[]
    ruban=load_xyz(SEEDS/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz')
    ring0=ring(radius=1.,n=4096)
    old23=load_xyz(SEEDS/'RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz')
    old36=[load_xyz(SEEDS/f'RUBAN_v036_T_3_6_B0200_N1024_nominal{i}.xyz') for i in range(1,4)]
    for label,shapes in [('ring',[ring0]),('ruban_77over500',[ruban]),('T23_B0200',[old23]),('T36_B0200',[*old36])]:
        for sigma in args.sigmas:
            for name in ('gaussian','mixture'):
                rec=static_record(shapes,profile(name,sigma),n=args.samples)
                rec['geometry']=label
                records.append(rec)
    eq=[]
    for b in (.005,.01,.02,.04):
        a=analytic_torus_integrals(2,3,R=1.,b=b,n=16384)
        approx=bending_asymptotic(2,3,1.,b)
        eq.append({'b_over_R':b,'analytic_bending_star':a['bend_star'],
                   'asymptotic_O_b2':approx,'absolute_remainder':abs(a['bend_star']-approx)})
    ratios=[]
    for sigma in args.sigmas:
        for p in ('gaussian','mixture'):
            a=next(x for x in records if x['geometry']=='T23_B0200' and x['sigma']==sigma and x['profile']==p)
            b=next(x for x in records if x['geometry']=='T36_B0200' and x['sigma']==sigma and x['profile']==p)
            ratios.append({'sigma':sigma,'profile':p,'energy_ratio':b['energy']/a['energy'],
                           'length_ratio':b['length']/a['length'],'bending_ratio':b['bending_star']/a['bending_star'],
                           'D_per_length':b['energy_ren_per_length']-a['energy_ren_per_length']})
    result={'run_type':'STATIC','normalization':{'rho':1.,'gamma':1.,'R0':1.},'records':records,
            'AS01_geometric_asymptotics':eq,'AS02_AS04_ratios':ratios,
            'gates':{'AS01':'LOCAL_NUMERICAL_EVIDENCE','AS02':'UNRESOLVED_ASYMPTOTIC_LIMIT',
                     'AS03':'NOT_EXECUTED','AS04':'UNRESOLVED_PROFILE_INDEPENDENCE',
                     'AS05':'NOT_EXECUTED','AS06':'NOT_EXECUTED'}}
    write_json(run/'static_results.json',result)
    write_json(run/'result_ledger.json',{'task':'STATIC','scientific_status':'EXPLORATORY',
             'framework_preflight':preflight()['status'],'gates':result['gates'],
             'warnings':['Finite sigma data do not prove sigma->0 asymptotics',
                         'The profile-difference D may depend on noncommuting small-core/close-strand limits',
                         'Independent dynamic or accelerator execution has not occurred']})
    print(f'STATIC stored: {run}')
    for r in ratios: print('sigma',r['sigma'],'profile',r['profile'],'E36/E23',round(r['energy_ratio'],8),'D',round(r['D_per_length'],6))
    return run


def _run_dynamics(args,backend):
    # Validate accelerator before creating the run directory: no orphaned 'run' on missing hardware.
    if backend in ('xpu','cuda'):
        import torch
        available=(hasattr(torch,'xpu') and torch.xpu.is_available()) if backend=='xpu' else torch.cuda.is_available()
        if not available:raise RuntimeError(f'{backend.upper()} unavailable: NOT_EXECUTED')
    run=new_run('euler_'+args.geometry,backend)
    shapes=[ring(radius=1.,n=256)] if args.geometry=='ring' else [load_xyz(SEEDS/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz')]
    omega=gaussian_vorticity(shapes,n=args.grid,box=args.box,sigma=args.sigma,max_samples=args.samples)
    if backend=='numpy':
        solver=FreeSpaceNumPy(n=args.grid,box=args.box)
        solver.set_omega(omega,enforce_solenoidal=True)
    else:
        from .torch_space import FreeSpaceTorch
        # Apply identical initial discrete solenoidal reconstruction on CPU.
        ref=FreeSpaceNumPy(n=args.grid,box=args.box)
        ref.set_omega(omega,enforce_solenoidal=True)
        solver=FreeSpaceTorch(n=args.grid,box=args.box,backend=backend,precision=args.precision)
        solver.set_omega(ref.omega)
    t_end=args.t_end
    initial_omega=solver.omega.copy() if backend=='numpy' else solver.get_omega_numpy().copy()
    history=[solver.diagnostics()]
    if backend!='numpy':history[0]['initial_solenoidal_reconstruction_change']=ref.initial_projection_relative_change
    while solver.t < t_end-1e-12:
        dt=min(t_end-solver.t,solver.stable_dt(cfl=args.cfl,dt_cap=args.dt))
        solver.step(dt)
        if solver.steps>args.max_steps:raise RuntimeError('maximum steps reached')
        history.append(solver.diagnostics())
    drift=(history[-1]['energy_omega_dot_A']-history[0]['energy_omega_dot_A'])/max(abs(history[0]['energy_omega_dot_A']),1e-30)
    max_boundary=max(h['boundary_omega_frac'] for h in history)
    reconstruction=history[0]['initial_solenoidal_reconstruction_change']
    reasons=[]
    if max_boundary>0.001:reasons.append('BOUNDARY_OMEGA_ABOVE_PRELIMINARY_THRESHOLD')
    if reconstruction>0.10:reasons.append('INITIAL_PROJECTION_CHANGE_GT_10PCT')
    # These are diagnostic alarms, not proofs of convergence, even when all pass.
    status='EXPLORATORY_NO_CONVERGENCE' if not reasons else 'UNRESOLVED_'+','.join(reasons)
    final_omega=solver.omega if backend=='numpy' else solver.get_omega_numpy()
    np.savez_compressed(run/'field_snapshots.npz',omega_initial=initial_omega,omega_final=final_omega,
                        grid_n=args.grid,box=args.box,sigma=args.sigma,final_time=solver.t)
    write_json(run/'diagnostics.json',history)
    try:
        from .visualize import render_vorticity
        render_vorticity(run/'field_snapshots.npz',run/'vorticity_final.png')
    except ImportError:
        pass  # matplotlib optional: no visualization status promised

    write_json(run/'result_ledger.json',{'scientific_status':status,'backend':backend,
        'framework_preflight':preflight()['status'],'initialization_change':reconstruction,
        'energy_drift_fraction':drift,'max_boundary_omega_frac':max_boundary,
        'space_convergence':'NOT_EXECUTED','time_convergence':'NOT_EXECUTED',
        'Euler_free_space_global_certification':'NOT_CERTIFIED',
        'gpu_validation':'NOT_EXECUTED' if backend=='numpy' else 'EXECUTED_NOT_INDEPENDENT_ALGORITHM'})
    summary=f'''# Experimental Euler {args.geometry} (v0.2.0)\n\n- Backend: {backend}\n- Start / final time: 0 / {solver.t}\n- Grid: {args.grid}^3, box: {args.box}, physical Gaussian sigma: {args.sigma}\n- Initial solenoidal reconstruction relative change: {reconstruction:.6g}\n- Boundary omega relative maximum: {max_boundary:.6g}\n- Relative energy drift (omega dot A): {drift:.6g}\n- Status: **{status}**\n- Framework preflight: {preflight()['status']}\n- Convergence: **NOT_EXECUTED**\n\nDivergence-free reconstruction is discretization-dependent and cannot establish that the original physical core profile has been retained. Velocity uses a free-space (nonperiodic-image) convolution; the evolving vorticity is box truncated.\n'''
    (run/'RUN_REPORT.md').write_text(summary,encoding='utf-8')
    print(f'EULER {backend} {args.geometry}: {status}, relative energy drift={drift:.4g}, output={run}')
    return run


def run_dynamics(args):
    backend=args.backend
    if backend not in ('numpy','cpu','xpu','cuda'): raise ValueError('backend numpy, cpu, xpu or cuda')
    if backend!='numpy':
        if backend=='cpu':args.precision='float64'
        if backend=='xpu':args.precision='float32'
    return _run_dynamics(args,backend)


def run_dual(args):
    from types import SimpleNamespace
    run=new_run('dual_validation')
    base=dict(geometry=args.geometry,grid=args.grid,box=args.box,sigma=args.sigma,samples=args.samples,
              dt=args.dt,t_end=args.t_end,cfl=.15,max_steps=10000,precision='float64')
    results={'reference':'NOT_EXECUTED','gpu':'NOT_EXECUTED','overall':'BLOCKED_DUAL_EXECUTION'}
    try:
        cpu=_run_dynamics(SimpleNamespace(**base),'numpy')
        results['reference']='EXECUTED';results['cpu_path']=str(cpu.relative_to(ROOT))
    except Exception as exc:
        results['reference']='FAILED';results['error_cpu']=repr(exc)
        write_json(run/'result_ledger.json',results)
        return run
    try:
        base['precision']='float32'
        accel=_run_dynamics(SimpleNamespace(**base),args.gpu_backend)
        results['gpu']='EXECUTED';results['gpu_path']=str(accel.relative_to(ROOT))
        c=np.load(cpu/'field_snapshots.npz')['omega_final'];g=np.load(accel/'field_snapshots.npz')['omega_final']
        rel=float(np.linalg.norm(c-g)/max(np.linalg.norm(c),1e-30))
        results['relative_final_vorticity_l2']=rel
        results['tolerance_fp32']=args.tolerance
        results['backend_parity']='PASS_NUMERICAL_PARITY' if rel<=args.tolerance else 'FAIL_NUMERICAL_PARITY'
        results['overall']='UNRESOLVED_PHYSICS_NO_CONVERGENCE' if rel<=args.tolerance else 'FAIL_NUMERICAL_PARITY'
    except Exception as exc:
        results['gpu']='NOT_EXECUTED' if 'unavailable' in str(exc).lower() else 'FAILED'
        results['error_gpu']=repr(exc)
    results['note']='Two executed backends implement the same discretization; parity does not prove independent spatial convergence.'
    write_json(run/'result_ledger.json',results)
    print('DUAL',results['overall'],run)
    return run


def archive(extra_sources=(),include_siblings=True,field_csv=None):
    """Archive this version's outputs, plus a PDF conclusion spanning ALL discovered runs.

    External run sources are read only for metadata and never copied into the
    packaged ZIP. This avoids duplicating huge NPZ-rich 500 MB-2 GB runs.
    """
    from .reporting import collect,write_summary_files,write_pdf
    OUT.mkdir(parents=True,exist_ok=True)
    sources=[OUT]
    if include_siblings:
        for sibling in sorted(ROOT.parent.glob('Euler3D_FreeSpace_Simulator_v*')):
            if sibling==ROOT or not sibling.is_dir():continue
            sources.extend(sorted(x for x in sibling.glob('Euler3D_FreeSpace_Simulator_v*-outputs') if x.is_dir()))
    sources.extend(Path(x) for x in extra_sources if str(x).strip())
    records,errors=collect(sources)
    # Write report BEFORE zipping so that report.pdf is included in the output archive.
    pdf=OUT/'report.pdf'
    audited_csv=field_csv
    if field_csv:
        import shutil
        src_csv=Path(field_csv).resolve()
        if not src_csv.is_file():raise FileNotFoundError('FIELD_COMPARISON_CSV_MISSING '+str(src_csv))
        if src_csv.stat().st_size>10_000_000:raise ValueError('FIELD_COMPARISON_CSV_TOO_LARGE')
        dest_csv=OUT/'all_runs_field_pairs_external.csv'
        if dest_csv.resolve()!=src_csv:shutil.copyfile(src_csv,dest_csv)
        audited_csv=dest_csv
        write_json(OUT/'all_runs_field_pairs_provenance.json',{'source':str(src_csv),
            'source_sha256':file_sha256(dest_csv),'interpretation':'INDEPENDENT_EXTERNAL_AUDIT_NOT_RECOMPUTED'})
    summary=write_pdf(pdf,records,errors,field_csv=audited_csv)
    write_summary_files(OUT,records,errors)
    target=ROOT.parent/f'{PREFIX}_{VERSION}-outputs.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4,allowZip64=True) as z:
        for f in sorted(OUT.rglob('*')):
            if f.is_file():
                # NPZ is already compressed; do not spend minutes compressing large arrays again.
                method=zipfile.ZIP_STORED if f.suffix.lower()=='.npz' else zipfile.ZIP_DEFLATED
                z.write(f,arcname=str(f.relative_to(ROOT.parent)),compress_type=method)
    digest=file_sha256(target)
    target.with_suffix(target.suffix+'.sha256').write_text(f'{digest}  {target.name}\n')
    # Compact shareable evidence alternative: supports multi-GB runs without
    # copying raw volumetric snapshots. This is metadata ONLY, not equivalent
    # to an archive of full vector fields.
    light=ROOT.parent/f'{PREFIX}_{VERSION}-REPORT_ONLY.zip'
    condensed=[]
    for r in records:
        diag=r.diagnostics
        if len(diag)>1000:
            ix=sorted(set([0,len(diag)-1]+[int(i*(len(diag)-1)/999) for i in range(1000)]))
            sampled=[diag[i] for i in ix]
        else:sampled=diag
        condensed.append({'name':r.name,'source':r.source,'fingerprint_sha256':r.fingerprint,
                          'config':r.config,'ledger':r.ledger,'provenance':r.provenance,
                          'diagnostics_total':len(diag),'diagnostics_exported':len(sampled),
                          'diagnostics_sampled':sampled})
    with zipfile.ZipFile(light,'w',zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for name in ('report.pdf','all_runs_summary.csv','all_runs_summary.json',
                     'all_runs_field_pairs_external.csv','all_runs_field_pairs_provenance.json'):
            path=OUT/name
            if path.is_file():z.write(path,arcname=name)
        z.writestr('all_runs_metadata.json',json.dumps({'schema':'SST-EULER-METADATA-ONLY-1',
            'warning':'Not a replacement for original full-field data; no NPZ arrays included',
            'runs':condensed},indent=2,default=str))
    light_hash=file_sha256(light)
    light.with_suffix(light.suffix+'.sha256').write_text(f'{light_hash}  {light.name}\n')
    print('ARCHIVE',target,'SHA256',digest)
    print('REPORT',pdf,'RUNS',summary['n_runs'],'COMPLETED',summary['completed'],'SCIENCE UNRESOLVED')
    print('REPORT_ONLY',light,'SHA256',light_hash,'(NO FULL 3D FIELDS)')
    if errors:print('REPORT SOURCE WARNINGS:',*errors,sep='\n - ')
    return {'archive':str(target),'report':str(pdf),'light_archive':str(light),'summary':summary}


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='task',required=True)
    sub.add_parser('preflight')
    cp=sub.add_parser('coupling');cp.add_argument('--samples',type=int,default=512);cp.add_argument('--sigma',type=float,default=.2);cp.add_argument('--profile',choices=['gaussian','mixture'],default='gaussian');cp.add_argument('--rho',type=float,default=1.);cp.add_argument('--gamma-knot',type=float,default=1.);cp.add_argument('--gamma-background',type=float,default=1.);cp.add_argument('--background-radius',type=float,default=1.);cp.add_argument('--background-height',type=float,default=1.5);cp.add_argument('--R0',type=float,default=1.)
    rb=sub.add_parser('ring-benchmark');rb.add_argument('--grid',type=int,default=48);rb.add_argument('--box',type=float,default=6.);rb.add_argument('--sigma',type=float,default=.3);rb.add_argument('--radius',type=float,default=1.);rb.add_argument('--gamma',type=float,default=1.)
    st=sub.add_parser('static');st.add_argument('--samples',type=int,default=1024);st.add_argument('--sigmas',nargs='+',type=float,default=[.012,.020,.04])
    dy=sub.add_parser('euler');dy.add_argument('--geometry',choices=['ring','ruban'],default='ring')
    dy.add_argument('--backend',choices=['numpy','cpu','xpu','cuda'],default='numpy')
    dy.add_argument('--precision',choices=['float64','float32'],default='float64')
    dy.add_argument('--grid',type=int,default=24);dy.add_argument('--box',type=float,default=6.)
    dy.add_argument('--sigma',type=float,default=.4);dy.add_argument('--samples',type=int,default=128)
    dy.add_argument('--dt',type=float,default=.003);dy.add_argument('--t-end',type=float,default=.006)
    dy.add_argument('--cfl',type=float,default=.15);dy.add_argument('--max-steps',type=int,default=10000)
    du=sub.add_parser('dual');du.add_argument('--geometry',choices=['ring','ruban'],default='ring');du.add_argument('--gpu-backend',choices=['xpu','cuda'],default='xpu')
    du.add_argument('--grid',type=int,default=24);du.add_argument('--box',type=float,default=6.);du.add_argument('--sigma',type=float,default=.4)
    du.add_argument('--samples',type=int,default=128);du.add_argument('--dt',type=float,default=.003)
    du.add_argument('--t-end',type=float,default=.006);du.add_argument('--tolerance',type=float,default=5e-4)
    pc=sub.add_parser('provider-preflight',help='Verify official v0.4.0/1.1.2 source and instantiate real A075 adapter')
    pc.add_argument('--generator-root',default=os.environ.get('SST_EULER_GENERATOR'))
    pc.add_argument('--source-root',default=os.environ.get('A075_ROOT'))
    imp=sub.add_parser('provider-import',help='Verify and ingest pinned CPU/GPU Generator archives through the P1C bridge')
    imp.add_argument('--cpu-archive',required=True)
    imp.add_argument('--gpu-archive',required=True)
    imp.add_argument('--generator-root',default=os.environ.get('SST_EULER_GENERATOR'))
    imp.add_argument('--source-root',help='A075-v0.2.9 root; defaults to source_root_recorded from the run')
    imp.add_argument('--require-live',action='store_true',help='Reject offline-only importer: require real v0.4.0 provider Adapter execution')
    imp.add_argument('--output-dir')
    arc=sub.add_parser('archive',help='Create output ZIP and PDF aggregate report from every run ledger')
    arc.add_argument('--run-source',action='append',default=[],help='Additional run folder or giant ZIP; JSON-only scan, no large NPZ extraction')
    arc.add_argument('--no-siblings',action='store_true',help='Do not scan sibling simulator versions for aggregate report')
    arc.add_argument('--field-csv',help='Optional independently audited full-field L2 comparison CSV')
    sub.add_parser('certify')
    a=ap.parse_args(argv)
    if a.task=='provider-preflight':
        from .provider_bridge import provider_runtime_check,ProviderEvidenceError
        try:
            if not a.generator_root or not a.source_root:raise ProviderEvidenceError('GENERATOR_AND_A075_ROOT_REQUIRED')
            status=provider_runtime_check(a.generator_root,a.source_root)
        except (ProviderEvidenceError,FileNotFoundError,ValueError) as exc:
            print('PROVIDER PREFLIGHT FAILED:',str(exc),file=sys.stderr);return 5
        print(json.dumps(status,indent=2))
        return 0 if status['generator_adapter_api']=='PASS' else 2
    if a.task=='provider-import':
        from .provider_bridge import ingest,ProviderEvidenceError
        import time
        output=Path(a.output_dir) if a.output_dir else OUT/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'_provider_P1C')
        try:
            record=ingest(a.cpu_archive,a.gpu_archive,output,generator_root=a.generator_root,
                          source_root=a.source_root,require_live=a.require_live)
        except (ProviderEvidenceError,FileNotFoundError,ValueError) as exc:
            print('P1C REJECTED:',str(exc),file=sys.stderr)
            return 5
        print(json.dumps({'status':'PASS_ARCHIVE_INGEST','live_adapter':record['P1C_live_provider_adapter'],
                           'output':str(output),'positions':record['matched_run']['positions']},indent=2))
        return 0
    if a.task=='preflight': print(json.dumps(preflight(),indent=2));return 0 if preflight()['status']=='PASS' else 2
    if a.task=='static':run_static(a);return 0
    if a.task=='ring-benchmark':run_ring_benchmark(a);return 0
    if a.task=='coupling':run_coupling(a);return 0
    if a.task=='euler':
        try:run_dynamics(a);return 0
        except RuntimeError as e:
            if 'unavailable' in str(e).lower():
                run=new_run('gpu_NOT_EXECUTED',a.backend)
                write_json(run/'result_ledger.json',{'backend':a.backend,'status':'NOT_EXECUTED','reason':str(e),'framework_preflight':preflight()['status']})
                print('GPU NOT_EXECUTED:',e, 'status ledger:',run)
                return 4
            raise
    if a.task=='dual':run_dual(a);return 0
    if a.task=='archive':archive(a.run_source,not a.no_siblings,a.field_csv);return 0
    if a.task=='certify':
        p=preflight()
        print(json.dumps({'certification':'REFUSED', 'reason':'P0 provider API unverified; AS02-AS06 unresolved or not executed','preflight':p},indent=2))
        return 3
    return 1

if __name__=='__main__':sys.exit(main())
