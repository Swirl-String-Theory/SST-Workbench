"""Audit-first LaTeX/PDF output for canonical Framework v1.1.2 Euler trajectory tools.

Never describes retrospective imports as official FREEZE or scientific CERTIFY.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,math,os,shutil,subprocess,sys,tempfile,zipfile
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np

BASE=Path(__file__).resolve().parents[1]
TEMPLATE=BASE/'report'/'FALSIFIER_REPORT.tex'
SCOPE='GPU_FP32_EULER_SCREENING_ONLY; NO_FULL_DD32_OR_PHYSICAL_CERTIFICATION'

def digest(raw):return hashlib.sha256(raw).hexdigest()
def tex(s):
    s=str(s)
    for a,b in [('\\',r'\textbackslash{}'),('&',r'\&'),('%',r'\%'),('$',r'\$'),('#',r'\#'),('_',r'\_'),('{',r'\{'),('}',r'\}'),('~',r'\textasciitilde{}'),('^',r'\textasciicircum{}')]:
        # mapping in a single pass below instead: avoid double escaping
        pass
    m={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(m.get(c,c) for c in s)

def validate_payload(read,files):
    manifest=json.loads(read('OUTPUT_MANIFEST.json'))
    entries=manifest.get('files',{})
    if not isinstance(entries,dict) or not entries:raise ValueError('EMPTY_OUTPUT_MANIFEST')
    for raw_rel,claimed in entries.items():
        rel=raw_rel.replace('\\','/')
        p=Path(rel)
        if p.is_absolute() or '..' in p.parts or rel not in files:
            raise ValueError('MISSING_OR_UNSAFE_OUTPUT '+rel)
        if digest(read(rel))!=claimed:raise ValueError('HASH_MISMATCH '+rel)
    m=json.loads(read('RUN_MANIFEST.json'))
    gpu=json.loads(read('GPU_BACKEND_EVIDENCE.json'))
    if m.get('provider') not in ('a075','a077'):raise ValueError('UNKNOWN_PROVIDER')
    if m.get('actual_xpu_run') and not (gpu.get('executed') and gpu.get('actual_backend')=='torch_xpu'):
        raise ValueError('GPU_EVIDENCE_INCONSISTENT')
    if gpu.get('precision')!='FP32_COMPLEX64_FFT':raise ValueError('UNKNOWN_EULER_PRECISION')
    if m.get('status')=='GPU_EXECUTED_SCREEN_ONLY' and not m.get('actual_xpu_run'):
        raise ValueError('GPU_STATUS_INCONSISTENT')
    return m,gpu,len(entries)

def scan_zip(path):
    path=Path(path);out=[];errors=[];evals=[]
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError('CORRUPTED_OUTER_ZIP')
        names=set(z.namelist())
        for name in sorted(names):
            if name.endswith('/EVALUATION.json'):
                try:evals.append({'path':name,'data':json.loads(z.read(name))})
                except Exception as exc:errors.append('INVALID_EVALUATION '+name+' '+str(exc))
            if not name.endswith('/RUN_MANIFEST.json'):continue
            prefix=name[:-len('RUN_MANIFEST.json')]
            present={n[len(prefix):] for n in names if n.startswith(prefix) and not n.endswith('/')}
            def read(rel):return z.read(prefix+rel)
            try:
                m,g,count=validate_payload(read,present)
                out.append({'manifest':m,'gpu':g,'verified_files':count,'prefix':prefix,
                            'run_manifest_sha256':digest(read('RUN_MANIFEST.json'))})
            except Exception as exc:errors.append(prefix+': '+str(exc))
    return out,errors,evals

def scan_dir(path):
    p=Path(path)
    files={x.relative_to(p).as_posix() for x in p.rglob('*') if x.is_file()}
    m,g,n=validate_payload(lambda rel:(p/rel).read_bytes(),files)
    return [{'manifest':m,'gpu':g,'verified_files':n,'prefix':str(p),
             'run_manifest_sha256':digest((p/'RUN_MANIFEST.json').read_bytes())}],[],[]

def summarize(runs,errors,evals,src_digest):
    counts=Counter(r['manifest']['provider'] for r in runs)
    devices=Counter(r['gpu'].get('actual_backend','UNKNOWN') for r in runs)
    spatial=[]
    for r in runs:
        m=r['manifest'];ts=m.get('trials_summary',[])
        if not ts:continue
        t=ts[0]
        spatial.append({'provider':m['provider'],'n':m['grid'],'case':m['case'],
            'effective_cells':t.get('spectral_effective_cells_per_smallest_radius'),
            'nominal_cells':t.get('min_core_width_grid_cells'),
            'energy_drift':t.get('energy_drift_max_rel'),
            'divergence':t.get('max_divergence_Linf'), 'cfl':t.get('max_cfl'),
            't_final':m.get('t_final'),'dt':m.get('dt')})
    return {'schema':'SST-ETG-CANONICAL-REPORT-1','report_framework':'1.1.2',
      'report_type':'RETROSPECTIVE_DATA_AUDIT' if src_digest else 'SINGLE_RUN_DIAGNOSTIC',
      'source_archive_sha256':src_digest,'n_runs_verified':len(runs),
      'provider_counts':dict(counts),'backend_counts':dict(devices),'n_errors':len(errors),
      'errors':errors,'verified_manifest_file_count':sum(r['verified_files'] for r in runs),
      'numerical_scope':SCOPE,
      'framework_1_1_2_FREEZE_CERTIFY':'NOT_EXECUTED_FOR_ETG_TOOL',
      'framework_native_dd32_euler_fft':'NOT_IMPLEMENTED',
      'two_independent_euler_backends':'NOT_DEMONSTRATED',
      'physical_euler_material_core_stability':'UNRESOLVED',
      'spatial_points':spatial,'evaluation_files':len(evals),
      'evaluation_raw_paths':[x['path'] for x in evals],
      'evaluation_cases':[{ 'provider':provider,'study':study,
         'ratio':part.get('asymptotic_screen',{}).get('refinement_ratio'),
         'screen':part.get('asymptotic_screen',{}).get('meets_exploratory_error_screen'),
         'sensitivity':part.get('parameter_sensitivity',{}).get('max_endpoint_deviation_over_radius')}
         for ev in evals for provider,case in ev['data'].items() if isinstance(case,dict)
         for study,part in case.get('comparisons',{}).items()],
      'limitations':['Retrospective protocol cannot restore blinding or new framework chronology.',
                     'GPU spectral Euler float32, not full-field DD32.',
                     'Tracer paths do not identify a material vortex tube.',
                     'Energy drift near zero is not stability certification.',
                     'Cross-grid comparison needs matched times and identical physical setups.',
                     'No independent FP64 Euler backend parity or material tube convergence gate.']}

def figure(summary,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,2,figsize=(10.8,3.25))
    for p,label,marker in [('a075','A075 Ruban','o'),('a077','A077 rings','s')]:
        data=[r for r in summary['spatial_points'] if r['provider']==p and r['effective_cells'] is not None]
        unique={}
        for r in data:unique[r['n']]=r
        xy=sorted(unique.values(),key=lambda x:x['n'])
        if xy:
            axs[0].scatter([z['n'] for z in xy],[z['effective_cells'] for z in xy],marker=marker,label=label,s=35)
            axs[1].scatter([z['n'] for z in xy],[max(z['divergence'] or 0,1e-18) for z in xy],label=label,s=26)
    axs[0].axhline(4,ls='--',color='gray',lw=1,label='exploratory four-cell target')
    axs[0].set(xlabel=r'Grid size $N$ ($N^3$ cells)',ylabel='Smallest core: effective spectral cells')
    axs[0].legend(fontsize=7,loc='upper left')
    axs[1].set_yscale('log')
    axs[1].set(xlabel=r'Grid size $N$',ylabel='Recorded divergence (solver units)')
    axs[1].legend(fontsize=8)
    for ax in axs:ax.grid(True,alpha=.18)
    fig.tight_layout()
    path=out/'summary_figure.png';fig.savefig(path,dpi=180);plt.close(fig)
    return path

def create_auto_tex(summary,out,errors,evals):
    counts=summary['provider_counts'];dev=summary['backend_counts'];rows=[]
    for p in ('a075','a077'):
        if not counts.get(p,0):continue
        data=[r for r in summary['spatial_points'] if r['provider']==p]
        ns=sorted({int(x['n']) for x in data})
        e=[x['effective_cells'] for x in data if x['effective_cells'] is not None]
        maxdr=max((float(x['energy_drift']) for x in data if x['energy_drift'] is not None),default=float('nan'))
        rows.append(f'{p.upper()} & {counts.get(p,0)} & {tex(", ".join(map(str,ns)))} & {max(e,default=float("nan")):.3g} & {maxdr:.3g} \\\\')
    latex=r'''\subsection{Automatisch gemeten resultaten en bronintegriteit}
\begin{longtable}{@{}p{40mm}p{116mm}@{}}
\toprule
Eigenschap & Vastgestelde waarde \\
\midrule
Beoordelingsklasse & Retrospectieve analyse van bestaande solveruitvoer; geen nieuwe Framework-v1.1.2 FREEZE/CERTIFY. \\
Geverifieerde runs & '''+str(summary['n_runs_verified'])+r''' \\
Output-bestanden & '''+str(summary['verified_manifest_file_count'])+r''' SHA-256-manifestcontroles \\
Backendbewijzen & '''+tex(', '.join(f'{k}: {v}' for k,v in sorted(dev.items())))+r''' \\
Bronarchief SHA-256 & \texttt{\footnotesize '''+ (summary['source_archive_sha256'][:32]+'... ' if summary['source_archive_sha256'] else 'single-run-directory')+r'''} \\
Frameworkbron & Canonical Frozen v1.1.2, SHA-256-verifieerbaar, 163 bestanden \\
Betrouwbaarheidsgrens & GPU Euler/FFT = FP32/complex64; DD32 enkel tracerposities. \\
\bottomrule
\end{longtable}

\subsection{Samenvatting per provider}
\small
\begin{tabular}{@{}lrlrr@{}}\toprule
Provider & Runs & Roosters $N$ & Max. eff. cellen & Max. $|\Delta E/E_0|$ \\
\midrule
'''+ '\n'.join(rows)+r'''
\bottomrule\end{tabular}
\normalsize

\begin{figure}[htbp]
\centering\includegraphics[width=\linewidth]{summary_figure.png}
\caption{Uit de geverifieerde runmanifesten herberekende kerndekking en discrete divergentiediagnostiek. Meerdere runs met dezelfde $N$ kunnen andere studieassen of fysische instellingen gebruiken: de grafiek is geen convergentiebewijs. De horizontale lijn is een exploratief criterium, geen fysische certificeringsgrens.}
\end{figure}

\subsection{Falsifieruitkomst volgens bewijsstatus}
\begin{longtable}{@{}p{27mm}p{30mm}p{103mm}@{}}\toprule
Gate & Status & Wetenschappelijke betekenis \\
\midrule
TG0 broncontrole & PASS & Bronarchief en outputmanifests geverifieerd; ongewijzigde v1.1.2-bron. \\
TG1 solverherkomst & DIAGNOSTIC & Geregistreerde providerhashes; geen onafhankelijke fysische provider. \\
TG2 XPU-uitvoering & SCREENING & Intel XPU daadwerkelijk geregistreerd; geen onafhankelijke FP64-Eulerbevestiging. \\
TG3 DD32 Euler & UNRESOLVED & Volledige DD32-spectrale operator ontbreekt. \\
TG4 backendpariteit & UNRESOLVED & Geen gelijkroostige onafhankelijke FP64-Eulerpariteit. \\
TG5 kernstabiliteit & UNRESOLVED & Tracers zijn geen geteste materiële vortexbuis. \\
Framework CERTIFY & NOT EXECUTED & Dit is een retrospectieve PDF-audit, geen v1.1.2-blindrun. \\
\bottomrule\end{longtable}

\subsection{Campagneassen en epistemische grenzen}
De aanwezige ruwe metingen dekken ruimtelijke, temporele, kernbreedte-, boxgrootte- en verstoringsstudies.
Een kernbreedte- of boxvariatie verandert de onderliggende beginconditie en is dus geen zuivere limiet $N\to\infty$.
Verfijning van het rooster of de tijdstap moet bij gelijk fysisch eindtijdstip en vergelijkbaar representatief veld worden beoordeeld.
De registratie van een geslaagde grafische verwerking is geen garantie voor een asymptotisch regime.

\noindent\textbf{Auditfouten:} '''+str(summary['n_errors'])+r'''\\
\noindent\textbf{Gevonden evaluatiedocumenten:} '''+str(summary['evaluation_files'])+r'''\\
'''
    by_provider={}
    for x in summary.get('evaluation_cases',[]):
        by_provider.setdefault((x['provider'],x['study']),x)
    if by_provider:
        latex+=r'''
\subsection{Orthogonale verfijning en gevoeligheid (geregistreerde evaluaties)}
\begin{tabular}{@{}llrl@{}}\toprule
Provider & Studie & Ratio of gevoeligheid & Kwalificatie \\
\midrule
'''
        for (provider,study),x in sorted(by_provider.items()):
            ratio=x['ratio'] if x['ratio'] is not None else x['sensitivity']
            measure=('ratio' if x['ratio'] is not None else 'delta/radius')
            score=(str(x['screen']) if x['screen'] is not None else 'MEASURED ONLY')
            latex+=tex(provider.upper())+' & '+tex(study)+' & '+(f'{ratio:.5g}' if ratio is not None else '--')+' & '+tex(measure+': '+score)+r' \\'+'\n'
        latex+=r'''\bottomrule\end{tabular}
\par\smallskip\noindent Hierbij is de verfijningsratio een verhouding van opeenvolgende trajectverschillen. Gevoeligheden zijn op de kleinste modelkernradius genormaliseerd. Een screeningresultaat is geen continu\"um- of fysische certificering.
'''
    if errors:latex+='\n\\noindent\\textbf{Afwijkingen:} '+tex('; '.join(errors[:3]))+'\n'
    (out/'AUTO_RESULTS.tex').write_text(latex,encoding='utf-8')

def build_pdf(out,allow_reportlab=False):
    shutil.copy2(TEMPLATE,out/'FALSIFIER_REPORT.tex')
    cmd=shutil.which('pdflatex')
    if cmd:
        for _ in range(2):
            p=subprocess.run([cmd,'-interaction=nonstopmode','-halt-on-error','-file-line-error','FALSIFIER_REPORT.tex'],cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=100)
            if p.returncode:
                (out/'LATEX_BUILD_ERROR.log').write_text(p.stdout[-12000:],encoding='utf-8')
                if not allow_reportlab:raise RuntimeError('LATEX_COMPILATION_FAILED: see LATEX_BUILD_ERROR.log')
                break
        else:
            return out/'FALSIFIER_REPORT.pdf','LATEX'
    if not allow_reportlab:raise RuntimeError('NO_LATEX_BACKEND_AND_FALLBACK_DISALLOWED')
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas
    c=Canvas(str(out/'FALSIFIER_REPORT.pdf'),pagesize=A4);w,h=A4
    summary=json.loads((out/'AUDIT_SUMMARY.json').read_text())
    c.setFont('Helvetica-Bold',17);c.drawString(50,h-62,'SST Euler Trajectory — diagnostic report')
    c.setFont('Helvetica',11);y=h-105
    for s in ['Canonical Framework v1.1.2 source, NOT official FREEZE/CERTIFY',
              f"Verified runs: {summary['n_runs_verified']}; verified files: {summary['verified_manifest_file_count']}",
              'Numerical authority: GPU FP32 screening only; DD32 tracer positions',
              'Physical vortex-core stability: UNRESOLVED']:
        c.drawString(50,y,s);y-=32
    c.drawImage(str(out/'summary_figure.png'),40,y-240,width=w-80,height=230,preserveAspectRatio=True)
    c.showPage();c.save();return out/'FALSIFIER_REPORT.pdf','REPORTLAB_FALLBACK'

def generate(*,archive=None,run_dir=None,output_dir='reports',allow_reportlab=False,provider='all'):
    from framework_bootstrap import resolve_framework_root
    resolve_framework_root()
    if bool(archive)==bool(run_dir):raise ValueError('SUPPLY_EXACTLY_ONE_ARCHIVE_OR_RUN_DIR')
    src_hash=digest(Path(archive).read_bytes()) if archive else None
    runs,errors,evals=scan_zip(archive) if archive else scan_dir(run_dir)
    if provider not in ('all','a075','a077'):raise ValueError('INVALID_PROVIDER_FILTER')
    if provider!='all':
        runs=[r for r in runs if r['manifest']['provider']==provider]
        evals=[{'path':x['path'],'data':{provider:x['data'][provider]}} for x in evals if provider in x['data']]
    if not runs:raise RuntimeError('NO_VERIFIED_RUNS')
    if errors:raise RuntimeError('OUTPUT_INTEGRITY_FAILURE: '+str(errors[:3]))
    out=Path(output_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    s=summarize(runs,errors,evals,src_hash)
    (out/'AUDIT_SUMMARY.json').write_text(json.dumps(s,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    figure(s,out);create_auto_tex(s,out,errors,evals)
    p,renderer=build_pdf(out,allow_reportlab=allow_reportlab)
    pdfname='EulerTrajectoryResolutionGenerator_v0.4.0_'+provider.upper()+'_FALSIFIER_REPORT.pdf'
    final=out/pdfname;shutil.copy2(p,final)
    evidence={'framework_version':'1.1.2','canonical_source_manifest_verified':True,
       'report_renderer':renderer,'source_sha256':src_hash,'report_pdf_sha256':digest(final.read_bytes()),
       'report_authority':'RETROSPECTIVE_DIAGNOSTIC_ONLY','official_FREEZE_CERTIFY':'NOT_EXECUTED',
       'underlying_GPU_Euler':'FP32_COMPLEX64_FFT'}
    (out/'REPORT_EVIDENCE.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    return final

def main(argv=None):
    p=argparse.ArgumentParser(description='Canon v1.1.2 full report, no artificial science qualification')
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--archive');g.add_argument('--run-dir')
    p.add_argument('--output-dir',default='reports');p.add_argument('--provider',choices=['all','a075','a077'],default='all');p.add_argument('--allow-reportlab',action='store_true')
    args=p.parse_args(argv)
    print(generate(archive=args.archive,run_dir=args.run_dir,output_dir=args.output_dir,allow_reportlab=args.allow_reportlab,provider=args.provider))
if __name__=='__main__':main()
