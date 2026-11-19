"""Run-scoped v0.3.13 projected-vorticity field-line diagnostic PDF.

Preserves full scientific protocol and uses the embedded Framework 1.1.2
report compiler, with explicitly degraded ReportLab fallback if unavailable.
"""
from __future__ import annotations
import hashlib,html,json,shutil
from pathlib import Path

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def format_value(x):return 'NOT_MEASURED' if x is None else f'{x:.10g}' if isinstance(x,float) else str(x)

def results_tex(module, cfg, res, prov):
    esc=module.latex_escape
    br=module.latex_breakable
    lines=[r'\subsection*{WG13: actual projected-vorticity field-line diagnostics (t=0)}',
           r'\textbf{RESEARCH DIAGNOSTIC ONLY; NOT SCIENTIFICALLY CERTIFIED.} '
           r'The measured finite-pass rotation numbers are not integer topological invariants. '
           r'No GPU Euler time integration was run by this standalone gate.',
           r'\begin{longtable}{p{0.38\linewidth}p{0.52\linewidth}}',r'\toprule',
           r'Field & Value \\',r'\midrule']
    values=[('Gate status',res.get('status')),('Model time','t = 0, initial field'),
            ('Grid N',cfg['N']),('Physical core radius',cfg['core']),('Box length',cfg['box']),
            ('Geometric chirality',cfg['chirality']),('Number of passes',cfg['passes']),
            ('Interpolant order',cfg['interp_order']),('Seed angles',cfg['seed_angles']),
            ('Seed radius fractions',cfg['seed_radius_fractions']),
            ('Backend','host NumPy/SciPy diagnostics (no GPU execution)'),
            ('Framework native worker','NOT EXECUTED'),('Scientific status','UNRESOLVED'),
            ('Evidence receipt hash',res.get('evidence_sha256','UNAVAILABLE'))]
    for a,b in values:lines.append(esc(a)+' & '+br(format_value(b))+r' \\')
    lines+= [r'\bottomrule',r'\end{longtable}',
        r'\subsubsection*{Measured rotation of projected vorticity field lines}',
        r'\begin{longtable}{r r r r r}',r'\toprule',
        r'$n$ & $\nu_n$ & $\nu_n-\nu_0$ & $\nu_n-\nu_0-n$ & Seeds \\',r'\midrule']
    for f in res.get('fields',[]):
        parts=[str(f['n']),format_value(f['rotation_median']),
          format_value(f.get('relative_to_n0')),format_value(f.get('deviation_from_input_n')),
          f"{f['successful_seeds']}/{f['total_seeds']}"]
        lines.append(' & '.join(esc(v) for v in parts)+r' \\')
    if not res.get('fields'):lines.append(r'\multicolumn{5}{l}{NO MEASURED FIELDLINES} \\')
    lines +=[r'\bottomrule',r'\end{longtable}',
        r'The reported $\nu_n$ is the normal-frame angular rotation per reference '
        r'centerline traversal. The quantity $\nu_n-\nu_0$ subtracts geometric baseline '
        r'rotation using the same periodic frame. The values may be non-integers; '
        r'successful tracing alone does not establish a closed vortex line, '
        r'field-line isotopy, material-tube invariance, or integer twist.',
        r'\textbf{Outstanding qualification:} spatial convergence, interpolation-order '
        r'and arclength-step refinement, seed/radius sensitivity, multiple-pass rotation '
        r'convergence, and evolved $t>0$ fields on independent Euler backends. '
        r'Unresolved tracers are not silently excluded from physical certification.',
        r'\par\smallskip\noindent Evidence: \texttt{VORTICITY\_WINDING\_GATE.json}.']
    return '\n'.join(lines)+'\n'

def fallback_pdf(pdf,runname,cfg,res,reason):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    styles=getSampleStyleSheet();story=[]
    def P(s,style='BodyText'):
        return Paragraph(html.escape(str(s)),styles[style])
    story += [P('A080-v0.3.13 projected-vorticity winding diagnostic','Title'),
        P('DEGRADED REPORTLAB PDF - NOT FULL SCIENTIFIC LATEX PROTOCOL','Heading2'),
        P('SCIENTIFIC STATUS: UNRESOLVED. Standalone CPU fieldline tracing; not GPU Euler execution.'),
        P('Framework TeX renderer error: '+reason[:800]),P('Measured run','Heading2')]
    for k,v in cfg.items():story.append(P(f'{k}: {v}'))
    story.append(P('Initial projected vorticity, finite-pass normal-frame rotation','Heading2'))
    data=[[P(s) for s in ('n','rotation / circuit','relative to n=0','success / total')]]
    for f in res.get('fields',[]):data.append([P(f['n']),P(format_value(f['rotation_median'])),P(format_value(f['relative_to_n0'])),P(f"{f['successful_seeds']}/{f['total_seeds']}")])
    if len(data)==1:data.append([P('NOT MEASURED')]*4)
    tab=Table(data,colWidths=[35,155,155,93],repeatRows=1)
    tab.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.3,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.lightgrey)]));story.append(tab)
    story.extend([Spacer(1,10),P('A finite-pass noninteger rotation number is not a fieldline knot invariant. Refine N, seed positions, interpolation, time step, and evolved fields before qualification.')])
    SimpleDocTemplate(str(pdf),pagesize=A4,leftMargin=40,rightMargin=40,topMargin=43,bottomMargin=42,title=runname).build(story)

def publish_winding_report(root:Path,out:Path,version:str,runname:str,prov:dict,res:dict):
    root=Path(root).resolve();out=Path(out).resolve();parent=out.parent
    from precision_report import _framework_report_module
    module=_framework_report_module(root)
    src=root/'report/FALSIFIER_REPORT.tex'
    report=out/'report';report.mkdir(exist_ok=False)
    shutil.copyfile(src,report/'FALSIFIER_REPORT.tex')
    module.write_auto_science_tex(root,report/'AUTO_SCIENCE_CONTRACT.tex')
    cfg=json.loads((out/'CAMPAIGN_CONFIG.json').read_text('utf-8'))
    (report/'AUTO_RESULTS.tex').write_text(results_tex(module,cfg,res,prov),'utf-8')
    pdf=parent/(runname+'-outputs_DIAGNOSTIC_FALSIFIER_REPORT.pdf')
    if pdf.exists():raise FileExistsError(pdf)
    status='FULL_FRAMEWORK_LATEX_DIAGNOSTIC';detail=None
    try:
        compiled=module.compile_report_pdf(report/'FALSIFIER_REPORT.tex',pdf,strict=True)
        if not compiled.get('success'):raise RuntimeError('FAILED_FRAMEWORK_TEX_RENDER')
        renderer=str(compiled.get('engine'))
    except Exception as exc:
        if pdf.is_file():raise RuntimeError('PDF partial output, cannot replace') from exc
        detail=f'{type(exc).__name__}: {exc}'
        status='DEGRADED_REPORTLAB_DIAGNOSTIC'
        fallback_pdf(pdf,runname,cfg,res,detail)
        renderer='reportlab'
    if not pdf.is_file() or pdf.stat().st_size<2000 or not pdf.read_bytes().startswith(b'%PDF-'):
        raise RuntimeError('INVALID_PDF_STRUCTURE')
    shutil.copyfile(pdf,out/'REPORT.pdf')
    receipt={'schema':'A080-FIELDLINE-REPORT-PUBLICATION-1','status':status,
       'sidecar':pdf.name,'renderer':renderer,'renderer_error':detail,
       'report_pdf_sha256':sha(pdf),'auto_results_tex_sha256':sha(report/'AUTO_RESULTS.tex'),
       'protocol_source_sha256':sha(src),'science_qualified':False,
       'framework_native_worker_attested':False}
    (out/'REPORT_PUBLICATION.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n','utf-8')
    return receipt
