"""Render per-run evidence-ledger PDF and create checksum-verified output archive."""
from __future__ import annotations
from pathlib import Path
import json,zipfile,hashlib,html
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from .suite import VERSION,PREFIX

def generate(folder):
    folder=Path(folder)
    d=json.loads((folder/'result_ledger.json').read_text(encoding='utf8'))
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='GateSmall',parent=styles['BodyText'],fontSize=8,leading=10.7,spaceAfter=5))
    p=lambda s:Paragraph(html.escape(str(s)),styles['GateSmall'])
    flow=[Paragraph(f'A081 Stochastic Saturation {VERSION}',styles['Title']),
          p('Run ID: '+d['run_id']),p('Computational status: '+d['status']),
          p('Scientific status: '+d['physics_status']),
          p('No material-vorticity transport is present: this is a passive-marker geometry test.'),
          Spacer(1,9), Paragraph('Source provenance',styles['Heading2'])]
    source=d.get('source') or {}
    for name,val in [('Euler Trajectory Generator',source.get('generator_root','NOT_VERIFIED')),
                     ('A075 Ruban',source.get('a075_root','NOT_VERIFIED')),
                     ('Ruban seed SHA-256',(source.get('ruban_seed') or {}).get('sha256','NOT_VERIFIED')),
                     ('Canonical Framework',(source.get('framework') or {}).get('version','NOT_VERIFIED')),
                     ('GPU preflight',d.get('device_preflight'))]:
        flow.append(p(f'{name}: {val}'))
    resume=d.get('resume') or {}
    if resume.get('status') not in (None,'NOT_REQUESTED'):
        flow.append(Paragraph('Verified previous-run evidence',styles['Heading2']))
        flow.append(p('Resume status: '+str(resume.get('status'))))
        flow.append(p('Prior run: '+str(resume.get('prior_run_id','NOT_VERIFIED'))))
        flow.append(p('Prior archive SHA-256: '+str(resume.get('prior_archive_sha256','NOT_VERIFIED'))))
        flow.append(p('Reused backend solutions: '+str(', '.join(resume.get('reused_backends',[])) or 'none')))
        flow.append(p('Reuse means revalidated archived evidence, NOT a new Euler solve.'))
    flow.append(Paragraph('Independent validation gates',styles['Heading2']))
    cells=[[p('Gate'),p('Status')]]+[[p(k),p(v)] for k,v in d['gates'].items()]
    t=Table(cells,colWidths=[11.5*cm,5*cm],repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e5eef5')),
                ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey)]))
    flow.append(t)
    flow.append(Paragraph('Scenario execution results',styles['Heading2']))
    if not d['scenarios']:
        flow.append(p('No numerical scenario was executed. Source checks or run planning are not a solver validation.'))
    else:
        rows=[[p('Scenario'),p('Python Euler'),p('Arc/CUDA Euler'),p('Parity')]]
        for sid,entry in d['scenarios'].items():
            rows.append([p(sid),p(entry['backend_py']['status']+' / '+('REUSED' if entry['backend_py'].get('execution')=='REUSED_VERIFIED_PREVIOUS_SOLVE' else 'NEW' if entry['backend_py'].get('execution')=='ACTUAL_EULER_SOLVE' else '-')),p(entry['backend_gpu']['status']+' / '+('REUSED' if entry['backend_gpu'].get('execution')=='REUSED_VERIFIED_PREVIOUS_SOLVE' else 'NEW' if entry['backend_gpu'].get('execution')=='ACTUAL_EULER_SOLVE' else '-')),p(entry['parity']['status'])])
        table=Table(rows,colWidths=[5*cm,4*cm,4*cm,3.5*cm],repeatRows=1)
        table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e5eef5')),
                    ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey)]))
        flow.append(table)
    if d.get('convergence'):
        flow.append(Paragraph('Convergence / sensitivity screens',styles['Heading2']))
        for b,entry in d['convergence'].items():
            flow.append(p(b+': '+ '; '.join(f'{axis}={entry.get(axis,{}).get("status")}' for axis in ('spatial','temporal','core','box'))))
    if d.get('errors'):
        flow.append(Paragraph('Blocking errors',styles['Heading2']))
        for name,error in d['errors'].items():flow.append(p(name+': '+str(error)))
    flow.extend([Paragraph('Interpretation limits',styles['Heading2']),
         p('Q(t) = [L_marker(t)-L_marker(0)]/L_marker(0). A curve fit is a statistical candidate, not an Euler-derived law.'),
         p('G0 source hashes and G1/G2 numerical executions do not imply material vortex stability. '+
           'G7 (vorticity transport) and G8 (official Framework certification) remain NOT_EXECUTED.'),
         p('References: O\'Hara et al. (2026), Physical Review E 114, 045409; DOI 10.1103/p9zp-hf26.'),
         p('Kelvin (1869), On Vortex Motion, Transactions of the Royal Society of Edinburgh 25, 217-260.')])
    dest=folder/f'{PREFIX}_{VERSION}_FALSIFIER_REPORT.pdf'
    def footer(c,doc):
        c.setFont('Helvetica',8);c.setFillColor(colors.grey)
        c.drawString(1.8*cm,1.0*cm,f'A081 {VERSION} | evidence-ledger report | physical conclusions UNRESOLVED')
        c.drawRightString(19.3*cm,1.0*cm,str(doc.page))
    SimpleDocTemplate(str(dest),pagesize=(21*cm,29.7*cm),leftMargin=1.8*cm,rightMargin=1.7*cm,
        topMargin=1.6*cm,bottomMargin=1.7*cm).build(flow,onFirstPage=footer,onLaterPages=footer)
    return dest

def package(folder,output_base,archive):
    """Package the complete short-path solver evidence into the requested sibling folder.

    Archive file names are unique and immutable; never silently overwrite.
    """
    folder=Path(folder).resolve()
    output_base=Path(output_base).resolve()
    archive=Path(archive).resolve()
    if archive.parent!=output_base:raise ValueError('ARCHIVE_OUTSIDE_OUTPUT_BASE')
    if archive.exists() or archive.with_name(archive.name+'.sha256').exists():
        raise FileExistsError('OUTPUT_ARCHIVE_ALREADY_EXISTS '+str(archive))
    output_base.mkdir(parents=True,exist_ok=True)
    tmp=archive.with_name(archive.name+'.tmp')
    try:
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for path in sorted(folder.rglob('*')):
                if path.is_file() and not path.is_symlink():
                    z.write(path,arcname=folder.name+'/'+str(path.relative_to(folder)))
        tmp.replace(archive)
        h=hashlib.sha256()
        with archive.open('rb') as handle:
            for chunk in iter(lambda:handle.read(1024*1024),b''):h.update(chunk)
        digest=h.hexdigest()
        archive.with_name(archive.name+'.sha256').write_text(f'{digest}  {archive.name}\n',encoding='utf8')
    finally:
        if tmp.exists():tmp.unlink()
    return archive
