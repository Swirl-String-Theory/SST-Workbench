"""Version-local runner with conservative scientific evidence gating."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import uuid
import zipfile
from .physics import (CANON,rankine_vtheta,gaussian_vtheta,gaussian_gamma_enclosed,
                       core_match,cascade_metrics,ring_orientation_control,force_orientation_metrics)
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1]
VERSION='v0.2.0'

def dump(path,obj):
    path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False,default=lambda x: x.item() if isinstance(x,np.generic) else x.tolist() if isinstance(x,np.ndarray) else str(x))+'\n',encoding='utf-8')

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1<<20),b''): h.update(block)
    return h.hexdigest()

def iso_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def new_output(name):
    timestamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=ROOT/'outputs'/f'{timestamp}_{name}_{uuid.uuid4().hex[:8]}'
    out.mkdir(parents=True,exist_ok=False)
    return out

def assert_read_only_files():
    # Never mutate canonical external project sources.
    return {'policy':'External Framework / Euler / Ruban sources are read-only', 'catalog_registration':'NOT_ATTEMPTED'}

def preflight():
    wb=pathlib.Path(os.environ.get('SST_WORKBENCH_ROOT',r'C:\workspace\projects\SST-Workbench'))
    fw=os.environ.get('SST_FRAMEWORK_ROOT','')
    eg=os.environ.get('SST_EULER_GENERATOR','')
    a075=os.environ.get('SST_A075_ROOT','')
    seed=os.environ.get('SST_RUBAN_SEED','')
    paths={'workbench':str(wb),'framework':fw,'euler_generator':eg,'a075':a075,'ruban_seed':seed}
    checks={k:{'path':v,'exists':bool(v) and pathlib.Path(v).exists()} for k,v in paths.items()}
    checks['framework']['version_label_expected']='v1.1.2'
    checks['euler_generator']['version_label_expected']='v0.4.0'
    checks['a075']['version_label_expected']='A075-v0.2.9 (or independently qualified newer seed)'
    for k in ['framework','euler_generator','a075']:
        # Directories need not be named exactly but reject wrong version labels.
        if checks[k]['exists']:
            expected='v1.1.2' if k=='framework' else ('v0.4.0' if k=='euler_generator' else 'v0.2.9')
            checks[k]['label_consistent']=expected.lower() in pathlib.Path(paths[k]).name.lower()
        else:checks[k]['label_consistent']=False
    if checks['ruban_seed']['exists'] and pathlib.Path(seed).is_file():
        checks['ruban_seed']['sha256']=sha(seed)
    checks['ruban_seed']['geometry_qualified']=False
    checks['framework']['source_hashes_certified']=False
    checks['euler_generator']['source_hashes_certified']=False
    ready=all(checks[x]['exists'] for x in ['workbench','framework','euler_generator','a075','ruban_seed']) and all(checks[x]['label_consistent'] for x in ['framework','euler_generator','a075'])
    return {'created_at_utc':iso_now(),'checks':checks,'status':'UNRESOLVED' if ready else 'BLOCKED',
            'warnings':['Path existence/version-name checks do not authenticate source hashes.',
                        'No external executable invoked. No framework FREEZE/CERTIFY claim.',
                        'Separate Python/C++ and Arc/CUDA Euler evolutions not exercised.']}

def core_control():
    a=0.154; gamma=2*np.pi
    r=np.sort(np.concatenate((np.linspace(0.02,a-0.001,150),np.linspace(a+0.001,0.55,230))))
    m1=core_match(r,rankine_vtheta(r,a,gamma),a)
    m2=core_match(r,gaussian_vtheta(r,a,gamma),a)
    # Perturb the outer half of a Rankine profile by an artificial velocity-sheet discontinuity.
    broken=rankine_vtheta(r,a,gamma)
    broken[r>a] += 1.0
    m3=core_match(r,broken,a)
    # Independent formula check: Gaussian circulation at r=a is (1-e^-1)Gamma, not Gamma.
    g_a=float(gaussian_gamma_enclosed(np.array([a]),a,gamma)[0])
    g_ratio=g_a/gamma
    return {'rankine':m1,'gaussian':m2,'discontinuous_negative_control':m3,
            'gaussian_gamma_fraction_at_a':g_ratio,
            'assertions':{'rankine_continuous':m1['epsilon_match']<1e-3,
                          'gaussian_continuous':m2['epsilon_match']<1e-3,
                          'discontinuity_detected':m3['epsilon_match']>0.05,
                          'gaussian_uses_enclosed_gamma':abs(g_ratio-(1-np.exp(-1)))<1e-12}}

def spectral_control(n=24):
    if n<8:raise ValueError('n>=8 required')
    L=2*np.pi
    xx=np.arange(n)*L/n
    # Constructive and intentionally non-Euler-changing control. True steady shear:
    # u=(sin y + 0.1 sin(4y),0,0), whose advection term vanishes.
    yy=np.broadcast_to(xx[None,:,None],(n,n,n))
    v=np.zeros((3,n,n,n,3),float)
    for t in range(3):v[t,...,0]=np.sin(yy)+0.1*np.sin(4*yy)
    m=cascade_metrics(v,L,cutoff_k=2.,density=1.)
    expected=(0.1**2)/(1+0.1**2)
    # Manufactured NOT-EULER negative control: deliberately transfer energy
    # from k=1 to k=4 while keeping total kinetic energy constant.
    u=np.zeros_like(v)
    for t,frac in enumerate((0.,0.25,0.75)):
        u[t,...,0]=np.sqrt(1-frac)*np.sin(yy)+np.sqrt(frac)*np.sin(4*yy)
    negative=cascade_metrics(u,L,cutoff_k=2.,density=1.)
    return {'metrics':m,'manufactured_non_euler_negative_cascade':negative,'expected_high_mode_fraction':expected,
            'assertions':{'parseval_fraction':max(abs(z-expected) for z in m['eta_uv'])<1e-12,
                          'energy_constant':m['max_relative_energy_drift']<1e-13,
                          'divergence_free':m['max_relative_divergence']<1e-13,
                          'manufactured_cascade_detected':negative['eta_uv'][-1]>0.70 and negative['eta_uv'][0]<1e-10,
                          'manufactured_cascade_energy_constant':negative['max_relative_energy_drift']<1e-12},
            'note':'This is a stationary analytic shear / FFT control, not a Ruban trefoil.'}

def orientation_control():
    r=ring_orientation_control(n_segments=48,rotations=24,distances=(4.,6.,8.,12.))
    for item in r['data']:
        # Keep complete orientation data in control output: deterministic seed.
        item['sample_variance_unresolved']=not item['mean_resolved']
    return r

def make_manifest(out):
    lines=[]
    for f in sorted(out.rglob('*')):
        if f.is_file() and f.name!='MANIFEST.sha256':
            lines.append(f'{sha(f)}  {f.relative_to(out).as_posix()}')
    (out/'MANIFEST.sha256').write_text('\n'.join(lines)+'\n',encoding='utf-8')

def package_output(out):
    make_manifest(out)
    archive=out.parent/(out.name+'_outputs.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for p in out.rglob('*'):
            if p.is_file():z.write(p,p.relative_to(out))
    (archive.with_suffix(archive.suffix+'.sha256')).write_text(f'{sha(archive)}  {archive.name}\n')
    return archive

def generate_pdf(result,out):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,Preformatted
    from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='SmallBodyNew',parent=styles['Normal'],fontSize=9,leading=13,spaceAfter=7))
    styles.add(ParagraphStyle(name='SubTitleNew',parent=styles['Normal'],fontSize=12,leading=16,spaceAfter=12,textColor=colors.HexColor('#3b5266')))
    story=[Paragraph('KELVIN THREE-GATE FALSIFIER',styles['Title']),
           Paragraph('SST / v0.2.0 / Development scientific report',styles['SubTitleNew']),
           Paragraph(f'Run timestamp (UTC): {result.get("created_at_utc", "-")}',styles['SmallBodyNew']),
           Paragraph('<b>Qualification ceiling: DEVELOPMENT ONLY - NOT SCIENTIFICALLY CERTIFIED</b>',styles['SmallBodyNew']),
           Spacer(1,8)]
    table=[['Gate','Diagnostic','Scientific status']]
    for g in ['K01','K02','K03']:
        x=result['gates'][g]
        table.append([g,x.get('diagnostic_status','-'),x.get('scientific_status','-')])
    t=Table(table,colWidths=[22*mm,81*mm,55*mm],repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#1d3041')),
                           ('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),0.3,colors.grey),
                           ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('VALIGN',(0,0),(-1,-1),'TOP'),
                           ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f2f5f6')])]))
    story.extend([t,Spacer(1,14)])
    content={
       'K01':('Internal cascade / energy coherence', 'eta_UV = E(|k|>k_star)/E(nonzero k). A fixed physical k_star is required across grids. A Fourier spectrum of the whole fluid is not yet a localized knot-mode spectrum.'),
       'K02':('Finite-core profile matching','epsilon_match = |v_t(in)-v_t(out)| / max(|v_t(in)|,|v_t(out)|). A Gaussian core has Gamma_enc(a) = Gamma(1-exp(-1)), not Gamma.'),
       'K03':('Far-field orientation universality','epsilon_orient = std(F_r)/|mean(F_r)| only if the mean is statistically resolved. A filament cross-energy gradient is merely a diagnostic proxy, NOT a physical force or gravitational law.')}
    for g,(title,description) in content.items():
        x=result['gates'][g]
        story.extend([Paragraph(f'{g} - {title}',styles['Heading2']),
                     Paragraph(description,styles['SmallBodyNew']),
                     Paragraph('Result: '+x['diagnostic_status']+'; scientific: '+x['scientific_status'],styles['SmallBodyNew']),
                     Paragraph(x.get('reason',''),styles['SmallBodyNew'])])
    story.extend([Paragraph('Sources and falsification boundary',styles['Heading2']),
                  Paragraph('Lord Kelvin (1884), Steps Towards a Kinetic Theory of Matter; P. G. Saffman (1992), Vortex Dynamics; V. P. Ruban (2018), Long-lived quantum vortex knots.',styles['SmallBodyNew']),
                  Paragraph('No experimental comparison, no matched-grid FP64 two-backend proof, no Euler relative equilibrium, no spectral knot stability, and no emergent gravitational monopole were established by this package. All numeric demonstrations are SOFTWARE CONTROLS.',styles['SmallBodyNew'])])
    dst=out/'Kelvin_Three_Gates_v0.2.0_FALSIFIER_REPORT.pdf'
    SimpleDocTemplate(str(dst),pagesize=A4,rightMargin=21*mm,leftMargin=21*mm,topMargin=20*mm,bottomMargin=20*mm).build(story)
    return dst

def control_run():
    out=new_output('CONTROLS')
    metrics={'K01':spectral_control(),'K02':core_control(),'K03':orientation_control()}
    checks=list(metrics['K01']['assertions'].values())+list(metrics['K02']['assertions'].values())
    if not all(checks):raise RuntimeError('A control assertion failed')
    result={'version':VERSION,'created_at_utc':iso_now(),'run_kind':'SOFTWARE_CONTROLS_ONLY',
            'overall_scientific_status':'NOT_EVALUATED',
            'canonical_scales':CANON,'gates':{k:{'diagnostic_status':'PASS_CONTROL_ONLY','scientific_status':'NOT_EVALUATED',
                   'reason':'Synthetic/analytic software control; no actual Ruban Euler data.'} for k in metrics},
            'backend_execution':{'python_numpy':'EXECUTED_CONTROL_ONLY','cpp':'NOT_EXECUTED',
                                 'intel_arc':'NOT_EXECUTED','nvidia_cuda':'NOT_EXECUTED'},
            'source_policy':assert_read_only_files()}
    dump(out/'RUN_SUMMARY.json',result);dump(out/'CONTROL_METRICS.json',metrics)
    generate_pdf(result,out)
    archive=package_output(out)
    print(f'CONTROLS PASS: {out}\nReport: {out/"Kelvin_Three_Gates_v0.2.0_FALSIFIER_REPORT.pdf"}\nZIP: {archive}')
    return 0

def read_profile(path):
    with open(path,newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    if not rows or not {'r','vtheta'}<=set(rows[0]):raise ValueError('K02 CSV requires r,vtheta')
    return np.array([float(z['r']) for z in rows]),np.array([float(z['vtheta']) for z in rows])

def read_forces(path):
    with open(path,newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    if not rows or not {'distance','orientation_id','force_radial'}<=set(rows[0]):
        raise ValueError('K03 CSV requires distance,orientation_id,force_radial')
    return rows

def evaluate_manifest(src):
    # A single production manifest can contain per-backend cases. The standalone
    # runner NEVER infers two physically independent backends from two filenames.
    data=json.loads(pathlib.Path(src).read_text(encoding='utf-8'))
    cases=data.get('cases',[])
    gates={k:{'diagnostic_status':'BLOCKED','scientific_status':'BLOCKED',
              'reason':'No input dataset for this gate','cases':[]} for k in ('K01','K02','K03')}
    for case in cases:
        gid=case['gate'];mode=case['backend'];path=pathlib.Path(case['file'])
        if gid not in gates or mode not in ('python','cpp','arc','cuda'):
            raise ValueError('gate/backend invalid')
        if not path.is_absolute():path=pathlib.Path(src).resolve().parent/path
        entry={'backend':mode,'file':str(path),'file_sha256':sha(path),
               'input_kind':case.get('input_kind','unknown'),'input_qualification':case.get('qualification','UNVERIFIED'),
               'status':'METRIC_COMPUTED'}
        if gid=='K01':
            with np.load(path,allow_pickle=False) as raw:
                for key in ('velocity','time','encounter_count','box_length','cutoff_k'):
                    if key not in raw:raise ValueError(f'K01 dataset missing {key}')
                vv=raw['velocity'];times=raw['time'];enc=raw['encounter_count']
                if len(times)!=len(enc) or len(times)!=len(vv) or np.any(np.diff(times)<=0):
                    raise ValueError('bad K01 timeline')
                mt=cascade_metrics(vv,float(raw['box_length']),float(raw['cutoff_k']),float(raw['density']) if 'density' in raw else 1.)
                mt['encounter_count']=enc.tolist();mt['time']=times.tolist();entry['metrics']=mt
        elif gid=='K02':
            r,v=read_profile(path)
            a=case.get('a_core')
            if a is None:raise ValueError('K02 needs pre-registered a_core')
            entry['metrics']=core_match(r,v,float(a))
        elif gid=='K03':
            entry['metrics']=force_orientation_metrics(read_forces(path))
            if case.get('input_kind')!='independent_physical_force':
                entry['status']='PROXY_ONLY'
        gates[gid]['cases'].append(entry)
        gates[gid]['diagnostic_status']='METRICS_COMPUTED'
        gates[gid]['scientific_status']='UNRESOLVED'
        gates[gid]['reason']='Additional independent backend, convergence and physics-provenance gates remain open.'
    # Metadata presence is diagnostic, NEVER attests real scientific execution.
    for gid,g in gates.items():
        b={c['backend'] for c in g['cases']}
        g['reference_present']=bool(b&{'python','cpp'})
        g['gpu_present']=bool(b&{'arc','cuda'})
        g['two_lanes_present']=g['reference_present'] and g['gpu_present']
        if g['cases'] and not g['two_lanes_present']:
            g['scientific_status']='BLOCKED'
            g['reason']='Exactly one reference lane and one actual Arc/CUDA scientific lane required.'
        if g['two_lanes_present']:
            g['reason']='Two input lanes present, but file labels alone cannot prove independent execution, convergence, model equivalence or Euler physics.'
        g['framework_freeze_certified']=False
    return {'version':VERSION,'run_kind':'USER_IMPORTED_DATA_DIAGNOSTIC',
            'created_at_utc':iso_now(),'input_manifest_sha256':sha(src),
            'overall_scientific_status':'UNRESOLVED' if all(g['two_lanes_present'] for g in gates.values()) else 'BLOCKED',
            'gates':gates,'source_policy':assert_read_only_files(),
            'note':'This build intentionally does not implement official canonical Framework FREEZE/FULL/CERTIFY; only a generated framework instance may certify.'}

def analyze(src):
    out=new_output('ANALYSIS')
    result=evaluate_manifest(src)
    dump(out/'RUN_SUMMARY.json',result)
    generate_pdf(result,out)
    archive=package_output(out)
    print(f'{result["overall_scientific_status"]}: {out}\nZIP: {archive}')
    return 0 if result['overall_scientific_status']=='UNRESOLVED' else 3

def main(argv=None):
    p=argparse.ArgumentParser(description='Kelvin three-gate falsifier development kit')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('controls');sub.add_parser('preflight');q=sub.add_parser('analyze');q.add_argument('--manifest',required=True)
    a=p.parse_args(argv)
    if a.command=='controls':return control_run()
    if a.command=='preflight':
        out=new_output('PREFLIGHT');obj=preflight();dump(out/'PREFLIGHT.json',obj)
        print(json.dumps(obj,indent=2));return 0 if obj['status']=='UNRESOLVED' else 3
    if a.command=='analyze':return analyze(a.manifest)
    return 2

if __name__=='__main__':sys.exit(main())
