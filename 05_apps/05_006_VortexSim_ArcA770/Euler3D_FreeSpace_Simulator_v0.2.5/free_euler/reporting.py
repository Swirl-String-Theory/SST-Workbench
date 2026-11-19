"""Metadata-only PDF campaign report for Euler3D ARCHIVE.

Never loads volumetric NPZ data. Archive readers access small JSON members only;
large multi-gigabyte run bundles can be summarized without extraction.
The report does NOT infer spatial convergence or physics certification from small
energy drift or CPU/GPU execution alone.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import math
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RunRecord:
    name: str
    source: str
    config: dict
    ledger: dict
    diagnostics: list
    provenance: dict
    fingerprint: str = ''

    def __post_init__(self):
        b=json.dumps({'c':self.config,'l':self.ledger,'d':self.diagnostics},
                     sort_keys=True,default=str).encode()
        self.fingerprint=hashlib.sha256(b).hexdigest()

    def config_value(self,name,default=None):return self.config.get(name,default)

    @property
    def n(self):
        v=self.config.get('grid') or self.config.get('n')
        try:return int(v)
        except (TypeError,ValueError):return None

    @property
    def backend(self):return self.ledger.get('backend_actual') or self.config.get('backend') or self.provenance.get('backend') or 'unknown'

    @property
    def status(self):return self.ledger.get('run_status') or self.ledger.get('scientific_status') or 'UNKNOWN'

    @property
    def t_requested(self):return finite(self.config.get('final_time'))
    @property
    def t_actual(self):
        t=finite(self.ledger.get('actual_time'))
        if t is None and self.diagnostics:t=finite(self.diagnostics[-1].get('time'))
        return t

    @property
    def projection_pct(self):
        v=finite(self.ledger.get('initial_projection_relative_change'))
        if v is None and self.diagnostics:v=finite(self.diagnostics[0].get('initial_solenoidal_reconstruction_change'))
        return None if v is None else 100*v

    @property
    def energy_gap_pct(self):
        if not self.diagnostics:return None
        d=self.diagnostics[0]
        a=finite(d.get('energy_omega_dot_A')); b=finite(d.get('energy_u2_inside_box'))
        if a is None or b is None:return None
        return 100*abs(a-b)/max(abs(b),1e-30)

    @property
    def boundary_pct(self):
        v=finite(self.ledger.get('max_boundary_omega_frac'))
        if v is None and self.diagnostics:
            vals=[finite(x.get('boundary_omega_frac')) for x in self.diagnostics]
            vals=[x for x in vals if x is not None]
            if vals:v=max(vals)
        return None if v is None else 100*v

    @property
    def geometry_key(self):
        return (self.config.get('preset'),self.config.get('box'),self.config.get('sigma'),
                self.config.get('circulation'),self.config.get('density'),
                self.config.get('dt_cap'),self.config.get('final_time'),
                json.dumps(self.provenance.get('geometry_sha256',{}),sort_keys=True))


def finite(value):
    try:
        v=float(value)
        return v if math.isfinite(v) else None
    except (TypeError,ValueError):return None


def _parse_small_json(blob,limit_bytes=12_000_000):
    if len(blob)>limit_bytes:return {}
    try:return json.loads(blob)
    except (ValueError,UnicodeDecodeError):return {}


def _extract_from_maps(filemap,loader,source):
    """filemap maps relative entry paths to objects returned by loader(path)."""
    runs=[]
    suffix='/result_ledger.json'
    # Include crashed/aborted runs even if the writer never produced a result ledger.
    # Prefix discovery NEVER reads the large field_step_*.npz arrays.
    prefixes=set()
    for name in filemap:
        base=name.rsplit('/',1)[-1]
        if base in ('result_ledger.json','config.json','diagnostics.json') or (base.startswith('field_step_') and base.endswith('.npz')):
            prefixes.add(name[:len(name)-len(base)])
    for prefix in sorted(prefixes):
        def read(name):
            path=prefix+name
            return _parse_small_json(loader(path)) if path in filemap else {}
        ledger=read('result_ledger.json')
        if prefix+'result_ledger.json' not in filemap:
            ledger={'run_status':'UNKNOWN_NO_RESULT_LEDGER','scientific_status':'UNASSESSED'}
        config=read('config.json')
        diag=read('diagnostics.json')
        provenance=read('provenance.json')
        if not isinstance(ledger,dict):ledger={}
        if not isinstance(config,dict):config={}
        if not isinstance(provenance,dict):provenance={}
        if not isinstance(diag,list):diag=[]
        runs.append(RunRecord(prefix.rstrip('/') or Path(source).stem,source,config,ledger,diag,provenance))
    return runs


def read_source(path:Path):
    path=Path(path)
    if not path.exists():return [],f'MISSING: {path}'
    if path.is_dir():
        files={x.relative_to(path).as_posix():x for x in path.rglob('*.json') if x.name in ('result_ledger.json','config.json','diagnostics.json','provenance.json')}
        # Capture run prefixes even if a crashed worker only wrote NPZ before failing.
        files.update({x.relative_to(path).as_posix():None for x in path.rglob('field_step_*.npz')})
        # Directory root can itself be one individual run.
        def loader(k):return files[k].read_bytes()
        return _extract_from_maps(files,loader,str(path)),None
    if path.suffix.lower()=='.zip':
        try:
            with zipfile.ZipFile(path) as z:
                names={n:n for n in z.namelist() if n.endswith(('/result_ledger.json','/config.json','/diagnostics.json','/provenance.json')) or n in ('result_ledger.json','config.json','diagnostics.json','provenance.json') or (n.rsplit('/',1)[-1].startswith('field_step_') and n.endswith('.npz'))}
                records=_extract_from_maps(names,z.read,str(path))
            return records,None
        except (OSError,zipfile.BadZipFile,zipfile.LargeZipFile) as e:return [],f'INVALID_ZIP {path}: {e}'
    return [],f'UNSUPPORTED_SOURCE {path}'


def collect(sources):
    results=[];errors=[];seen=set()
    for src in sources:
        p=Path(src)
        key=str(p.resolve())
        if key in seen:continue
        seen.add(key)
        runs,error=read_source(p)
        results.extend(runs)
        if error:errors.append(error)
    # Preserve repeated campaigns, but report a count of identical ledgers/config/diagnostics.
    results.sort(key=lambda r:(r.name,r.source))
    return results,errors


def row(r):
    return {'run':r.name,'source':r.source,'status':r.status,'backend':r.backend,
            'N':r.n,'box':r.config.get('box'),'sigma':r.config.get('sigma'),
            'dt_cap':r.config.get('dt_cap'),'requested_final_time':r.t_requested,
            'actual_time':r.t_actual,'steps':r.ledger.get('steps'),
            'projection_change_pct':r.projection_pct,'boundary_max_pct':r.boundary_pct,
            'energy_definitions_gap_pct':r.energy_gap_pct,
            'declared_space_convergence':r.ledger.get('space_convergence','NOT_EXECUTED'),
            'declared_time_convergence':r.ledger.get('time_convergence','NOT_EXECUTED'),
            'fingerprint_sha256':r.fingerprint}


def summarize(records):
    statuses=Counter(r.status for r in records)
    backends=Counter(r.backend for r in records)
    complete=[r for r in records if r.status=='COMPLETED_EXPLORATORY']
    insufficient=[r for r in records if r.status!='COMPLETED_EXPLORATORY']
    repeats=len(records)-len({r.fingerprint for r in records})
    comparable=defaultdict(list)
    for r in complete:
        if r.n is not None:comparable[(r.geometry_key,r.backend)].append(r)
    eligible=[group for group in comparable.values() if len({x.n for x in group})>=2]
    best=min((r for r in complete if r.projection_pct is not None),key=lambda r:r.projection_pct,default=None)
    gaps=[r.energy_gap_pct for r in complete if r.energy_gap_pct is not None]
    return {'n_runs':len(records),'statuses':statuses,'backends':backends,'completed':len(complete),
            'incomplete':len(insufficient),'duplicates':repeats,'matched_resolution_groups':len(eligible),
            'best_initial_change':None if best is None else {'N':best.n,'percent':best.projection_pct,'run':best.name},
            'max_energy_gap_pct':max(gaps) if gaps else None,
            'spatial_convergence':'UNRESOLVED','temporal_convergence':'UNRESOLVED',
            'physical_stability':'UNRESOLVED','notes':[
                'Matched configurations and decreasing initialization errors do not establish Euler spatial convergence.',
                'A flat FP32 energy history may reflect quantization, not exact conservation.',
                'Free-space energy definitions include regularization and finite-box effects; mismatches remain unresolved.',
                'CPU/GPU numerical parity, when present, is not independent physics certification.']}


def _plot(records,mode):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    fig=Figure(figsize=(7.2,2.8),dpi=125)
    ax=fig.subplots()
    good=[r for r in records if r.status=='COMPLETED_EXPLORATORY' and r.n and r.config and r.diagnostics]
    ylabel=''
    if mode=='projection':
        for backend in sorted({r.backend for r in good}):
            rr=sorted((r for r in good if r.backend==backend and r.projection_pct is not None),key=lambda r:r.n)
            if rr:ax.scatter([r.n for r in rr],[r.projection_pct for r in rr],label=backend,s=26)
        ylabel='initial vorticity reconstruction change (%)'
        ax.set_title('Initial field representation (all completed runs)')
    elif mode=='energy':
        for backend in sorted({r.backend for r in good}):
            rr=sorted((r for r in good if r.backend==backend and r.energy_gap_pct is not None),key=lambda r:r.n)
            if rr:ax.scatter([r.n for r in rr],[r.energy_gap_pct for r in rr],label=backend,s=26)
        ylabel='initial |E_A - E_u| / |E_u| (%)'
        ax.set_title('Two energy diagnostics: unresolved discrepancy')
    else:
        return None
    ax.set_xlabel('grid N');ax.set_ylabel(ylabel);ax.grid(alpha=.25)
    if ax.collections:ax.legend(fontsize=7)
    fig.tight_layout(pad=1.8)
    img=io.BytesIO();fig.savefig(img,format='png',dpi=125);img.seek(0)
    return img


def _line_plot(records):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    fig=Figure(figsize=(7.2,2.7),dpi=125)
    ax=fig.subplots()
    candidates=sorted((r for r in records if r.status=='COMPLETED_EXPLORATORY' and len(r.diagnostics)>=2),
                      key=lambda r:(r.n or 0,r.t_actual or 0),reverse=True)
    chosen=candidates[:3]
    for r in chosen:
        e0=finite(r.diagnostics[0].get('energy_u2_inside_box'))
        if e0 is None or e0==0:continue
        x=[];y=[]
        for d in r.diagnostics:
            t=finite(d.get('time'));e=finite(d.get('energy_u2_inside_box'))
            if t is not None and e is not None:x.append(t);y.append(100*(e-e0)/abs(e0))
        if x:ax.plot(x,y,label=f'{r.backend} N={r.n}',linewidth=1.3)
    ax.set_title('Energy u^2 drift (selected completed runs)')
    ax.set_xlabel('solver time (not SI calibrated)');ax.set_ylabel('relative change (%)')
    ax.grid(alpha=.25)
    if ax.lines:ax.legend(fontsize=7)
    fig.tight_layout(pad=1.8);img=io.BytesIO();fig.savefig(img,format='png',dpi=125);img.seek(0)
    return img


def _paired_field_csv(path):
    if not path:return []
    p=Path(path)
    if not p.exists():return []
    try:
        with p.open(newline='',encoding='utf-8-sig') as f:
            reader=csv.DictReader(f)
            rows=[]
            for x in reader:
                rec={k:finite(x.get(k)) for k in ('t','coarse','fine','omega','velocity')}
                if all(v is not None for v in rec.values()):rows.append(rec)
        return rows
    except (OSError,ValueError):return []


def _plot_pairs(rows):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    fig=Figure(figsize=(7.2,2.8),dpi=125)
    ax=fig.subplots()
    if not rows:return None
    target=max(r['t'] for r in rows)
    candidates=[r for r in rows if abs(r['t']-target)<1e-12 and r['fine']>r['coarse']]
    grids=sorted({int(g) for r in candidates for g in (r['coarse'],r['fine'])})
    neighbors=set(zip(grids,grids[1:]))
    sampled=sorted([r for r in candidates if (int(r['coarse']),int(r['fine'])) in neighbors],key=lambda r:(r['coarse'],r['fine']))
    labels=[f"{int(r['coarse'])}-{int(r['fine'])}" for r in sampled]
    xx=range(len(sampled))
    ax.plot(xx,[100*r['omega'] for r in sampled],'-o',label='vorticity')
    ax.plot(xx,[100*r['velocity'] for r in sampled],'-s',label='velocity')
    ax.set_xticks(list(xx),labels,rotation=25);ax.set_xlabel('Grid pair')
    ax.set_ylabel('relative field L2 discrepancy (%)');ax.set_title(f'Externally audited pairwise fields at t={target:.6g}')
    ax.grid(alpha=.25);ax.legend();fig.tight_layout(pad=1.8)
    buf=io.BytesIO();fig.savefig(buf,format='png',dpi=125);buf.seek(0);return buf


def write_pdf(path:Path,records,errors=(),field_csv=None):
    try:
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,PageBreak,KeepTogether
        from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import A4
    except ImportError as exc:
        raise RuntimeError('PDF_REPORT_DEPENDENCY_MISSING: pip install reportlab matplotlib') from exc
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    s=summarize(records)
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='ReportTitle2',parent=styles['Title'],textColor=colors.HexColor('#17344d'),fontSize=17,leading=20,spaceAfter=11))
    styles.add(ParagraphStyle(name='SubHead2',parent=styles['Heading2'],textColor=colors.HexColor('#17344d'),fontSize=11,spaceBefore=12,spaceAfter=6))
    styles.add(ParagraphStyle(name='Tiny2',fontName='Helvetica',fontSize=7.4,leading=10,spaceAfter=4))
    flow=[]
    P=lambda x:Paragraph(str(x),styles['Normal'])
    def h(x):flow.append(Paragraph(x,styles['SubHead2']))
    def para(x):flow.append(P(x));flow.append(Spacer(1,5))
    def tab(data,widths=None):
        t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#17344d')),
            ('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTSIZE',(0,0),(-1,-1),7.2),
            ('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),
            ('GRID',(0,0),(-1,-1),.3,colors.HexColor('#d8dfe4')),
            ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#eef4f8')])]))
        flow.append(t)
    def fmt(v,digits=3):return '-' if v is None else f'{v:.{digits}g}'
    flow.append(Paragraph('Euler 3D Free-Space Simulator - campaign report',styles['ReportTitle2']))
    para('ARCHIVE generated at '+dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')+
        '. DEVELOPMENT-ONLY; no physics certification.')
    h('Executive conclusion')
    para(f"Found {s['n_runs']} run ledger(s); {s['completed']} completed, {s['incomplete']} not completed/other. "
         f"Detected {s['duplicates']} repeated identical result signatures. "
         f"Backends: {', '.join(f'{k}={v}' for k,v in s['backends'].items()) or 'none'}. "
         'Spatial/temporal Euler convergence and material knot stability are UNRESOLVED.')
    if s['best_initial_change']:
        v=s['best_initial_change']
        para(f"Best recorded initial reconstruction change among completed runs: {v['percent']:.4g}% at grid N={v['N']} (not a proof of dynamical convergence).")
    if s['max_energy_gap_pct'] is not None:
        para(f"Largest initial discrepancy between omega-dot-A and box-integrated u-squared energy: {s['max_energy_gap_pct']:.4g}% (energy closure UNRESOLVED).")
    if any(r.status=='MAX_STEPS_REACHED' for r in records):
        para('WARNING: one or more runs ended at MAX_STEPS_REACHED, before the requested final time; these are NOT completed runs.')
    if errors:
        h('Inaccessible or invalid sources')
        for e in errors[:20]:para(e)
    h('Quantitative campaign findings')
    grouped=defaultdict(list)
    for r in records:
        if r.status=='COMPLETED_EXPLORATORY' and r.n is not None:
            grouped[(r.geometry_key,r.backend)].append(r)
    matched=[v for v in grouped.values() if len({r.n for r in v})>=2]
    if not matched:
        para('No multi-resolution campaign with matched geometry, box, sigma, dt cap and final time was found. No spatial trend claimed.')
    for group in matched[:8]:
        # Repeated signatures do not get counted as separate independent points.
        bygrid={}
        for r in sorted(group,key=lambda r:r.name):bygrid[r.n]=r
        ordered=[bygrid[k] for k in sorted(bygrid)]
        first,last=ordered[0],ordered[-1]
        words=f"Matched {first.backend} configuration: N={','.join(str(r.n) for r in ordered)}; box={first.config.get('box')}, sigma={first.config.get('sigma')}, dt cap={first.config.get('dt_cap')}, t_final={first.t_requested}."
        if first.projection_pct is not None and last.projection_pct is not None:
            words+=f" Initial vorticity reconstruction changes from {first.projection_pct:.4g}% to {last.projection_pct:.4g}%."
        if first.energy_gap_pct is not None and last.energy_gap_pct is not None:
            words+=f" Initial energy diagnostic mismatch changes from {first.energy_gap_pct:.4g}% to {last.energy_gap_pct:.4g}%."
        words+=' This is an initialization/diagnostics trend, not a fitted spatial convergence order.'
        para(words)
    h('Run table (all discovered ledgers)')
    columns=['Run ID','Backend','N','L','sigma','t req','t actual','Status']
    table=[columns]
    for r in records:
        table.append([r.name[:25],r.backend[:13],str(r.n or '?'),fmt(finite(r.config.get('box'))),
                      fmt(finite(r.config.get('sigma'))),fmt(r.t_requested,4),fmt(r.t_actual,4),r.status[:21]])
    if not records:table.append(['No runs found','-','-','-','-','-','-','-'])
    tab(table,[112,66,25,36,38,43,47,126])
    flow.append(PageBreak())
    h('Numerical diagnostics and figures')
    para('Scatter points are individual runs, not a spatial-convergence fit. Compare matched physics configurations only. Screenshots and full 3D arrays are not required for this report.')
    for mode in ('projection','energy'):
        buf=_plot(records,mode)
        if buf:flow.append(Image(buf,width=480,height=187));flow.append(Spacer(1,8))
    buf=_line_plot(records)
    if buf:flow.append(Image(buf,width=480,height=180));flow.append(Spacer(1,6))
    field_rows=_paired_field_csv(field_csv)
    if field_rows:
        h('Imported independently audited field comparisons')
        para(f'Field-comparison CSV: {Path(field_csv).name}. These values are sourced from this external audit CSV; ARCHIVE did NOT recompute volumetric L2 errors.')
        buf=_plot_pairs(field_rows)
        if buf:flow.append(Image(buf,width=480,height=187))
    if field_rows:
        target=max(r['t'] for r in field_rows)
        potential=[r for r in field_rows if abs(r['t']-target)<1e-12 and r['fine']>r['coarse']]
        grids=sorted({int(g) for r in potential for g in (r['coarse'],r['fine'])})
        neighbors=set(zip(grids,grids[1:]))
        pts=sorted([r for r in potential if (int(r['coarse']),int(r['fine'])) in neighbors],
                   key=lambda r:(r['coarse'],r['fine']))
        if len(pts)>=2:
            first,last=pts[0],pts[-1]
            para(f"Imported field audit at t={target:.6g}: vorticity relative L2 is {first['omega']*100:.4g}% ({int(first['coarse'])}-{int(first['fine'])}) and {last['omega']*100:.4g}% ({int(last['coarse'])}-{int(last['fine'])}). The figures were not independently recomputed by ARCHIVE.")
    flow.append(Spacer(1,12))
    h('Scientific status and required next steps')
    for label,description in [
        ('P1C provider','Software source/import status is inherited from ledgers; not a physics certification.'),
        ('Spatial convergence','UNRESOLVED: matched-grid field norms, controlled interpolation, fixed physical model and observed convergence order still required.'),
        ('Temporal convergence','UNRESOLVED: repeat at dt/2 and dt/4 at the same physical final time.'),
        ('Core / finite box','UNRESOLVED: separately vary sigma and domain while measuring boundary error.'),
        ('Energy closure','UNRESOLVED: quantify difference between omega-dot-A and u-squared with matching Green function, domain and boundary terms.'),
        ('Physical stability','UNRESOLVED: short-time Euler field agreement cannot establish trefoil stability or persistent material topology.'),
        ('Backend parity','Only promote when actual CPU and XPU/CUDA field arrays have been independently compared on matched inputs.')]:
        para(f'<b>{label}:</b> {description}')
    h('Experimental conditions')
    para('The run parameters use solver-normalized units unless an explicit SI scaling is validated. Any GUI changes to sigma or box change the numerical physical model and must be considered distinct experiments.')
    h('Source scope / provenance')
    for source in sorted({r.source for r in records})[:24]:
        flow.append(Paragraph(Path(source).name,styles['Tiny2']))
    para('Data method: per-run JSON config, provenance, diagnostics and result ledger; no claims derived from unloaded NPZ field arrays. Identical signatures are counted as duplicate evidence, not independent replications.')
    def footer(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#667888'))
        canvas.drawString(44,30,'Euler 3D | DEVELOPMENT | NOT CERTIFIED')
        canvas.drawRightString(A4[0]-44,30,f'Page {doc.page}')
    SimpleDocTemplate(str(path),pagesize=A4,rightMargin=44,leftMargin=44,topMargin=44,bottomMargin=49,
                      title='Euler 3D all-runs research report',author='SST Free-Space Simulator').build(flow,onFirstPage=footer,onLaterPages=footer)
    return s


def write_summary_files(root,records,errors):
    summary=summarize(records)
    serializable={**summary,'statuses':dict(summary['statuses']),'backends':dict(summary['backends']),
                   'source_errors':list(errors),'scientific_status':'UNRESOLVED_NOT_CERTIFIED',
                   'claim':'metadata-based aggregation, not field-level numerical proof'}
    root.mkdir(parents=True,exist_ok=True)
    (root/'all_runs_summary.json').write_text(json.dumps(serializable,indent=2,default=str),encoding='utf-8')
    rows=[row(r) for r in records]
    if rows:
        with (root/'all_runs_summary.csv').open('w',newline='',encoding='utf-8') as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
    return summary
