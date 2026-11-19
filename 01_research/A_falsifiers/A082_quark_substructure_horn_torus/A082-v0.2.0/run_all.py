"""A082-v0.2.0 run entrypoint: framework source-verified, truthful dual-backend gates."""
from __future__ import annotations
import argparse,hashlib,json,math,os,platform,shutil,sys,traceback,zipfile
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from framework_bootstrap import load_framework
load_framework()
from sst_falsifier.gates import load_gate_plan,GateLedger
from core.formfactor import analytical_ring,analytical_trefoil_control,arcweights,compute_np,ring_exact
from core.coupling import passive_shear_continuity,source_nonidentifiability
from core.euler_campaign import campaign, n_required
from core.reporting import write_pdf

OUTPUT_PREFIX='Quark_Substructure_Horn_Torus'

def dump(path,data):Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False,default=float)+'\n',encoding='utf-8')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main(argv=None):
    ap=argparse.ArgumentParser(description='A082 v0.2.0 source-locked Euler and current-candidate falsifier')
    ap.add_argument('--config',default='configs/experiment.json')
    ap.add_argument('--a075-root',default=None,help='Exact A075 solver and seed tree; verified hashes required')
    ap.add_argument('--profile',choices=['smoke','pilot','qualification'],default='smoke')
    ap.add_argument('--gpu',choices=['auto','off','required'],default='auto')
    ap.add_argument('--gpu-device',choices=['auto','cuda','xpu'],default='auto')
    ap.add_argument('--strict',action='store_true',help='Exit nonzero unless every physics gate is qualified')
    ap.add_argument('--no-archive',action='store_true')
    args=ap.parse_args(argv)
    cfile=Path(args.config);cfile=cfile if cfile.is_absolute() else ROOT/cfile
    cfg=json.loads(cfile.read_text(encoding='utf-8'))
    outroot=ROOT/f'{OUTPUT_PREFIX}_v0.2.0-outputs'
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=outroot/stamp;out.mkdir(parents=True,exist_ok=False)
    ledger=GateLedger(load_gate_plan(ROOT/'gate_plan.json'))
    ledger.record('G0','PASS',reason='Framework v1.1.2 runtime source hashes verified at bootstrap',authority='TECHNICAL_SOURCE_INTEGRITY')
    scales=cfg['length_scales'];outer=scales['hadronic_environment_outer_radius_m'];core=scales['canonical_knot_core_radius_m']
    R=scales['horn_major_radius_m'];a=scales['horn_minor_radius_m']
    distinct=(not scales['literal_containment_required']) and outer>0 and core>0 and R>0 and a>0
    smooth=R>a;literal_packing=core<=outer
    ledger.record('G1','PASS' if distinct else 'FAIL',
          metrics={'core_over_outer':core/outer,'literal_core_fits':literal_packing,'R_over_a':R/a,'horn_smooth':smooth,
                   'hypotheses_separated':distinct},
          reason='Decoupled environment and candidate current explicitly separated; literal r_c>outer containment fails and exact horn R=a has inner singularity' if distinct else 'Geometrical hypothesis mixing remains',
          authority='GEOMETRIC_MODEL_SEPARATION_ONLY')
    proxy=cfg['proxy'];n=proxy['curve_points'];sigma=proxy['gaussian_sigma_m']
    ring=analytical_ring(n,outer/2)
    qtest=np.array([0.,1e13,1e14,1e15,2e15,5e15]);qvectors=np.column_stack((qtest,0*qtest,0*qtest))
    f=compute_np(ring,qvectors,sigma);fexact=ring_exact(qtest,outer/2,sigma)
    err=float(np.max(abs(f-fexact)));fzero=float(abs(f[0]-1))
    ledger.record('G2','PASS' if err<proxy['ring_control_tolerance'] and fzero<1e-12 else 'FAIL',
          metrics={'max_abs_error':err,'F0_error':fzero},reason=f'J0 exact ring parity error={err:.3e}, F(0) error={fzero:.3e}',actual_backend='numpy-scipy-fp64',authority='MATHEMATICAL_PROXY_CONTROL')
    knot=analytical_trefoil_control(n,outer);_,ds,_=arcweights(knot)
    q=np.logspace(math.log10(proxy['q_min_m_inv']),math.log10(proxy['q_max_m_inv']),proxy['q_points'])
    qlim=(math.pi/4)/ds;resolved=q*ds<=math.pi/4
    qvec=np.column_stack((q,0*q,0*q));fp=compute_np(knot,qvec,sigma)
    qtarget=scales['target_inverse_length_m_inv'];Ndirect=math.ceil(2*outer*qtarget/math.pi)
    direct_resolved=qtarget<=qlim
    ledger.record('G3','PASS' if direct_resolved else 'FAIL',
          metrics={'target_q_m_inv':qtarget,'quadrature_q_limit_m_inv':qlim,'n_3d_axis':Ndirect},
          reason='Direct target q resolved by phase quadrature' if direct_resolved else 'Target inverse length unresolved by sampled spatial quadrature; no collider inference',
          authority='NUMERICAL_RESOLUTION_ONLY')
    campaign_result={'overall':'NOT_EXECUTED_NO_PINNED_A075_SOURCE'}
    source_root=args.a075_root or os.environ.get('SST_A075_ROOT')
    if source_root:
        try:
            campaign_result=campaign(source_root,cfg,args.profile)
            dump(out/'EULER_CAMPAIGN.json',campaign_result)
            failed=bool(campaign_result['errors'])
            numeric=all(campaign_result[x].get('status')=='DIAGNOSTIC_ONLY' for x in ('spatial_screen','temporal_screen'))
            ledger.record('G4','UNRESOLVED',
              reason='Source-pinned full-field Euler campaign executed; physical material-core and circulation qualification still absent' if numeric and not failed else 'Euler campaign incomplete, convergence or source qualification unclosed',
              metrics={'case_counts':{k:len(v) for k,v in campaign_result.get('study_results',{}).items()},
                       'error_count':len(campaign_result.get('errors',{})),
                       'spatial_screen':campaign_result.get('spatial_screen',{}),
                       'temporal_screen':campaign_result.get('temporal_screen',{})},
              actual_backend='numpy-scipy-fft-fp64' if numeric else None,authority='EXECUTED_NUMERICAL_DIAGNOSTIC_ONLY')
        except Exception as exc:
            campaign_result={'overall':'SOURCE_OR_EXECUTION_BLOCKED','error':repr(exc),'traceback':traceback.format_exc()[-5000:]}
            dump(out/'EULER_CAMPAIGN.json',campaign_result)
            ledger.record('G4','NOT_RUN_PREREQUISITE',reason='A075/Ruban source not qualified or Euler blocked: '+repr(exc),execution_status='NOT_EXECUTED')
    else:
        ledger.record('G4','NOT_RUN_PREREQUISITE',reason='Exact source-pinned A075 solver and Ruban seed unavailable; no synthetic substitution',execution_status='NOT_EXECUTED')
    gpu={'executed':False,'reason':'GPU not requested or source unavailable'}
    if source_root and args.gpu!='off':
        try:
            from core.gpu_euler import run_gpu_against
            gc=cfg['gpu_parity'];gpu=run_gpu_against(source_root,n=gc['n'],dt=gc['dt_code'],final_time=gc['t_final_code'],
                    preferred=args.gpu_device,memory_cap_gib=cfg['euler_campaign']['max_memory_gib'])
            dump(out/'GPU_EULER_PARITY.json',gpu)
            ledger.record('G5','PASS',reason='Full-field spectral Euler executed on real GPU with native float64/complex128',
                          metrics={'device':gpu['device_name'],'n':gpu['n'],'steps':gpu['steps']},actual_backend='torch-'+gpu['device_kind']+'-fp64',authority='GPU_GRID_MATCHED_NUMERICS_ONLY')
        except Exception as exc:
            gpu={'executed':False,'reason':repr(exc),'requested_device':args.gpu_device}
            ledger.record('G5','NOT_RUN_PREREQUISITE',reason='No actual GPU full-field Euler execution: '+repr(exc),execution_status='NOT_EXECUTED')
    else:
        ledger.record('G5','NOT_RUN_PREREQUISITE',reason='GPU path disabled or pinned A075 provider not available',execution_status='NOT_EXECUTED')
    if gpu.get('executed'):
        good=gpu['parity_screen_met']
        ledger.record('G6','PASS' if good else 'FAIL',
            metrics={'field_relative_l2':gpu['relative_fourier_field_l2_error'],
                     'marker_rms_over_small_core':gpu['relative_marker_rms_over_0.154']},
            reason='Independent field+marker matched-grid parity screen (not continuum validation)',
            authority='NUMERICAL_PARITY_ONLY')
    else:
        ledger.record('G6','NOT_RUN_PREREQUISITE',reason='No executed full-field GPU result to compare',execution_status='NOT_EXECUTED')
    control=passive_shear_continuity()
    sensitivity=source_nonidentifiability()
    dump(out/'CURRENT_CONSERVATION_CONTROL.json',control)
    dump(out/'INTERACTION_MIXTURE_SENSITIVITY.json',sensitivity)
    ledger.record('G7','UNRESOLVED',
          reason='Exact passive-scalar continuity control executed, but rho_q is assumed; no vorticity-derived gauge-consistent quark current',
          metrics={'continuity_normalized_residual':control['dimensionless_max_residual'],
                   'charge_relative_drift':control['relative_total_charge_deviation'],
                   'derived_current':False},authority='MATHEMATICAL_CANDIDATE_ONLY')
    ledger.record('G8','UNRESOLVED',reason='No derived scattering current, no resolved 1e20 1/m physical response, and no collider likelihood; physical claim prohibited',execution_status='NOT_EXECUTED')
    details={'schema':'SST-A082-RESULT-2','run_id':stamp,'release':'v0.2.0',
       'overall_status':'DEVELOPMENT_UNRESOLVED_QUARK_INTERACTION',
       'ring_max_abs_error':err,'ring_F0_abs_error':fzero,
       'q_max_resolved_m_inv':float(q[resolved].max()) if np.any(resolved) else 0.,
       'q_quadrature_limit_m_inv':float(qlim),'q_target_m_inv':qtarget,
       'direct_grid_n_per_axis':Ndirect,'direct_grid_n_cubed':Ndirect**3,
       'core_over_envelope':core/outer,'horn_ratio':R/a,
       'separated_environment_and_current':distinct,'singular_horn_boundary':R==a,
       'euler_campaign':{k:v for k,v in campaign_result.items() if k!='study_results'},
       'gpu_euler':gpu, 'continuity_control':control,'interaction_mixture':sensitivity,
       'four_effective_core_point_requirement_n':n_required(),
       'physical_quark_claim':False,'source_provenance':'SOURCE_PROVENANCE.json'}
    dump(out/'RESULTS.json',details)
    dump(out/'FORMFACTOR_SAMPLES.json',{'q_inv_m':q.tolist(),'F_real':fp.real.tolist(),'F_imag':fp.imag.tolist(),
                   'resolved_quadrature_mask':resolved.tolist(),'source':'ANALYTIC_T23_CONTROL_NOT_RUBAN'})
    dump(out/'CONFIG_SNAPSHOT.json',cfg)
    backends={'schema':'SST-A082-BACKEND-MANIFEST-2',
       'reference_formfactor':{'executed':True,'backend':'numpy-scipy-fp64','role':'MATHEMATICAL_PROXY_ONLY'},
       'reference_euler':{'executed':bool(source_root and 'study_results' in campaign_result),
                          'backend':'numpy-scipy-fft-fp64','status':ledger.status('G4')},
       'gpu_euler':gpu, 'independent_dynamic_backend_parity':ledger.status('G6'),
       'science_claim':'UNRESOLVED'}
    dump(out/'BACKEND_MANIFEST.json',backends)
    dump(out/'SOURCE_PROVENANCE.json',json.loads((ROOT/'SOURCE_PROVENANCE.json').read_text()))
    ledger.write(out/'GATE_LEDGER.json')
    dump(out/'RUN_SUMMARY.json',{'run_id':stamp,'overall_scientific_status':details['overall_status'],
             'gate_statuses':{k:ledger.status(k) for k in ledger.defs},'physical_quark_claim':False})
    pdf=out/'A082-v0.2.0_FALSIFIER_REPORT.pdf'
    write_pdf(pdf,ledger.to_dict(),details,json.loads((ROOT/'SOURCE_PROVENANCE.json').read_text()))
    manifest=[]
    for file in sorted(out.rglob('*')):
        if file.is_file():manifest.append({'path':file.relative_to(out).as_posix(),'sha256':sha(file),'bytes':file.stat().st_size})
    dump(out/'OUTPUT_MANIFEST.json',{'schema':'SST-A082-OUTPUT-MANIFEST-2','files':manifest})
    parent=ROOT.parent/f'A082-v0.2.0_{stamp}_FALSIFIER_REPORT.pdf';shutil.copy2(pdf,parent)
    if not args.no_archive:
        archive=ROOT.parent/f'{OUTPUT_PREFIX}_v0.2.0-outputs_{stamp}.zip'
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
            for f in sorted(out.rglob('*')):
                if f.is_file():z.write(f,f.relative_to(ROOT))
        (ROOT.parent/(archive.name+'.sha256')).write_text(sha(archive)+'  '+archive.name+'\n',encoding='utf-8')
        print('OUTPUT_ARCHIVE',archive)
    print('RUN_ROOT',out);print('REPORT',parent)
    print('GATES', {k:ledger.status(k) for k in ledger.defs})
    if args.gpu=='required' and ledger.status('G5')!='PASS':return 3
    if args.strict and any(ledger.status(k)!='PASS' for k in ledger.defs):return 4
    return 0
if __name__=='__main__':raise SystemExit(main())
