"""Per-run signed evidence report; only statements grounded in result_ledger.json."""
from pathlib import Path
import json,zipfile,hashlib
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm

def generate(folder):
    folder=Path(folder);ledger=json.loads((folder/'result_ledger.json').read_text())
    styles=getSampleStyleSheet();styles.add(ParagraphStyle(name='SmallGate',parent=styles['BodyText'],fontSize=8.4,leading=11.6,spaceAfter=6))
    p=lambda t:Paragraph(str(t).replace('&','&amp;').replace('<','&lt;'),styles['SmallGate'])
    flow=[Paragraph('SST Saturation v0.2.0 — Run Falsifier Report',styles['Title']),
      p('Scientific status: '+ledger.get('physical_status','UNRESOLVED')),
      p('Computational status: '+ledger['status']),
      p('Two independent execution gates must be executed: Python/NumPy full Euler AND physical Intel Arc/NVIDIA CUDA full Euler.'),
      Paragraph('Source / run provenance',styles['Heading2'])]
    s=ledger.get('source') or {}
    flow.extend([p('Generator: '+s.get('generator_root','NOT_VERIFIED')),
       p('A075: '+s.get('a075_root','NOT_VERIFIED')),
       p('Ruban primary seed SHA256: '+str((s.get('ruban_seed') or {}).get('sha256','NOT_VERIFIED'))),
       p('Framework source: '+str((s.get('framework') or {}).get('root','NOT_VERIFIED'))),
       Paragraph('Validation gates',styles['Heading2'])])
    gate_data=[['Gate','Status']]+[[k,v] for k,v in ledger.get('gates',{}).items()]
    table=Table([[p(a),p(b)] for a,b in gate_data],colWidths=[10*cm,7*cm],repeatRows=1)
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e9eff3')),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),0.5,colors.grey)]))
    flow.append(table)
    if 'parity' in ledger:
        flow.extend([Paragraph('Cross-backend parity',styles['Heading2']),p(json.dumps(ledger['parity'],sort_keys=True))])
    if 'observations' in ledger:
        flow.append(Paragraph('Statistical candidate analysis',styles['Heading2']))
        for backend,entry in ledger['observations'].items():
            flow.append(p(backend+': q_final='+str(entry['q_final'])+'; fitting '+str(entry['fit'].get('status'))+'; nonlocal events '+str(entry['events']['count'])))
    if ledger.get('run_errors'):
        flow.extend([Paragraph('Run failures',styles['Heading2']),p(json.dumps(ledger['run_errors']))])
    flow.extend([Paragraph('Physical restrictions',styles['Heading2']),
       p('This is passive-marker geometry; no material-vortex centreline tracking. Nominal source Gaussian core is not the Ruban minor radius. Without converged energy, space/time/core/box, sufficient repeated events and materiality, the saturation hypothesis remains UNRESOLVED.'),
       Paragraph('Reference',styles['Heading2']),
       p('T. F. O\'Hara et al. (2026), It takes two to tribo: Stochastic charge evolution in repeated binary collisions of acoustically levitated particles, Physical Review E 114, 045409, DOI: 10.1103/p9zp-hf26.')])
    dest=folder/'SST_Stochastic_Saturation_v0.2.0_FALSIFIER_REPORT.pdf'
    SimpleDocTemplate(str(dest),pagesize=(21*cm,29.7*cm),leftMargin=1.7*cm,rightMargin=1.7*cm).build(flow)
    return dest

def package(folder):
    folder=Path(folder)
    archive=folder/'SST_Stochastic_Saturation_v0.2.0_outputs.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path!=archive and not path.name.endswith('.sha256'):
                z.write(path,path.relative_to(folder))
    h=hashlib.sha256(archive.read_bytes()).hexdigest()
    (folder/(archive.name+'.sha256')).write_text(f'{h}  {archive.name}\n')
    return archive
