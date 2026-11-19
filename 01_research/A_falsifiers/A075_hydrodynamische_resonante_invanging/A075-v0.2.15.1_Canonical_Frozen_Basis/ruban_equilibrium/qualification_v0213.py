"""A075 v0.2.13: independent quadrature and fixed-regulator core resolution.

This stage consumes the immutable v0.2.12 candidate coordinates. It never
reoptimizes a shape to hide cross-quadrature discrepancies. Spectral calls are
fail-closed unless EVERY scientific gate passes. Outputs are create-only.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,sys,zipfile
from pathlib import Path
import numpy as np
from scipy.signal import resample
from .core import GAMMA,DELTA,B_REFERENCE,LAMBDA
from .runner import verify,load_a007_at_uniform_theta
from .free_gauge_nk import GaugeSlice,axial_spin,eval_system,geometric_quality
from .high_order import validate
from .independent_quadrature import (field_periodic,field_gauss,independent_error,local_coefficient)
from .gauge_linearization import gauge_flow,linearize

ROOT=Path(__file__).resolve().parents[1]
NAME='A075_Hydrodynamische_Resonante_Invanging'
VERSION='v0.2.13'

def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')

def source_candidate(n):
    f=ROOT/'inputs/parent_v0212'/f'RE_N{n}_GAUGE_FIXED.npz'
    if not f.exists():raise ValueError('Missing pinned v0.2.12 reference for '+str(n))
    with np.load(f) as d:
        x=np.asarray(d['points'],float)
        ref=np.asarray(d['source_reference_points'],float)
        disp=np.asarray(d['normal_displacements'],float)
        velocities=np.asarray(d['axial_velocity'],float)
    if x.shape!=(n,3) or ref.shape!=(n,3) or disp.shape!=(n,2) or velocities.shape!=(2,):
        raise RuntimeError('Invalid previous solution shape')
    if np.max(np.abs(ref-load_a007_at_uniform_theta(n)))>2e-12:
        raise RuntimeError('Previous reference not equal to pinned A007 interpolation')
    gauge=GaugeSlice.from_reference(ref)
    reconstructed=ref+disp[:,0,None]*gauge.normal1+disp[:,1,None]*gauge.normal2
    if np.max(np.abs(reconstructed-x))>5e-12:raise RuntimeError('Previous normal-graph reconstruction inconsistent')
    parent_file_hash=hashfile(f)
    return x,ref,disp,velocities,parent_file_hash,gauge


def refit_speeds(x, vel):
    """Fit same two rigid axial motions from the CURRENT geometry and velocity."""
    d=__import__('ruban_equilibrium.core',fromlist=['derivative']).derivative(x)
    speed=np.linalg.norm(d,axis=1)
    t=d/speed[:,None]
    proj=lambda y:y-np.sum(y*t,axis=1)[:,None]*t
    ez=np.broadcast_to([0.,0.,1.],x.shape)
    spin=axial_spin(x)
    A=np.column_stack([(proj(z)*np.sqrt(speed[:,None])).ravel() for z in (ez,spin)])
    b=(proj(vel)*np.sqrt(speed[:,None])).ravel()
    u,om=np.linalg.lstsq(A,b,rcond=None)[0]
    rem=proj(vel-u*ez-om*spin)
    eps=float(np.sqrt(np.sum(speed*np.sum(rem*rem,axis=1))/np.sum(speed))/GAMMA)
    return {'epsilon':eps,'U':float(u),'Omega':float(om)}


def evaluate(x,delta=DELTA, *, gauss=(4,6), accelerator=True):
    n=len(x)
    v0=field_periodic(x,delta,accelerator=accelerator)
    v4=field_gauss(x,delta,gauss[0],accelerator=accelerator)
    v6=field_gauss(x,delta,gauss[1],accelerator=accelerator)
    a,b,c=refit_speeds(x,v0),refit_speeds(x,v4),refit_speeds(x,v6)
    dd=independent_error_no_recompute(x,v0,v4,v6)
    geo=geometric_quality(x,delta=delta)
    return {'N':n,'delta':delta,'local_coefficient_renormalized':local_coefficient(delta),
            'epsilon_trapezoid':a['epsilon'],'epsilon_gauss4':b['epsilon'],
            'epsilon_gauss6':c['epsilon'],
            'U_trapezoid':a['U'],'Omega_trapezoid':a['Omega'],
            'U_gauss6':c['U'],'Omega_gauss6':c['Omega'],
            **dd,**geo}


def independent_error_no_recompute(x,v0,v4,v6):
    from .core import derivative
    d=derivative(x);speed=np.linalg.norm(d,axis=1);t=d/speed[:,None]
    def rms(dv):
        dv=dv-np.sum(dv*t,axis=1)[:,None]*t
        return float(np.sqrt(np.sum(speed*np.sum(dv*dv,axis=1))/np.sum(speed))/GAMMA)
    return {'quad_trap_gauss4_normal_rms':rms(v0-v4),
            'quad_gauss4_gauss6_normal_rms':rms(v4-v6),
            'quad_trap_gauss6_normal_rms':rms(v0-v6),
            'quad_trap_gauss6_max_velocity':float(np.max(np.linalg.norm(v0-v6,axis=1)))}


def assess(rows,source, solver_status, *, independent_roots=False, residual_tol=1e-8, quad_tol=1e-7,
           speed_tol=5e-5, segment_tol=.25):
    by={z['N']:z for z in rows if abs(z['delta']-DELTA)<1e-12}
    levels=sorted(by)
    resolutions=[n for n in levels if by[n]['max_segment_over_delta']<=segment_tol]
    last=by[levels[-1]]
    triad=len(resolutions)>=3 and all(resolutions[-1]//(2**k) in resolutions for k in range(3))
    eq=max(last['epsilon_trapezoid'],last['epsilon_gauss4'],last['epsilon_gauss6'])<=residual_tol
    quad=last['quad_trap_gauss6_normal_rms']<=quad_tol and last['quad_gauss4_gauss6_normal_rms']<=quad_tol
    speed=False
    if len(resolutions)>=3:
        a,b,c=(by[resolutions[-j]] for j in (3,2,1))
        speed=all(abs(c[k]-b[k])<speed_tol and abs(b[k]-a[k])<speed_tol for k in ('U_gauss6','Omega_gauss6'))
    continuous=False # NEVER promote to rigorous existence proof by a finite scan
    # A numerical *qualification* gate can pass; mathematical proof remains false.
    gates={'G0_source_hashes':bool(source),
           'G1_triple_quadrature_consistency':bool(quad),
           'G2_three_resolved_spatial_levels':bool(triad),
           'G3_independent_low_residual':bool(eq),
           'G4_axial_speed_resolution':bool(speed),
           'G5_parent_newton_success':solver_status=='FINITE_N_CANDIDATE',
           'G6_three_independent_roots':bool(independent_roots)}
    qualified=all(gates.values())
    return {'gates':gates,'numerically_qualified_relative_equilibrium':qualified,
        'mathematical_exact_equilibrium_proven':continuous,
        'physical_stability':'UNRESOLVED',
        'linear_spectral_status':'ELIGIBLE_NOT_RUN' if qualified else 'BLOCKED_UNQUALIFIED_BASE_STATE',
        'core_regularizer_delta_fixed_for_spatial_gate':DELTA,
        'delta_variation_is_model_sensitivity_not_discretization_convergence':True,
        'thresholds':{'max_segment_over_delta':segment_tol,'quad_error_rms':quad_tol,
            'equilibrium_residual':residual_tol,'U_Omega_delta':speed_tol},
        'n_levels':levels,'well_resolved_n_levels':resolutions,
        'parent_newton_stop':solver_status,
        'three_independently_optimized_equilibria_submitted':bool(independent_roots),
        'topological_certification':'NOT_RUN','Euler_3D':'NOT_RUN',
        'Ruban_2018_author_trajectory':'NOT_REPRODUCED'}


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['VERIFY','QUALIFY','SPECTRUM'])
    ap.add_argument('--parent-n',type=int,default=1024)
    ap.add_argument('--n-levels',default='256,512,1024')
    ap.add_argument('--delta-values',default='0.04,0.05,0.06')
    ap.add_argument('--run-id',default='')
    ap.add_argument('--allow-expensive',action='store_true')
    ap.add_argument('--accelerator',choices=['auto','numpy','numba'],default='auto')
    ap.add_argument('--spectrum-h',type=float,default=1e-5)
    args=ap.parse_args(argv)
    src=verify()
    if args.command=='VERIFY':print(json.dumps(src,indent=2));return 0
    from .independent_quadrature import _numba_sum
    accelerated= args.accelerator=='numba' or (args.accelerator=='auto' and _numba_sum is not None)
    if args.accelerator=='numba' and _numba_sum is None:raise RuntimeError('Numba not available')
    levels=[int(x) for x in args.n_levels.split(',')]
    deltas=[float(x) for x in args.delta_values.split(',')]
    if levels!=sorted(set(levels)) or min(levels)<32 or any(n%2 for n in levels):raise ValueError('Unique even ascending N>=32')
    if args.parent_n not in (128,256,512,1024):raise ValueError('Parent N must be existing source')
    if max(levels)>2048:raise ValueError('Max 2048 without separate resource study')
    if not args.allow_expensive and max(levels)>512:raise ValueError('N>512 requires --allow-expensive')
    if sorted(set(deltas))!=deltas or any(not(0<d<1) for d in deltas) or DELTA not in deltas:
        raise ValueError('Include exact 0.05 delta with sorted unique values')
    rid=args.run_id or 'A007_T23_QUADRATURE_CORE_PILOT_001'
    if not rid or any(not(c.isalnum() or c in '-_') for c in rid):raise ValueError('Invalid run identifier')
    root=ROOT/f'{NAME}_{VERSION}-outputs'/rid
    archive=ROOT.parent/f'{NAME}_{VERSION}_{rid}_outputs.zip'
    if root.exists() or archive.exists() or Path(str(archive)+'.sha256').exists():raise FileExistsError('Run already exists; refusing overwrite')
    x,ref,displ,axial,parent_hash,gauge=source_candidate(args.parent_n)
    parent_data=json.loads((ROOT/'inputs/parent_v0212/SCIENTIFIC_ASSESSMENT.json').read_text())
    parent_csv=(ROOT/'inputs/parent_v0212/EQUILIBRIUM_CONVERGENCE.csv').read_text().splitlines()
    parent_rows=list(csv.DictReader(parent_csv))
    parent_row=next(d for d in parent_rows if int(d['N'])==args.parent_n)
    status=parent_row['newton_stop']
    root.mkdir(parents=True)
    rows=[];sensitivity=[]
    for n in levels:
        from scipy.signal import resample
        new_x=resample(x,n,axis=0) if n!=len(x) else x.copy()
        r=evaluate(new_x,DELTA,accelerator=accelerated)
        rows.append(r)
        print(f'N={n} eps_trap={r["epsilon_trapezoid"]:.6g} eps_GL6={r["epsilon_gauss6"]:.6g} '
              f'quad_GL={r["quad_trap_gauss6_normal_rms"]:.6g} edge/delta={r["max_segment_over_delta"]:.4f}',flush=True)
    # The regulator changes the model. Record sensitivity on the SAME geometry,
    # always recalculating the local induction term to keep Lambda fixed.
    for delta in deltas:
        if delta==DELTA:
            r=next(z for z in rows if z['N']==args.parent_n) if args.parent_n in levels else evaluate(x,delta,accelerator=accelerated)
        else:r=evaluate(x,delta,accelerator=accelerated)
        sensitivity.append(r)
    assessment=assess(rows,src,status,independent_roots=False)
    # G6 is deliberately hard-failed: all N here resample ONE frozen parent.
    # Never mislabel this as independently converged separate N equilibria.
    assessment['parent_v0212_archive_sha256_source_npz']=parent_hash
    assessment['qualifier_uses_parent_shape_without_reoptimization']=True
    assessment['discrete_base_shape_at_parent_N']=args.parent_n
    assessment['source_manifest_v029_unchanged']=True
    assessment['spectrum_requested']=args.command=='SPECTRUM'
    config={'catalog_id':'A075','version':VERSION,'run_id':rid,'parent_release':'v0.2.12',
        'input_reference_SHA256':parent_hash,'A007_and_A075_source':src,'delta_ref':DELTA,
        'delta_values_for_sensitivity':deltas,'Lambda':LAMBDA,'Gamma':GAMMA,'B0_exact':'77/500',
        'quadratures':['N-node periodic trapezoid','N-panel 4-node Gauss-Legendre','N-panel 6-node Gauss-Legendre'],
        'quadrature_interpolant':'real Fourier on fixed candidate shape',
        'regularizer_policy':'Lambda fixed, local tilde-Lambda updated whenever delta changes',
        'N_levels':levels,'parent_N':args.parent_n,
        'acceleration':'NUMBA' if accelerated else 'NUMPY',
        'scientific_status':'DEVELOPMENT_ONLY',
        'A075_Framework_v1_1_0_gates_invoked':False}
    dump(root/'RUN_CONFIG.json',config)
    with (root/'QUADRATURE_SPATIAL_CONVERGENCE.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    with (root/'DELTA_MODEL_SENSITIVITY.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=sensitivity[0].keys());w.writeheader();w.writerows(sensitivity)
    if args.command=='SPECTRUM' and assessment['numerically_qualified_relative_equilibrium']:
        j=linearize(gauge,displ.reshape(-1),delta=DELTA,h=args.spectrum_h)
        e=j.pop('eigenvalues');mat=j.pop('matrix')
        if mat is not None:np.savez_compressed(root/'GAUGE_REDUCED_JACOBIAN.npz',matrix=mat)
        dump(root/'SPECTRUM.json',{**j,'eigenvalues':[[float(q.real),float(q.imag)] for q in e],
            'linear_stability_status':'FINITE_N_NOT_CONTINUUM_CERTIFIED'})
        assessment['linear_spectral_status']='FINITE_N_NUMERIC_ONLY'
    else:
        dump(root/'SPECTRUM_GATE.json',{'status':assessment['linear_spectral_status'],
            'eigenvalues_computed':0,'reason':'G0-G6 must pass before spectral inference'})
    dump(root/'SCIENTIFIC_ASSESSMENT.json',assessment)
    report=['# A075 v0.2.13 - Independent quadrature and core-scale qualification','',
        '**Status: '+assessment['linear_spectral_status']+' / PHYSICAL_STABILITY_UNRESOLVED**','',
        'Parent candidate: A075-v0.2.12, exact A007 B0=77/500; no reoptimization.','',
        'Ruban delta is a filament regularizer, NOT a 3D Gaussian Euler core.','',
        'All three integrals share the same physical filament and same Fourier interpolant. Gauss-Legendre 4/6 evaluate off-grid sources independently of periodic trapezoid.',
        '', '| N | trapezoid eps | Gauss4 eps | Gauss6 eps | trap-Gauss6 normal RMS | max segment/delta |',
        '|---:|---:|---:|---:|---:|---:|']
    for r in rows:report.append(f'| {r["N"]} | {r["epsilon_trapezoid"]:.9g} | {r["epsilon_gauss4"]:.9g} | {r["epsilon_gauss6"]:.9g} | {r["quad_trap_gauss6_normal_rms"]:.9g} | {r["max_segment_over_delta"]:.6g} |')
    report+=['','## Gates','']
    for k,v in assessment['gates'].items():report.append(f'- {k}: {"PASS" if v else "FAIL_OR_NOT_EVALUABLE"}')
    report+=['','## Interpretation','',
        'Three independently recomputed equilibria (G6), a successful Newton stop, three well-resolved grids, quadrature agreement and near-zero residual are mandatory before spectral inference.',
        'Changing delta at fixed Lambda includes local induction renormalization and is a model-parameter sensitivity check, NOT convergence to a unique delta=0 continuum model.',
        'Unqualified bases have NO eigenvalues generated. No claim about exact continuum equilibrium, physical lifetime, topological conservation, or full 3D Euler stability.',
        '', 'Reference: V. P. Ruban (2018), Long-lived quantum vortex knots, DOI 10.1134/S0021364018050120.']
    (root/'FALSIFIER_REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf8')
    create_pdf(root,rows,assessment)
    hashes={str(p.relative_to(root)):hashfile(p) for p in sorted(root.rglob('*')) if p.is_file()}
    dump(root/'MANIFEST_SHA256.json',{'algorithm':'SHA-256','files':hashes})
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as f:
        for p in sorted(root.rglob('*')):
            if p.is_file():f.write(p,arcname=rid+'/'+str(p.relative_to(root)).replace('\\','/'))
    Path(str(archive)+'.sha256').write_text(f'{hashfile(archive)}  {archive.name}\n',encoding='ascii')
    print('ARCHIVE:',archive)
    print('SCIENTIFIC:',assessment['linear_spectral_status'])
    return 0


def create_pdf(root,rows,assess):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    styles=getSampleStyleSheet(); story=[]
    def add(s,kind='BodyText'):
        story.append(Paragraph(s,styles[kind]));story.append(Spacer(1,10))
    add('A075 v0.2.13 - Independent Quadrature &amp; Core Qualification','Title')
    add('Ruban T(2,3) | A007 exact seed 77/500 | Development research, 30 October 2026')
    add('Scientific question','Heading2')
    add('Is the v0.2.12 Newton-Krylov candidate a quadrature-independent, spatially converged relative equilibrium of the regularized filament model? Is it qualified as the base for a gauge-correct linear stability spectrum?')
    add('Methods','Heading2')
    add('Same frozen candidate shape, no silent reoptimization. The regularized nonlocal velocity is independently integrated by periodic trapezoidal quadrature and composite 4/6-point Gauss-Legendre quadrature at off-grid Fourier-interpolated nodes. Constant delta=0.05 spatial screen is separated from changing-delta model sensitivity; Lambda is kept fixed when delta changes.')
    table=[['N','Trap epsilon','GL6 epsilon','Cross field RMS','Edge/delta']]
    for r in rows: table.append([str(r['N']),f'{r["epsilon_trapezoid"]:.5g}',f'{r["epsilon_gauss6"]:.5g}',f'{r["quad_trap_gauss6_normal_rms"]:.5g}',f'{r["max_segment_over_delta"]:.4f}'])
    t=Table(table,repeatRows=1,colWidths=[55,105,105,132,92]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DFE8F4')),('GRID',(0,0),(-1,-1),.35,colors.grey),('FONTSIZE',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),7)]));story.append(t);story.append(Spacer(1,12))
    add('Independent gates','Heading2')
    for k,v in assess['gates'].items(): add(f'{k}: {"PASS" if v else "NOT PASSED"}')
    add('Spectral decision','Heading2')
    add('Status: '+assess['linear_spectral_status']+'. No unqualified spectrum is presented as physical stability. Even a full finite-N spectrum does not prove continuous spectral stability. A full 3D Euler finite-core simulation is a separate model.')
    add('References','Heading2')
    add('Ruban, Long-lived quantum vortex knots, JETP Letters 107 (2018), DOI 10.1134/S0021364018050120. Internal pinned source: A007 T(2,3) seed and A075-v0.2.9 Eq.(9), A075-v0.2.12 normal-gauge Newton-Krylov candidate.')
    SimpleDocTemplate(str(root/'A075-v0.2.13_FALSIFIER_REPORT.pdf'),pagesize=(595,842),leftMargin=40,rightMargin=40,topMargin=38,bottomMargin=38).build(story)

if __name__=='__main__':sys.exit(main())
