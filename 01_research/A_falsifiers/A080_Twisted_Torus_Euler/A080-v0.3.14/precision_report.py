#!/usr/bin/env python3
"""Publish per-run A080 diagnostic PDF using the embedded Framework report compiler.

This is NOT the full Framework runner / native-worker evidence chain.  Do not
promote either a successful PDF rendering or a single device's execution to a
scientifically qualified multi-backend outcome.
"""
from __future__ import annotations
import hashlib,html,json,os,shutil,sys,traceback
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parent

def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def _load(path: Path) -> dict:
    if not path.is_file():return {}
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict):raise ValueError(f'expected JSON object: {path}')
    return data

def _dump(path: Path, value: dict) -> None:
    with path.open('x',encoding='utf-8') as fh:
        json.dump(value,fh,sort_keys=True,indent=2,ensure_ascii=True)
        fh.write('\n')

def _framework_report_module(root: Path):
    # Use the included canonical framework code, not an installation on PATH.
    runtime=root/'_sst_runtime'
    if str(runtime) not in sys.path:sys.path.insert(0,str(runtime))
    from sst_falsifier import report
    actual=Path(report.__file__).resolve()
    if runtime.resolve() not in actual.parents:
        raise RuntimeError(f'framework report module resolved outside embedded runtime: {actual}')
    return report

def _version_template(root:Path,run_version:str)->Path:
    if run_version==root.name.removeprefix('A080-'):
        return root/'report'/'FALSIFIER_REPORT.tex'
    if run_version=='v0.3.12':
        return root/'historical_report_templates'/'v0.3.12_FALSIFIER_REPORT.tex'
    if run_version=='v0.3.8':
        return root/'historical_report_templates'/'v0.3.8_FALSIFIER_REPORT.tex'
    if run_version=='v0.3.7':
        return root/'historical_report_templates'/'v0.3.7_FALSIFIER_REPORT.tex'
    raise ValueError('Unsupported report source version: '+str(run_version))

def _fmt(value:Any)->str:
    if value is None:return 'NOT_AVAILABLE'
    if isinstance(value,float):return format(value,'.13g')
    if isinstance(value,bool):return str(value).lower()
    return str(value)

def _auto_result_tex(root:Path,out:Path,run_version:str,report_mod) -> str:
    esc=report_mod.latex_escape
    br=report_mod.latex_breakable
    config=_load(out/'CAMPAIGN_CONFIG.json')
    provenance=_load(out/'PROVENANCE.json')
    execution=_load(out/'GPU_EXECUTION.json')
    failure=_load(out/'FAILURE.json')
    sign_gate=_load(out/'CHIRALITY_SIGN_GATE.json')
    winding_gate=_load(out/'VORTICITY_WINDING_GATE.json')
    snapshots=_load(out/'SNAPSHOT_MANIFEST.json')
    evolved=_load(out/'EVOLVED_VORTICITY_WINDING.json')
    result_status='EXECUTED_DIAGNOSTIC_ONLY' if (execution.get('executed') and not failure) else 'FAILED_OR_MISSING'
    sections=[r'% AUTO-GENERATED. Standalone research diagnostics; never native Framework worker attestation.',
       r'\subsection*{Actual research-lane evidence (not Framework-certified)}',
       r'\textbf{SCIENTIFIC STATUS: UNRESOLVED.} This PDF is a run-scoped research diagnostic. '
       r'A standalone research-lane GPU execution is not a Framework native SYCL/CUDA worker attestation, '
       r'nor a qualified multi-backend falsification or a physical knot-stability result.',
       r'\begin{longtable}{p{0.35\linewidth}p{0.56\linewidth}}',r'\toprule',r'Field & Exact run record \\',r'\midrule']
    rows=[('Original run version',run_version),('Presentation/reporter version',root.name),
        ('Execution status',result_status),('Device provider',provenance.get('provider','NOT_RECORDED')),
        ('Numerical precision',provenance.get('precision','NOT_RECORDED')),
        ('Hardware device',execution.get('device_name','not executed')),
        ('Backend identity',execution.get('actual_backend','NO_EXECUTED_BACKEND')),
        ('Framework native worker',False),('Framework 2/3 execution admission','NOT_EVALUATED'),
        ('Physical final time',config.get('t_end')),('Geometric chirality',config.get('chirality','original')),('Perturbation mode',config.get('perturbation_mode','k1')),('Grid N',config.get('N')),

        ('Box length',config.get('box')),('Core radius',config.get('core')),
        ('Core cells aN/L', (config.get('core',0)*config.get('N',0)/config.get('box',1)) if config.get('box') else None),
        ('dt max',config.get('dt_max')),('eps',config.get('epsilon')),('Samples',config.get('samples')),
        ('Twist cases',config.get('n_values')),
        ('Chirality sign gate',sign_gate.get('status','NOT_EXECUTED')),
        ('Vorticity field-line winding',winding_gate.get('status',sign_gate.get('physical_vorticity_line_winding',{}).get('status','NOT_MEASURED'))),
        ('WG14 GPU velocity snapshots',snapshots.get('status','NOT_EXECUTED')),
        ('WG14 evolved fieldline tracing',evolved.get('status','NOT_EXECUTED')),
        ('Config hash',execution.get('config_sha256','unavailable')),
        ('Execution evidence SHA-256',_sha(out/'GPU_EXECUTION.json') if (out/'GPU_EXECUTION.json').is_file() else 'unavailable'),
        ('Protocol source SHA-256',_sha(_version_template(root,run_version))),
        ('Report status','NOT SCIENTIFICALLY QUALIFIED')]
    for a,b in rows:
        sections.append(f'{esc(a)} & {br(_fmt(b))} '+r'\\')
    sections.extend([r'\bottomrule',r'\end{longtable}',
      r'\subsubsection*{Geometric chirality and twist sign diagnostic}',
      r'The original oriented trefoil has toroidal/poloidal winding $(+2,-3)$; the reflected,',
      r'reverse-traversed counterpart has $(-2,-3)$. Under the physical $z$-reflection,',
      r'$n$ in the original pairs with $-n$ in the mirror run; $\Delta\sigma$ itself is not negated.',
      r'The standalone host gate checks geometric winding, parity of projected base/pitch',
      r'velocity fields, and the mirrored divergence-free perturbation.',
      r'\textbf{This is not a physical vorticity field-line winding or topology certification.}',
      r'\subsubsection*{Twist-resolved measured results}',
        r'\begin{longtable}{p{0.10\linewidth}p{0.23\linewidth}p{0.23\linewidth}p{0.26\linewidth}}',
        r'\toprule',r'$n$ & $\sigma(n)$ & $\Delta\sigma(n)$ & Number of RK4 steps \\',r'\midrule'])
    results=execution.get('results',[])
    for case in results:
        row=[case.get('n'),(case.get('fit') or {}).get('sigma'),case.get('delta_sigma'),case.get('steps')]
        sections.append(' & '.join(esc(_fmt(x)) for x in row)+r' \\')
    if not results:sections.append(r'\multicolumn{4}{l}{NO COMPLETED SCIENTIFIC CASES} \\')
    sections.extend([r'\bottomrule',r'\end{longtable}',r'\subsubsection*{Numeric qualifications and conservation diagnostics}',
       r'\begin{longtable}{p{0.10\linewidth}p{0.14\linewidth}p{0.22\linewidth}p{0.42\linewidth}}',
       r'\toprule',r'$n$ & $a/\Delta x$ & Energy drift & Primary fit status \\',r'\midrule'])
    geometry=execution.get('geometry',{})
    for case in results:
        fit=case.get('fit') or {}
        status='ACTUAL SIX-POINT GRID' if fit.get('status')=='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID' else 'UNQUALIFIED / NOT FOUND'
        row=[case.get('n'),geometry.get('core_cells'),case.get('energy_drift_relative'),status]
        sections.append(' & '.join(esc(_fmt(x)) for x in row)+r' \\')
    if not results:sections.append(r'\multicolumn{4}{l}{NOT MEASURED} \\')
    sections.extend([r'\bottomrule',r'\end{longtable}',
       r'\subsubsection*{Outstanding science gates}',
       r'G2/G3/G4/G5/G6/G8: UNRESOLVED. G9: DEFERRED. No spatial/core/temporal '
       r'certification, topology preservation check, physical winding validation, or '
       r'blind-independent perturbation replication is demonstrated by this one GPU lane.',
       r'\par\smallskip\noindent The original numeric data are provided by '
       r'\texttt{GPU\_EXECUTION.json} and individual \texttt{cases/*.json} in the checksummed archive.'])
    if winding_gate:
        sections.extend([r'\subsubsection*{WG13: actual projected-vorticity finite-pass diagnostic (t=0)}',
           r'The optional CPU tracer follows $\omega=\nabla\times\mathbf u_{n,0}$ after Fourier projection, '
           r'not the raw imposed Gaussian pitch. This is not an evolved Euler vortex-line measurement, '
           r'a closed-knot certification, or a second independent GPU backend.',
           r'\begin{longtable}{r r r r}',r'\toprule',
           r'$n$ & Rotation per circuit & Relative to $n=0$ & Successful seeds \\',r'\midrule'])
        for f in winding_gate.get('fields',[]):
            sections.append(' & '.join(esc(_fmt(v)) for v in
                (f['n'],f.get('rotation_median'),f.get('relative_to_n0'),
                 str(f['successful_seeds'])+'/'+str(f['total_seeds'])))+r' \\')
        sections.extend([r'\bottomrule',r'\end{longtable}',
           r'\textbf{Integer field-line winding: UNRESOLVED.} Pending spatial, interpolation, '
           r'seed, pass-count, and evolved-time qualification.'])
    if snapshots:
        sections.extend([r'\subsubsection*{WG14: actual native Intel Euler velocity snapshots}',
          r'Exact device-integrated UNPERTURBED velocity states were inverse transformed',
          r'on Intel SYCL DD32 and copied to host binary64 storage. No CPU Euler',
          r'time evolution is counted. The external binary snapshots MUST be retained',
          r'alongside the report ZIP for reproducible physical-field auditing.',
          r'\begin{longtable}{r r r r}',r'\toprule',
          r'$n$ & Euler time & Step & Velocity SHA-256 prefix \\',r'\midrule'])
        for e in snapshots.get('entries',[]):
            sections.append(' & '.join(esc(_fmt(x)) for x in
                 (e['n'],e['time'],e['step'],e['sha256'][:16]))+r' \\')
        sections.extend([r'\bottomrule',r'\end{longtable}',
           r'The binary data are checksummed independently in \texttt{SNAPSHOT\_MANIFEST.json}.',
           r'This is not Framework-native worker attestation.'])
    if evolved:
        sections.extend([r'\subsubsection*{WG14: evolved-time projected-vorticity field-line diagnostics}',
           r'\textbf{SCIENTIFIC STATUS: UNRESOLVED.} The host tracer follows',
           r'$\nabla\times\mathbf u_n(\mathbf x,t)$ computed from genuine Euler-evolved',
           r'GPU velocity snapshots. The reference tube remains the STATIC initial analytic',
           r'trefoil and is not a reconstructed advected material vortex centreline.',
           r'\begin{longtable}{r r r r r}',r'\toprule',
           r'Time & $n$ & Rotation & Relative to $n=0$ & Seeds \\',r'\midrule'])
        for item in evolved.get('time_slices',[]):
            for e in item.get('fields',[]):
                sections.append(' & '.join(esc(_fmt(x)) for x in
                    (item['time'],e['n'],e.get('rotation_median'),e.get('relative_to_n0'),
                     str(e['successful_seeds'])+'/'+str(e['total_seeds'])))+r' \\')
        sections.extend([r'\bottomrule',r'\end{longtable}',
            r'No line closure, integer winding, or material-tube isotopy is certified.',
            r'Incomplete tracers remain UNRESOLVED.'])
    if failure:
        sections.extend([r'\subsubsection*{Execution failure}',
            r'\textbf{No scientific PASS.} '+esc(_fmt(failure.get('type')))+': '+br(_fmt(failure.get('error')))])
    return '\n'.join(sections)+'\n'

def _reportlab_fallback(root:Path,out:Path,dest:Path,run_version:str,*,reason:str)->None:
    try:
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
        from reportlab.lib.pagesizes import A4
    except ImportError as exc:
        raise RuntimeError('Neither usable LaTeX engine nor reportlab available for required PDF') from exc
    cfg=_load(out/'CAMPAIGN_CONFIG.json');exe=_load(out/'GPU_EXECUTION.json');fail=_load(out/'FAILURE.json');prov=_load(out/'PROVENANCE.json')
    styles=getSampleStyleSheet();styles.add(ParagraphStyle(name='ReportSubtle',parent=styles['BodyText'],fontSize=9,leading=13,spaceAfter=7))
    def P(s,style='ReportSubtle'):
        return Paragraph(html.escape(str(s)).replace('\n','<br/>'),styles[style])
    story=[P(f'A080 {run_version}: Research GPU diagnostic','Title'),P('DEGRADED PDF - NOT FULL FRAMEWORK SCIENTIFIC REPORT','Heading2'),
      P('The bundled scientific protocol .tex source is preserved in report/FALSIFIER_REPORT.tex. This report was generated with ReportLab because TeX rendering was unavailable or failed.'),
      P('SCIENTIFIC STATUS: UNRESOLVED_DIAGNOSTIC_ONLY. Framework native worker attestation: NOT EXECUTED; two-backend science admission: NOT ASSESSED.'),
      P('TeX renderer failure: '+reason[:1000]),P('Research question','Heading2'),
      P('For otherwise matched Ruban T(2,3) initial fields in incompressible, inviscid, unforced Euler flow, does a nonzero integer imposed twist reduce paired-perturbation growth relative to n=0?'),
      P('Model and units','Heading2'),
      P('Periodic 3D box, analytic finite Gaussian vorticity core, Fourier solenoidal projection, paired fourth-order Runge-Kutta Euler integration, primary growth slope from six actual observation times. R0=Gamma=1 are normalized units; sigma has normalized inverse-time units.'),
      P('GPU execution details','Heading2')]
    info=[('Run version',run_version),('Publisher version',root.name),('Provider',prov.get('provider','unavailable')),
         ('Precision',prov.get('precision','unavailable')),('Actual device',exe.get('device_name','not executed')),
         ('Geometric chirality',cfg.get('chirality','original')),('Perturbation mode',cfg.get('perturbation_mode','k1')),('Grid N',cfg.get('N')),('Box length',cfg.get('box')),('Core radius',cfg.get('core')),
         ('Core cells',exe.get('geometry',{}).get('core_cells')),('T_end',cfg.get('t_end')),
         ('dt_max',cfg.get('dt_max')),('Samples',cfg.get('samples'))]
    for k,v in info:story.append(P(f'{k}: {_fmt(v)}'))
    story.append(P('Twist-resolved diagnostic measurements','Heading2'))
    data=[[P(h) for h in ['n','sigma','delta sigma','steps']]]
    for case in exe.get('results',[]):
        data.append([P(_fmt(v)) for v in (case.get('n'),(case.get('fit') or {}).get('sigma'),case.get('delta_sigma'),case.get('steps'))])
    if len(data)==1:data.append([P('No completed cases'),P('-'),P('-'),P('-')])
    t=Table(data,colWidths=[46,148,148,76],repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([
      ('GRID',(0,0),(-1,-1),0.3,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E8EAF0')),
      ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6)]));story.append(t)
    story.extend([Spacer(1,14),P('Gates and falsifiability','Heading2'),
        P('G0/G1 of the full Framework run are not assessed here. G2-G8 remain UNRESOLVED; G9 DEFERRED. Negative delta sigma is not physical knot stability or measured conserved winding. Core resolution, core overlap, convergence, perturbation replication and independent seed evidence remain outstanding.'),
        P('Numerical provenance','Heading2'),P('GPU_EXECUTION.json SHA-256: '+(_sha(out/'GPU_EXECUTION.json') if (out/'GPU_EXECUTION.json').exists() else 'unavailable')),
        P('Original TeX protocol SHA-256: '+_sha(_version_template(root,run_version))),
        P('Full report source: report/FALSIFIER_REPORT.tex, plus report/AUTO_RESULTS.tex.'),
        P('References','Heading2'),P('Ruban (2018), Long-lived quantum vortex knots, JETP Letters 107, DOI 10.1134/S0021364018050120.'),
        P('Moffatt (1969), The degree of knottedness of tangled vortex lines, Journal of Fluid Mechanics 35, DOI 10.1017/S0022112069000991.')])
    if fail:story.append(P('Execution error: '+_fmt(fail.get('error'))))
    doc=SimpleDocTemplate(str(dest),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=44,
        title='A080 '+run_version+' GPU research diagnostic (degraded)')
    doc.build(story)

def publish_precision_report(root:Path,out:Path,*,run_version:str|None=None,historical_archive:str|None=None)->dict:
    """Create-once report; caller must package only after this returns.

    `run_version` is taken from trusted local provenance / old archive and used
    to select an exact version-matching protocol TeX.
    """
    root=Path(root).resolve();out=Path(out).resolve()
    if root != ROOT.resolve():raise ValueError('Report publisher must use its own source instance')
    if root in out.parents:raise ValueError('Run output cannot be inside release root')
    p=_load(out/'PROVENANCE.json')
    version=run_version or p.get('version')
    if not isinstance(version,str):raise ValueError('Missing original run version')
    original=_version_template(root,version)
    if not original.is_file():raise FileNotFoundError(original)
    report=out/'report';report.mkdir(exist_ok=False)
    # Do not mutate the original canonical protocol; render a run-local copy.
    shutil.copyfile(original,report/'FALSIFIER_REPORT.tex')
    module=_framework_report_module(root)
    module.write_auto_science_tex(root,report/'AUTO_SCIENCE_CONTRACT.tex')
    (report/'AUTO_RESULTS.tex').write_text(_auto_result_tex(root,out,version,module),encoding='utf-8')
    pdf=root.parent/(out.name+'_DIAGNOSTIC_FALSIFIER_REPORT.pdf')
    if pdf.exists():raise FileExistsError(f'create-only report already exists: {pdf}')
    status='FULL_TEX_RENDER_DIAGNOSTIC_ONLY';detail=''
    try:
        ret=module.compile_report_pdf(report/'FALSIFIER_REPORT.tex',pdf,strict=True)
        if not ret.get('success'):raise RuntimeError('Framework TeX publication returned non-success')
        renderer=str(ret.get('engine'))
    except Exception as exc:
        if pdf.is_file():raise RuntimeError('TeX rendering left a partially created PDF; refusing overwrite') from exc
        status='DEGRADED_REPORTLAB_DIAGNOSTIC_ONLY';detail=f'{type(exc).__name__}: {exc}'[:1600]
        _reportlab_fallback(root,out,pdf,version,reason=detail)
        renderer='reportlab (degraded)'
    if not pdf.is_file() or pdf.stat().st_size<2000 or pdf.read_bytes()[:5]!=b'%PDF-':
        raise RuntimeError('PDF failed structural signature/size verification')
    copy=out/'REPORT.pdf'
    if copy.exists():raise FileExistsError('REPORT.pdf already exists')
    shutil.copyfile(pdf,copy)
    record={'schema':'A080-PRECISION-REPORT-PUBLICATION-1','status':status,
       'original_run_version':version,'publisher_release':root.name,'report_qualified':False,
       'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
       'framework_native_worker_attested':False,'framework_2of3_science_admission':'NOT_ASSESSED',
       'run_output':out.name,'report_pdf':copy.name,'external_sidecar_pdf':pdf.name,
       'pdf_sha256':_sha(pdf),'source_protocol_sha256':_sha(original),
       'auto_results_tex_sha256':_sha(report/'AUTO_RESULTS.tex'),
       'gpu_execution_json_sha256':_sha(out/'GPU_EXECUTION.json') if (out/'GPU_EXECUTION.json').is_file() else None,
       'historical_source_archive_sha256':historical_archive,'renderer':renderer,'renderer_error':detail or None}
    _dump(out/'REPORT_PUBLICATION.json',record)
    return record
