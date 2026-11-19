"""B007 v0.2.4: topology -> geometric candidate -> independent convergence gates.

DEVELOPMENT, NOT a claim of Borromean isotopy or an Euler relative equilibrium.
The separate ATLAS and legacy G1-G4 modes remain untouched.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,sys,zipfile
from pathlib import Path
import numpy as np
from .geometry import ROOT,total_length
from .external_links import normalized_parts,get_registry,verify_source
from .geometry_refinement import refine_geometry
from .topology_borromean import pairwise_linking,clearance_nonadjacent
from .filaments import velocity,resample,fit,quotient_distance
from .vendor.build_ruban_family_v036 import pushforward_affine_shear

OUTNAME='Gate2_Ruban_Familywise_Coupled_Falsifier_v0.2.4-outputs'

def store_json(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False,sort_keys=True)+'\n',encoding='utf8')
def store_csv(p,rows):
    if not rows:return
    with p.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def initial_geometry(name,source,strength,promote):
    parts,metadata=normalized_parts(name,source)
    topo=pairwise_linking(parts)
    geom=refine_geometry(parts,strength,output_points=promote)
    certified=geom['audit']['control_polygon_isotopy']['status']=='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND'
    # No triple invariant: topology admission never certified Borromean.
    if topo['pairwise_integer_linking'] is not None and any(int(x)!=0 for x in topo['pairwise_integer_linking']):
        eligibility='EXCLUDED_NONZERO_PAIRWISE_LINKING'
    elif all(topo.get('all_components_unknot_via_zero_self_crossings',[])):
        eligibility='PAIRWISE_ZERO_AND_UNKNOTTED_COMPONENTS_MILNOR_PENDING'
    else:
        eligibility='COMPONENT_KNOT_TYPE_AND_MILNOR_UNRESOLVED'
    return parts,geom,{'family':name,'topological_eligibility':eligibility,'source':source,'source_sha256':verify_source(name)[source+'_sha256'],
        'source_point_counts':metadata['original_counts'],
        'topology':topo,'geometry_refinement':geom['audit'],
        'refined_control_polygon_isotopy': 'NUMERICALLY_QUALIFIED_CONSERVATIVE_BOUND' if certified else 'UNRESOLVED',
        'milnor_mu123':'UNRESOLVED','borromean_isotopy':'UNRESOLVED',
        'dynamical_admission':'REDUCED_FILAMENT_RESEARCH_TRACK_ONLY'}

def export_xyz(path,parts):
    path.write_text('\n\n'.join('\n'.join('%.16g %.16g %.16g'%tuple(row) for row in p) for p in parts)+'\n')


def initial_distortion(x,amplitude):
    return [pushforward_affine_shear(p,1.0,float(amplitude),float(amplitude)/2,1) for p in x]


def run_long(nominal,lambda_val,n,steps,final_time,gamma,amplitude,snapshot_count=8):
    """Same physical T, consistent material node labels, no remeshing during evolution."""
    sigma=math.exp(-lambda_val);T=float(final_time);dt=T/steps
    nominal=[resample(x,n) for x in nominal]
    perturbed=initial_distortion(nominal,amplitude)
    a=[x.copy() for x in nominal];b=[x.copy() for x in perturbed]
    start_a=[x.copy() for x in a];start_b=[x.copy() for x in b]
    d0=quotient_distance(a,b);l0a=total_length(a);l0b=total_length(b)
    if d0<1e-12:raise ValueError('too small material perturbation')
    measurements=[]
    snapshots=set(np.linspace(0,steps,min(snapshot_count+1,steps+1),dtype=int).tolist())
    for i in range(steps+1):
        if i in snapshots:
            va=velocity(a,sigma,gamma);vb=velocity(b,sigma,gamma)
            af=fit(a,va,'free','arclength')['relative_residual'];bf=fit(b,vb,'free','arclength')['relative_residual']
            m={'step':i,'time':T*i/steps,'shape_nominal':quotient_distance(start_a,a),
               'shape_perturbed':quotient_distance(start_b,b),
               'amplification':quotient_distance(a,b)/d0,
               'length_drift_nominal':(total_length(a)-l0a)/l0a,
               'length_drift_perturbed':(total_length(b)-l0b)/l0b,
               'rigid_residual_nominal':af,'rigid_residual_perturbed':bf}
            measurements.append(m)
        if i==steps:break
        v1a=velocity(a,sigma,gamma);v1b=velocity(b,sigma,gamma)
        pa=[x+dt*v for x,v in zip(a,v1a)];pb=[x+dt*v for x,v in zip(b,v1b)]
        v2a=velocity(pa,sigma,gamma);v2b=velocity(pb,sigma,gamma)
        a=[x+dt*.5*(u+v) for x,u,v in zip(a,v1a,v2a)]
        b=[x+dt*.5*(u+v) for x,u,v in zip(b,v1b,v2b)]
        if not all(np.isfinite(x).all() for x in a+b):raise FloatingPointError('nonfinite filament evolution')
    last=measurements[-1]
    return {'metrics':{
        'amplification_final':last['amplification'],
        'amplification_peak_sampled':max(x['amplification'] for x in measurements),
        'finite_time_log_growth_rate':math.log(max(last['amplification'],1e-30))/T,
        'nominal_shape_final':last['shape_nominal'],'perturbed_shape_final':last['shape_perturbed'],
        'relative_length_drift_nominal':last['length_drift_nominal'],
        'relative_length_drift_perturbed':last['length_drift_perturbed'],
        'rigid_residual_initial':measurements[0]['rigid_residual_nominal'],
        'rigid_residual_final':last['rigid_residual_nominal'],
        'max_edge_over_sigma':max(float(np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1).max()) for x in nominal)/sigma,
        'dt_over_sigma_sq':dt/(sigma*sigma)},'timeseries':measurements}

METRICS=('amplification_final','amplification_peak_sampled','nominal_shape_final',
         'relative_length_drift_nominal','rigid_residual_final')

def _metric_distance(a,b):
    return max(abs(a[k]-b[k])/max(abs(a[k]),abs(b[k]),1e-5) for k in METRICS)

def independent_gates(runs,points,steps,threshold):
    """Never confuse two-level agreement with certified asymptotic convergence."""
    runmap={(x['n'],x['steps']):x for x in runs}
    near=[runmap[(n,steps[-1])] for n in points]
    spatial=[_metric_distance(near[j-1],near[j]) for j in range(1,len(near))]
    times=[runmap[(points[-1],s)] for s in steps]
    temporal=[_metric_distance(times[j-1],times[j]) for j in range(1,len(times))]
    # Explicit separate screening gates; not formal asymptotic p-estimates.
    enough=len(points)>=3 and len(steps)>=3
    serr=spatial[-1] if spatial else None;terr=temporal[-1] if temporal else None
    declining=bool(len(spatial)>=2 and spatial[-1]<spatial[-2] and len(temporal)>=2 and temporal[-1]<temporal[-2])
    resolved=bool(near[-1]['max_edge_over_sigma']<=.5 and times[-1]['dt_over_sigma_sq']<=.2)
    screened=bool(enough and declining and resolved and serr<=threshold and terr<=threshold)
    return {'spatial_gates':{'relative_errors':spatial,'last_error':serr,
            'last_two_decreasing':len(spatial)>=2 and spatial[-1]<spatial[-2],
            'finest_max_edge_over_sigma':near[-1]['max_edge_over_sigma']},
         'temporal_gates':{'relative_errors':temporal,'last_error':terr,
            'last_two_decreasing':len(temporal)>=2 and temporal[-1]<temporal[-2],
            'finest_dt_over_sigma_sq':times[-1]['dt_over_sigma_sq']},
         'same_final_time_for_every_run':True,'three_levels_each':enough,
         'numerical_status':'SCREENING_CONSISTENT_NOT_CERTIFIED' if screened else 'UNRESOLVED_SPATIOTEMPORAL',
         'required_validation':'independent finite-core 3D Euler, longer T, perturbation ensembles, true convergence order'}


def build_report(path,summary,results):
    from html import escape
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
    from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
    from reportlab.lib import colors
    S=getSampleStyleSheet();S.add(ParagraphStyle(name='SmallB007',parent=S['BodyText'],fontSize=9,leading=13,spaceAfter=7))
    story=[]
    def para(s,style='SmallB007'):
        story.append(Paragraph(escape(str(s)),S[style]));story.append(Spacer(1,5))
    para('B007 v0.2.4 - Borromean Topology, Geometry and Dynamic Stability Qualification','Title')
    para('DEVELOPMENT | Mu123 unresolved | 3D Euler NOT RUN','Heading2')
    para('Claim tested: BALANCED could maintain more coherent relative motion and smaller perturbation growth than FLAT in the reduced, regularized filament model. A better rigid-motion fit does not establish stability.')
    para('Run ID: '+summary['run_id']+'; geometry source: '+summary['source']+'; circulation: '+summary['circulation_mode'])
    para('G0 - fixed source provenance','Heading2')
    para('Every imported source is checked against its original SHA-256. FLAT and BALANCED each contain only 38, 34 and 33 original vertices per component. Interpolating to thousands of points does not create independent source geometry.')
    para('G1 - topology and new control-geometry candidate','Heading2')
    para('Multiple signed-crossing projections give numerical pairwise linking numbers. A crossing-free projection of one component supports unknottedness. Neither result determines the Milnor triple invariant, so no classical Borromean identity is certified.')
    para('Source control vertices are optimized by a penalized curvature functional under a conservative, numerically checked polygonal isotopy bound. The separately exported smooth cubic samples are *model reconstructions* without independently certified topology.')
    data=[['Family','PL control change','Milnor mu123','G3']]
    for row in results:
        status='NUMERIC BOUND' if row['refined_control_polygon_isotopy']=='NUMERICALLY_QUALIFIED_CONSERVATIVE_BOUND' else 'UNRESOLVED'
        data.append([row['family'].replace('BORRO_',''),status,'UNRESOLVED','UNRESOLVED'])
    t=Table(data,colWidths=[110,126,108,117],repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),
      ('GRID',(0,0),(-1,-1),.35,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP'),
      ('LEFTPADDING',(0,0),(-1,-1),6),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.whitesmoke,colors.white])]))
    story.append(t);story.append(Spacer(1,15))
    para('G2 - material filament evolution','Heading2')
    para('All three components induce each other through midpoint Biot-Savart, regularized by sigma/R0=exp(-Lambda), with second-order Heun stepping. A shared volume-preserving shear creates the independently evolved perturbed seed. Quantities are dimensionless in this model; the solver is NOT the full 3D finite-core Euler system.')
    para('G3 - separate spatial / temporal comparisons','Heading2')
    para('At the largest number of steps, compare three spatial resolutions. At the largest number of vertices, compare three timestep resolutions. All nine combinations use the SAME physical final time. Check amplitude, sampled peak, shape drift, length drift and final free rigid-motion residual.')
    story.append(PageBreak())
    para('Result details - independent convergence diagnostics','Heading1')
    for row in results:
        para(row['family'],'Heading2')
        d=row['dynamics'];para('Original vertices: '+str(row['source_point_counts'])+'; pairwise linking: '+str(row['topology'].get('pairwise_integer_linking'))+'; triple mu123: UNRESOLVED.')
        para('Geometry: '+row['refined_control_polygon_isotopy']+'. Requested smoothing parameter: '+str(row['geometry_refinement']['requested_strength'])+'; applied: '+str(row['geometry_refinement']['applied_strength'])+'.')
        para('G3 - last spatial relative discrepancy: '+str(round(d['spatial_gates']['last_error'],8) if d['spatial_gates']['last_error'] is not None else 'n/a')+'; last temporal: '+str(round(d['temporal_gates']['last_error'],8) if d['temporal_gates']['last_error'] is not None else 'n/a')+'. Status: '+d['numerical_status']+'.')
        para('Max segment/sigma (finest spatial): '+str(round(d['spatial_gates']['finest_max_edge_over_sigma'],5))+'. Finest dt/sigma^2: '+str(round(d['temporal_gates']['finest_dt_over_sigma_sq'],5))+'.')
    para('Hard limitations / falsifiers','Heading2')
    para('No independent Milnor triple invariant; no complete source-isotopy proof for smooth reconstructions; no finite-core material topology check. No long-time spectral or nonlinear growth proof. The code does not establish any Euler relative equilibrium. G4 was NOT RUN.')
    para('Stopping rules: reject apparent winners if either spatial or temporal discrepancies fail, any finite-core reach is unqualified, or material knot topology changes. More than three levels may be required to establish convergence order.')
    para('References','Heading2')
    para('J. Milnor (1954), Link Groups, Ann. Math. 59, 177-195, doi:10.2307/1969685.')
    para('B. Mellor and P. Melvin (2003), A Geometric Interpretation of Milnors Triple Invariants, Algebr. Geom. Topol. 3, 557-568, doi:10.2140/agt.2003.3.557.')
    para('D. DeTurck et al. (2013), Generalized Gauss maps and integrals for three-component links, J. Math. Phys. 54, 013515, doi:10.1063/1.4774172.')
    SimpleDocTemplate(str(path),pagesize=(595,842),rightMargin=49,leftMargin=49,topMargin=42,bottomMargin=42).build(story)

def parser():
    p=argparse.ArgumentParser(prog='run_all.cmd BORRO',description='Topological, geometric, and independent convergence qualification')
    p.add_argument('--family',default='BORRO_BALANCED,BORRO_FLAT',help='Comma-separated imported families')
    p.add_argument('--source',choices=['original','reference'],default='original')
    p.add_argument('--geometry',choices=['raw','refined','both'],default='both')
    p.add_argument('--smooth-strength',type=float,default=.01)
    p.add_argument('--promote-points',type=int,default=512)
    p.add_argument('--lambda-values',default='3.4')
    p.add_argument('--spatial-points',default='64,96,128')
    p.add_argument('--time-steps',default='4,8,16')
    p.add_argument('--final-time',type=float,default=.003)
    p.add_argument('--circulation-mode',choices=['total','per-component'],default='per-component')
    p.add_argument('--perturb-amplitude',type=float,default=.01)
    p.add_argument('--relative-tolerance',type=float,default=.02)
    p.add_argument('--run-id',default='BORRO_QUALIFICATION_001')
    p.add_argument('--dry-run',action='store_true')
    return p


def main(argv=None):
    args=parser().parse_args(argv)
    names=args.family.split(',');reg=get_registry()
    if not names or any(n not in reg for n in names):raise ValueError('Unknown imported family: '+repr(names))
    for n in names:
        if args.source=='reference' and not reg[n].get('reference'):raise ValueError(n+' has no independent N1024 reference source')
    points=[int(x) for x in args.spatial_points.split(',')];steps=[int(x) for x in args.time_steps.split(',')]
    lam=[float(x) for x in args.lambda_values.split(',')]
    if len(points)<3 or len(steps)<3 or not all(x>0 for x in steps+points) or len(set(points))!=len(points) or len(set(steps))!=len(steps) or points!=sorted(points) or steps!=sorted(steps):raise ValueError('Require 3 strictly increasing spatial and temporal resolutions')
    if args.final_time<=0 or args.perturb_amplitude<=0 or args.smooth_strength<0:raise ValueError('Nonpositive time/perturbation or negative smoothing')
    if args.promote_points<16 or args.promote_points>65536:raise ValueError('Invalid geometry export resolution')
    if any(x<0 for x in lam):raise ValueError('Regularization Lambda must be >=0')
    cases=len(names)*len(lam)*(2 if args.geometry=='both' else 1)*len(points)*len(steps)
    if args.dry_run:
        print('BORRO PLAN: families',names,'cases',cases,'N',points,'steps',steps,'T',args.final_time,'Lambda',lam)
        print('No full-field Euler calculations; Milnor mu123 remains UNRESOLVED')
        return 0
    if '/' in args.run_id or '\\' in args.run_id or args.run_id in ('.','..'):raise ValueError('Unsafe run_id')
    out=ROOT/(OUTNAME+'/runs')/args.run_id
    out.mkdir(parents=True,exist_ok=False)
    (out/'INCOMPLETE_DO_NOT_PROMOTE.txt').write_text('INCOMPLETE\n')
    (out/'promoted_seeds').mkdir()
    results=[];full_rows=[];time_rows=[];gate_rows=[]
    try:
        for name in names:
            original,geo,audit=initial_geometry(name,args.source,args.smooth_strength,args.promote_points)
            topo=audit['topology'];print('G1',name,'pairwise',topo['pairwise_integer_linking'],'Milnor',topo['milnor_mu123'],flush=True)
            control=geo['controls']
            can_refine=(audit['refined_control_polygon_isotopy']=='NUMERICALLY_QUALIFIED_CONSERVATIVE_BOUND'
                        and geo['audit']['max_source_control_displacement']>1e-12)
            candidates={'raw':original}
            if args.geometry in ('refined','both'):
                if not can_refine and args.geometry=='refined':
                    raise ValueError(name+': refused non-certified or unchanged geometric refinement; use --geometry raw')
                if can_refine:candidates['refined']=control
                else:audit['refinement_refusal']='REFINEMENT_BLOCKED_SOURCE_CLEARANCE_UNVERIFIED'
            if args.geometry=='refined':candidates={'refined':control}
            if args.geometry=='raw':candidates={'raw':original}
            for typ,parts in candidates.items():
                export_xyz(out/'promoted_seeds'/f'{name}_{typ}_CONTROL_POLYGON.xyz',parts)
                export_xyz(out/'promoted_seeds'/f'{name}_{typ}_MODELED_CUBIC_N{args.promote_points}.xyz',
                    geo['smooth_candidate'] if typ=='refined' else __import__('src.geometry_refinement',fromlist=['periodic_cubic']).periodic_cubic(parts,args.promote_points))
                for l in lam:
                    combos=[]
                    gam=[1/len(parts)]*len(parts) if args.circulation_mode=='total' else [1.]*len(parts)
                    for n in points:
                        for st in steps:
                            res=run_long(parts,l,n,st,args.final_time,gam,args.perturb_amplitude)
                            row={'family':name,'geometry':typ,'Lambda':l,'n':n,'steps':st,'dt':args.final_time/st,'source':args.source,**res['metrics']}
                            full_rows.append(row);combos.append(row)
                            for measurement in res['timeseries']:
                                time_rows.append({'family':name,'geometry':typ,'Lambda':l,'n':n,'steps':st,**measurement})
                    gates=independent_gates(combos,points,steps,args.relative_tolerance)
                    gate_rows.append({'family':name,'geometry':typ,'Lambda':l,**gates})
                    if typ=='refined':audit['dynamics']=gates
                    print('G2/G3',name,typ,'lambda',l,gates['numerical_status'],flush=True)
            if not audit.get('dynamics'):audit['dynamics']=gate_rows[-1]
            results.append(audit)
        source_files=['src/pipeline.py','src/filaments.py','src/geometry.py','src/external_links.py',
          'src/topology_borromean.py','src/geometry_refinement.py',
          'src/borromean_qualification.py','configs/external_borromean_registry.json']
        source_hashes={f:digest(ROOT/f) for f in source_files}
        summary={'source_file_sha256':source_hashes,'version':'v0.2.4','mode':'BORRO','run_id':args.run_id,'family':names,'source':args.source,
            'geometry':args.geometry,'circulation_mode':args.circulation_mode,
            'spatial_points':points,'time_steps':steps,'final_time':args.final_time,
            'lambda_values':lam,'nominal_perturbed_runs':cases,
            'command_arguments':vars(args),'gates':{
             'G1_topology':'NUMERICALLY_CONSISTENT_PAIRWISE_MILNOR_UNRESOLVED',
             'G1_geometry':'CANDIDATE_OPTIMIZATION_AND_PL_ISOTOPY_GATE',
             'G2_dynamics':'EXECUTED_REDUCED_FILAMENT_NOT_FULL_EULER',
             'G3_spatiotemporal':'ALL_UNRESOLVED_UNLESS_EXPLICIT_SCREENING_CONSISTENT',
             'G4_euler':'NOT_RUN'},'scientific_status':'UNRESOLVED_NO_CERTIFIED_BORROMEAN_STABILITY'}
        store_json(out/'RUN_CONFIG.json',summary)
        store_json(out/'G1_TOPOLOGY_GEOMETRY_QUALIFICATION.json',results)
        store_json(out/'G1_MILNOR_CERTIFICATION_REQUEST.json',{
           'schema':'B007_MILNOR_PROOF_OBLIGATIONS_v0.2.4',
           'status':'AWAITING_INDEPENDENT_TOPOLOGY_SOLVER',
           'method_options':['exact planar link diagram + verified Milnor longitude/Magnus expansion',
                             'validated three Seifert surfaces and signed triple intersections',
                             'validated generalized Gauss-map integral with certified errors'],
           'requirement':'For strict Borromean identity: all components unknotted; each two-component sublink is unlink; integer Milnor mu123=+/-1; certified ambient isotopy/source provenance.',
           'sources':[{'family':r['family'],'source_sha256':r['source_sha256'],
                       'pairwise_linking':r['topology'].get('pairwise_integer_linking'),
                       'eligibility':r['topological_eligibility'],
                       'milnor_mu123':'UNRESOLVED'} for r in results],
           'note':'Never infer mu123=1 or Borromean status from pairwise linking alone. A claimed 5_2/6_1 component is not an unknotted ring.'})
        store_json(out/'G3_INDEPENDENT_GATES.json',gate_rows)
        store_json(out/'G0_G4_ASSESSMENT.json',summary['gates'])
        store_csv(out/'G2_PAIRED_DYNAMICS.csv',full_rows)
        store_csv(out/'G2_TIME_SERIES.csv',time_rows)
        md=['# B007 v0.2.4 - Borromean Topology, Geometry and Dynamic Stability Qualification',
            '**Status: UNRESOLVED_NO_CERTIFIED_BORROMEAN_STABILITY**',
            'G1 numerically consistent pairwise polygonal linking but no Milnor mu123; source control optimization can certify only preservation of original PL topology, not its identity.',
            'G2 reduced regularized midpoint Biot-Savart with Heun integration; not 3D Euler. G3 three space levels and three time levels independently at fixed final time; no physical certification.',
            'G4 NOT RUN. The output is a controlled falsifier, not a positive stability result.','',
            '## Families']
        for r in results:md.append(f"- {r['family']}: pairwise={r['topology']['pairwise_integer_linking']}; Milnor=UNRESOLVED; source N={r['source_point_counts']}; PL-isotopy={r['refined_control_polygon_isotopy']}.")
        md+=['','## Gates','']
        for r in gate_rows:md.append(f"- {r['family']} {r['geometry']} lambda={r['Lambda']}: {r['numerical_status']}; spatial={r['spatial_gates']['last_error']}; temporal={r['temporal_gates']['last_error']}.")
        (out/'FALSIFIER_REPORT.md').write_text('\n'.join(md)+'\n')
        build_report(out/'FALSIFIER_REPORT.pdf',summary,results)
        (out/'INCOMPLETE_DO_NOT_PROMOTE.txt').unlink()
        # Full-file sha verification for every output except manifest itself.
        manifest={p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob('*')) if p.is_file()}
        store_json(out/'MANIFEST_SHA256.json',manifest)
        z=out.parent/(out.name+'_outputs.zip')
        with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as a:
            for p in sorted(out.rglob('*')):
                if p.is_file():a.write(p,out.name+'/'+p.relative_to(out).as_posix())
        with zipfile.ZipFile(z) as zf:assert zf.testzip() is None
        (out.parent/(out.name+'_outputs.zip.sha256')).write_text(digest(z)+'  '+z.name+'\n')
        print('Complete',out,'SHA256 verified, no scientific promotion')
        return 0
    except BaseException:
        print('Run unfinished, audit preserved at',out,file=sys.stderr)
        raise

if __name__=='__main__':raise SystemExit(main())
