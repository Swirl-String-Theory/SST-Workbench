"""Reproducible release-note report: contains NO simulated solver results."""
from pathlib import Path
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.colors import HexColor, grey
from reportlab.lib.units import cm

root=Path(__file__).resolve().parent
fn=root/'A081-v0.2.2_RELEASE_REPORT.pdf'
s=getSampleStyleSheet()
s.add(ParagraphStyle(name='SmallEvidence',parent=s['BodyText'],fontSize=9,leading=13,spaceAfter=7))
p=lambda t:Paragraph(t,s['SmallEvidence'])
doc=SimpleDocTemplate(str(fn),pagesize=(21*cm,29.7*cm),topMargin=1.5*cm,bottomMargin=1.5*cm,leftMargin=1.8*cm,rightMargin=1.8*cm)
story=[Paragraph('A081 | Stochastic Saturation',s['Title']),
       p('<b>Release v0.2.2 - Short-path output migration</b>'),
       p('Scientific status: <b>NOT_EVALUATED</b>. Local software test status: <b>22/22 PASS</b>. '+
         'External Python Euler / Intel Arc XPU / NVIDIA CUDA execution: <b>NOT_EXECUTED</b> in this build environment.'),
       Paragraph('Output location and path-length repair',s['Heading2']),
       p('A081_OUTPUT_BASE resolves to ../A081-v0.2.2_outputs by default, with immutable ' +
         'A081-v0.2.2-&lt;UTC_RUN_ID&gt;.zip and matching .sha256. The external solvers execute ' +
         'in a short directory under system TEMP/a081w or A081_WORK_BASE. ' +
         'This repairs a reported WinError 267 in GPU post-solve report generation ' +
         'without modifying the source-pinned Euler solver.'),
       Paragraph('Claim and model',s['Heading2']),
       p('The O\'Hara et al. (2026) exponential saturation curve is repurposed as a candidate '+
         'for dimensionless passive-marker polygon length: Q(t)=[L(t)-L(0)]/L(0), '+
         'with Q_candidate(t)=Q_sat [1-exp(-t/tau)], tau&gt;0 and t0=0.'),
       p('This is not an Euler-derived law, not electric charge and not evidence of material vortex tube stability.'),
       Paragraph('Frozen source integration',s['Heading2']),
       p('Euler Trajectory Generator v0.4.0 (source SHA-256 manifest), '+
         'Canonical Framework v1.1.2 (163 frozen files at runtime), and '+
         'A075-v0.2.9 Ruban T(2,3) primary seed. A075-v0.2.24 is an independent '+
         'Gauss-Newton addon and is not substituted for the A075 Euler source.'),
       Paragraph('Execution suites',s['Heading2'])]
rows=[['Profile','3D grid levels','Final model time','Status before execution'],
      ['smoke','32','0.02','engineering screening only'],
      ['convergence','64 / 96 / 128','0.06','core under-resolved'],
      ['qualification','416 / 448 / 512','0.06','high cost; not material core']]
t=Table([[p(c) for c in row] for row in rows],colWidths=[2.7*cm,4.2*cm,3.1*cm,6.2*cm],repeatRows=1)
t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#e5eef5')),
                       ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),0.7,grey)]))
story.extend([t,Spacer(1,10),p('The convergence/qualification matrix also varies the time step, Gaussian '+
               'smoothing width and periodic box size separately. All runs within one profile '+
               'share the same final model time. A device probe never counts as GPU validation.'),
              PageBreak(),Paragraph('Validation and release restrictions',s['Heading1'])])
gates=[('G0','Pinned source and seed identity','NOT_EXECUTED'),
       ('G1','Python Euler reference execution','NOT_EXECUTED'),
       ('G2','Intel Arc XPU or NVIDIA CUDA GPU execution','NOT_EXECUTED'),
       ('G3','Matched trajectory backend parity','NOT_EXECUTED'),
       ('G4','Energy conservation drift','NOT_EXECUTED'),
       ('G5','Spatial/temporal Q convergence; core/box sensitivity','NOT_EXECUTED'),
       ('G6','Three nonlocal re-encounters','NOT_EXECUTED'),
       ('G7','Material vorticity transport / topology','NOT_IMPLEMENTED'),
       ('G8','Official framework freeze and certification','NOT_EXECUTED'),
       ('G9','Falsification of saturation candidate','NOT_EVALUABLE')]
rows=[['Gate','Criterion','Release status']]+[list(t) for t in gates]
t=Table([[p(c) for c in row] for row in rows],colWidths=[1.5*cm,10.4*cm,4.3*cm],repeatRows=1)
t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#e5eef5')),
                       ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),0.7,grey)]))
story.extend([t,Spacer(1,15),Paragraph('Historical replay - v0.2.0 only',s['Heading2']),
 p('The supplied v0.2.0 results were independently replayed from their archived trajectory arrays. '+
   'Python versus Intel Arc relative L2 position mismatch: 6.2360611e-9; '+
   'both runs contain only 11 model-time samples at N=32. '+
   'This verifies prior recorded parity but does not rerun v0.2.2.'),
 Paragraph('Stop conditions',s['Heading2']),
 p('Any source SHA-256 drift, missing actual GPU execution, malformed manifest or backend disagreement '+
   'blocks continuation. Failure of numerical resolution, materiality or official framework certification '+
   'blocks all physical conclusions even if an exponential fit is numerically excellent.'),
 Paragraph('How to execute',s['Heading2']),
 p('Windows CMD: set SST_EULER_GENERATOR and SST_A075_ROOT as in README.md. '+
   'Then run: <font name="Courier">run_all.cmd arc smoke</font>. '+
   'For costly studies first inspect <font name="Courier">python -m src.workflow '+
   '--suite qualification --plan</font> and then explicitly request '+
   '<font name="Courier">run_all.cmd arc qualification CONFIRM</font>.'),
 Paragraph('Reference',s['Heading2']),
 p('O\'Hara, T. F. et al. (2026). It takes two to tribo: Stochastic charge evolution in '+
   'repeated binary collisions of acoustically levitated particles. Physical Review E 114, 045409. '+
   'DOI: 10.1103/p9zp-hf26.')])

def footer(c,d):
 c.setFont('Helvetica',8);c.setFillColor(grey)
 c.drawString(1.8*cm,0.9*cm,'A081-v0.2.2 | Release evidence | NO v0.2.2 scientific execution')
 c.drawRightString(19.3*cm,0.9*cm,str(d.page))

doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(fn)
