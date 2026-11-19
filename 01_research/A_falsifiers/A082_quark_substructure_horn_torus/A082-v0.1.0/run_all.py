"""A082 developmental scientific campaign using genuine Canonical Framework v1.1.2 gates."""
from __future__ import annotations
import argparse,hashlib,json,os,platform,sys,traceback,zipfile
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from framework_bootstrap import load_framework
load_framework() # verifies exact source-locked framework 1.1.2 runtime on every run
from sst_falsifier.gates import load_gate_plan,GateLedger
from core.formfactor import analytical_ring,analytical_trefoil_control,load_xyz,scale_outer,arcweights,compute_np,ring_exact,bound
from core.reporting import write_pdf

def dump(path,data):Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False,default=float)+'\n',encoding='utf-8')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description='A082 v0.1.0 developmental falsifier - no physical quark claim')
    ap.add_argument('--config',default='configs/experiment.json')
    ap.add_argument('--ruban-xyz',default=None,help='Optional geometry ONLY; cannot establish source as Ruban without A075 source lock')
    ap.add_argument('--a075-root',default=None,help='Pinned A075 source tree, including Ruban seed file')
    ap.add_argument('--gpu',choices=['auto','off','required'],default='auto')
    ap.add_argument('--no-archive',action='store_true')
    args=ap.parse_args();cfg=json.loads((ROOT/args.config).read_text())
    root=ROOT/(f'Quark_Substructure_Horn_Torus_v0.1.0-outputs')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=root/stamp;out.mkdir(parents=True,exist_ok=False)
    ledger=GateLedger(load_gate_plan(ROOT/'gate_plan.json'))
    ledger.record('G0','PASS',reason='Verified exact Framework runtime hashes; source provenance recorded',metrics={'framework_version':'1.1.2'},authority='SOURCE_INTEGRITY_ONLY')
    outer=cfg['geometric_outer_radius_m'];rc=cfg['canonical_core_radius_m']
    geom_fits=bool(rc<=outer)
    # A core of radius > outer envelope is geometrically impossible for literal packing.
    ledger.record('G1','PASS' if geom_fits else 'FAIL',metrics={'r_c_m':rc,'outer_radius_m':outer,'ratio':rc/outer,'literal_horn_singular':cfg['horn_major_radius_m']==cfg['horn_minor_radius_m']},reason='Literal canonical finite core fits outer radius' if geom_fits else 'Canonical r_c exceeds horn outer radius: literal embedded-core hypothesis fails',authority='GEOMETRIC_ONLY')
    n=cfg['n_curve'];sigma=cfg['proxy_gaussian_sigma_m']
    ring=analytical_ring(n,outer*.5)
    qtest=np.array([0.,1e13,1e14,1e15,2e15,5e15])
    qr=np.column_stack((qtest,np.zeros(len(qtest)),np.zeros(len(qtest))))
    fref=compute_np(ring,qr,sigma);fexact=ring_exact(qtest,outer*.5,sigma)
    err=float(np.max(np.abs(fref-fexact)))
    # Additional discrete arclength refinement with fixed physical geometry.
    errs=[]
    for n2 in (64,128,256,512):
        x=analytical_ring(n2,outer*.5)
        ef=compute_np(x,qr,sigma)
        errs.append({'N':n2,'max_abs_error':float(np.max(abs(ef-fexact)))})
    norm_error=float(abs(fref[0]-1.))
    passed=norm_error<1e-12 and err<1e-8
    ledger.record('G2','PASS' if passed else 'FAIL',reason=f'Analytic J0 ring parity error={err:.3e}; F(0) error={norm_error:.2e}',metrics={'error':err,'norm_error':norm_error,'refinements':errs},actual_backend='numpy_scipy_fp64',authority='PROXY_FOURIER_CONTROL')
    xyz_arg=args.ruban_xyz or cfg.get('ruban_xyz')
    if xyz_arg:
        knot=scale_outer(load_xyz(xyz_arg),outer)
        geometry_label='EXTERNAL_XYZ_PROVENANCE_NOT_QUALIFIED_AS_RUBAN'
        source_sha=sha(xyz_arg)
    else:
        knot=analytical_trefoil_control(n,outer)
        geometry_label='ANALYTICAL_T23_CONTROL_NOT_RUBAN'
        source_sha=None
    w,dsmax,arclength=arcweights(knot)
    qq=np.logspace(np.log10(cfg['q_min_inv_m']),np.log10(cfg['q_max_inv_m']),cfg['q_points'])
    # Geometric q integration: must bound max phase of each segment to avoid aliasing.
    qlim=(np.pi/4)/dsmax
    qvec=np.column_stack((qq,np.zeros(len(qq)),np.zeros(len(qq))))
    fcurve=compute_np(knot,qvec,sigma)
    resolved=(qq*dsmax<=np.pi/4)
    deviation=np.abs(1-fcurve)
    maxdev=float(np.max(deviation[resolved])) if np.any(resolved) else None
    maxq=float(np.max(qq[resolved])) if np.any(resolved) else 0.
    # Rough grid resolution for ~2*outer, neglecting padding; not a memory allocation.
    dx_req=np.pi/cfg['q_max_inv_m'];nreq=int(np.ceil((2*outer)/dx_req))
    ledger.record('G3','PASS' if qq[-1]<=qlim else 'FAIL',reason=f'Target q={qq[-1]:.3e} 1/m > line-integral quadrature q_limit={qlim:.3e} 1/m; no direct 1e-20 m resolution',metrics={'q_limit_inv_m':qlim,'target_inv_m':float(qq[-1]),'grid_min_N_each_axis':nreq,'grid_cells_N3':nreq**3,'minimum_fp64_3array_bytes':nreq**3*8*3,'spacing_required_m':dx_req},authority='NUMERICAL_RESOLUTION_ONLY')
    # Euler provider: no synthetic fallback and no claim that 2 steps certify fluid dynamics.
    euler=None
    a075root=args.a075_root or cfg.get('a075_source_root') or os.environ.get('SST_A075_ROOT')
    if a075root:
        try:
            from core.euler_bridge import run_pinned_a075
            euler=run_pinned_a075(a075root,int(cfg['a075_n']),float(cfg['a075_dt']),int(cfg['a075_steps']),float(cfg['a075_length_unit_m']),float(cfg['a075_velocity_unit_m_s']))
            dump(out/'EULER_RESULT.json',euler)
            ledger.record('G4','PASS',reason='Real source-pinned Euler RK4 steps executed: screening only, not spatial/temporal certification',metrics={'n':euler['n'],'steps':euler['steps'],'relative_energy_drift':euler['relative_energy_drift']},actual_backend=euler['backend'],authority='EULER_SCREENING_ONLY')
        except Exception as exc:
            ledger.record('G4','UNRESOLVED',reason='SOURCE_OR_EXECUTION_FAILURE '+repr(exc),metrics={'traceback':traceback.format_exc()[:5000]},execution_status='EXECUTED',authority='NO_EULER_ATTESTATION')
    else:
        ledger.record('G4','NOT_RUN_PREREQUISITE',reason='Pinned A075 source tree and Ruban seed not supplied; Euler v0.4.0 adapter cannot execute',execution_status='NOT_EXECUTED')
    gpu_record={'executed':False,'actual_backend':None,'reason':'Not attempted'}
    gpu_f=None
    if args.gpu!='off':
        try:
            from core.gpu_kernel import compute_gpu
            gpu_f,gpu_meta=compute_gpu(knot,qvec[resolved],sigma)
            gpu_record=gpu_meta
            gpu_record['source_sha256']=sha(ROOT/'core/gpu_kernel.py')
            gpu_record['input_sha256']=hashlib.sha256(knot.tobytes()+qvec[resolved].tobytes()+str(sigma).encode()).hexdigest()
            dump(out/'GPU_RESULT.json',{'meta':gpu_record,'observable_real':gpu_f.real.tolist(),'observable_imag':gpu_f.imag.tolist()})
            ledger.record('G5','PASS',reason='Independent tensor Fourier kernel actually ran on accelerator',metrics={'device':gpu_meta['device_name'],'precision':gpu_meta['precision']},actual_backend=gpu_meta['actual_backend'],authority='GPU_PROXY_ONLY')
        except Exception as exc:
            gpu_record['reason']=str(exc)
            ledger.record('G5','NOT_RUN_PREREQUISITE',reason='GPU kernel did not execute: '+str(exc),execution_status='NOT_EXECUTED')
    else:
        gpu_record['reason']='Disabled explicitly'
        ledger.record('G5','NOT_RUN_PREREQUISITE',reason='GPU explicitly disabled; never counted as a second implementation',execution_status='NOT_EXECUTED')
    if gpu_f is None:
        ledger.record('G6','NOT_RUN_PREREQUISITE',reason='No executed GPU result to compare',execution_status='NOT_EXECUTED')
    else:
        parity=float(np.max(abs(gpu_f-fcurve[resolved])))
        good=parity<=1e-9
        ledger.record('G6','PASS' if good else 'FAIL',reason=f'GPU/CPU proxy parity absolute error {parity:.3g}',metrics={'max_abs_error':parity,'tolerance':1e-9},authority='PROXY_BACKEND_PARITY')
    ledger.record('G7','UNRESOLVED',reason='No derived Euler-to-electroweak/QCD interaction current; arbitrary proxy is not a scattering amplitude',execution_status='NOT_EXECUTED')
    ledger.record('G8','UNRESOLVED',reason='Physical compositeness inference prohibited: G3,G6,G7 are not all qualified; no LHC likelihood comparison',execution_status='NOT_EXECUTED')
    details={'schema':'SST-A082-SCREEN-1','geometry_label':geometry_label,'geometry_source_sha256':source_sha,'q_threshold_m_inv':1e20,'q_max_m_inv':float(qq[-1]),'q_max_resolved_m_inv':maxq,'line_quadrature_q_limit_inv_m':qlim,'n_grid_required_3d':nreq,'n_grid_cells':nreq**3,'canonical_core_fits_outer':geom_fits,'canonical_core_m':rc,'outer_radius_m':outer,'horn_ratio_R_a':cfg['horn_major_radius_m']/cfg['horn_minor_radius_m'],'reference_exact_max_abs_error':err,'reference_f_zero':float(fref[0].real),'reference_refinement':errs,'max_proxy_deviation_resolved':maxdev,'gaussian_sigma_m':sigma,'bound_target_q':float(bound(qq[-1],sigma)),'arclength_m':arclength,'ds_max_m':dsmax,'coupling_model':'PROXY_ONLY_NOT_DERIVED','grid_spacing_required_m':dx_req}
    dump(out/'RESULTS.json',details)
    dump(out/'FORMFACTOR_SAMPLES.json',{'q_inv_m':qq.tolist(),'F_real':fcurve.real.tolist(),'F_imag':fcurve.imag.tolist(),'quadrature_resolved':resolved.tolist(),'gaussian_envelope_upper_bound':bound(qq,sigma).tolist(),'pointlike_reference':1.0})
    dump(out/'BACKEND_MANIFEST.json',{'python_reference':{'executed':True,'actual_backend':'numpy_scipy_fp64','source_path':'core/formfactor.py','source_sha256':sha(ROOT/'core/formfactor.py'),'precision':'float64/complex128','observable':'resolved F(q) real & imag'},'gpu':gpu_record,'euler':euler if euler else {'executed':False,'status':ledger.status('G4')},'dual_execution_status':'PASS_PROXY_ONLY' if gpu_f is not None and ledger.status('G6')=='PASS' else 'BLOCKED_DUAL_EXECUTION'})
    dump(out/'SOURCE_PROVENANCE.json',json.loads((ROOT/'SOURCE_PROVENANCE.json').read_text()))
    dump(out/'CONFIG_SNAPSHOT.json',cfg)
    ledger.write(out/'GATE_LEDGER.json')
    ld=json.loads((out/'GATE_LEDGER.json').read_text())
    dump(out/'RUN_SUMMARY.json',{'overall_scientific_status':'UNRESOLVED_QUARK_INTERACTION','scope':'DEVELOPMENT_SCREENING','framework_runtime_verified':True,'cpu_executed':True,'gpu_executed':gpu_f is not None,'euler_executed':euler is not None,'literal_geometry_rejected':not geom_fits,'physical_quark_claim':False,'run_id':stamp,'gate_status':{k:ledger.status(k) for k in ledger.defs}})
    from core.reporting import write_pdf
    pdf=out/'A082-v0.1.0_FALSIFIER_REPORT.pdf'
    write_pdf(pdf,ld,details,json.loads((ROOT/'SOURCE_PROVENANCE.json').read_text()))
    manifest=[]
    for file in sorted(out.rglob('*')):
        if file.is_file():manifest.append({'path':file.relative_to(out).as_posix(),'sha256':sha(file),'bytes':file.stat().st_size})
    dump(out/'OUTPUT_MANIFEST.json',{'files':manifest})
    # Publish a separate PDF at project parent (do not overwrite old outputs).
    parent_pdf=ROOT.parent/(f'A082-v0.1.0_{stamp}_FALSIFIER_REPORT.pdf')
    import shutil;shutil.copy2(pdf,parent_pdf)
    if not args.no_archive:
        archive=ROOT.parent/(f'Quark_Substructure_Horn_Torus_v0.1.0-outputs.zip')
        if archive.exists():archive=ROOT.parent/f'Quark_Substructure_Horn_Torus_v0.1.0-outputs_{stamp}.zip'
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for item in sorted(root.rglob('*')):
                if item.is_file():z.write(item,item.relative_to(ROOT))
        (Path(str(archive)+'.sha256')).write_text(sha(archive)+'  '+archive.name+'\n')
        print('OUTPUT_ARCHIVE',archive)
    print('RUN_ROOT',out)
    print('REPORT',parent_pdf)
    print('OVERALL UNRESOLVED_QUARK_INTERACTION; GPU',ledger.status('G5'),'EULER',ledger.status('G4'))
    # Fail closed when accelerator execution was explicitly required by the operator.
    return 3 if args.gpu=='required' and ledger.status('G5')!='PASS' else 0

if __name__=='__main__':raise SystemExit(main())
