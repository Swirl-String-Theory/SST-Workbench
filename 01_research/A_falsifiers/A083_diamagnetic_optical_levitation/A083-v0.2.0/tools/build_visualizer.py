from pathlib import Path
import json,hashlib
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, PageBreak
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import glob
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent/'A083-v0.2.0-outputs'
ref=OUT/'reference'
if not (ref/'REFERENCE_RESULTS.json').is_file():
    raise SystemExit('[A083] Missing reference results. First run run_a083_reference.cmd, then run_a083_visualizer.cmd')
results=json.loads((ref/'REFERENCE_RESULTS.json').read_text(encoding='utf-8'))
ledger_candidates=[
    OUT/'framework'/'GATE_LEDGER.json',
    ROOT/'diamagnetic_optical_levitation_v0.2.0-outputs'/'GATE_LEDGER.json',
    OUT/'GATE_LEDGER.json',
]
ledger_path=next((p for p in ledger_candidates if p.is_file()),None)
ledger=json.loads(ledger_path.read_text(encoding='utf8')) if ledger_path else {'records':[]}
matrix_path=ROOT/'diamagnetic_optical_levitation_v0.2.0-outputs'/'AUTO_BACKEND_MATRIX.json'
matrix=json.loads(matrix_path.read_text(encoding='utf8')) if matrix_path.exists() else {}
backend_status={key:matrix.get('scientific',{}).get(key,{}).get('status','NOT_EXECUTED') for key in ('py','cpp','gpu')}
ledger_text=';  '.join(f"{a['gate_id']}: {a['status']}" for a in ledger['records']) if ledger['records'] else 'NOT_RUN: No v0.2.0 Framework FULL gate ledger present. Diagnostic reference only.'

font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
font_bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
if Path(font).exists():
 pdfmetrics.registerFont(TTFont('DejaVu',font));pdfmetrics.registerFont(TTFont('DejaVu-Bold',font_bold)); fregular='DejaVu';fbold='DejaVu-Bold'
else: fregular='Helvetica';fbold='Helvetica-Bold'
navy=colors.HexColor('#102744'); ink=colors.HexColor('#233244');muted=colors.HexColor('#617083');accent=colors.HexColor('#367E9E');line=colors.HexColor('#D4DFE7')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='ATitle',fontName=fbold,fontSize=18,leading=23,spaceAfter=12,textColor=navy))
styles.add(ParagraphStyle(name='ASub',fontName=fbold,fontSize=12,leading=16,spaceBefore=10,spaceAfter=8,textColor=navy))
styles.add(ParagraphStyle(name='ABody',fontName=fregular,fontSize=9.0,leading=14,spaceAfter=8,textColor=ink))
styles.add(ParagraphStyle(name='ASmall',fontName=fregular,fontSize=7.5,leading=11,spaceAfter=5,textColor=muted))
styles.add(ParagraphStyle(name='ANote',fontName=fbold,fontSize=8,leading=12,textColor=accent,spaceAfter=9))
styles.add(ParagraphStyle(name='AHeader',fontName=fbold,fontSize=8,leading=12,textColor=colors.white))
styles.add(ParagraphStyle(name='ACell',fontName=fregular,fontSize=7.3,leading=10.8,textColor=ink))

pdf=ROOT.parent/'A083-v0.2.0_PDF_Visualizer_Diagnostic.pdf'
doc=SimpleDocTemplate(str(pdf),pagesize=A4,topMargin=17*mm,bottomMargin=19*mm,leftMargin=18*mm,rightMargin=18*mm, title='A083-v0.2.0 Synthetic Magnetostatic Diagnostics',author='SST-Workbench',subject='Numerical-control only - no SST validation')
W=A4[0]-36*mm
story=[]
P=lambda txt,style='ABody':Paragraph(txt,styles[style])
story +=[P('A083 - Magnetic Levitation<br/>Numerical Diagnostics','ATitle'),P('Framework 1.1.2 | Research-tranche v0.2.0 | 2026-11-12','ASmall'),P('SYNTHETIC CONTROL ONLY - no SST claim; GPU '+backend_status['gpu']+'.','ANote')]
story +=[P('Scope and provenance','ASub'),P('Numerical magnetostatic reference: a 2x2 checkerboard of four uniformly magnetized cuboids, a rigid thin anisotropic pyrolytic graphite plate, finite-face Gauss-Legendre quadrature, gravity and finite-difference forces. The SST constitutive law remains unspecified. The figures are generated from numerical output, not from real experimental measurements.')]
keyvals=[('Model','4 finite cuboids; N/S checkerboard'),('Magnet edge / gap','3.00 mm / 0.10 mm'),('Magnet thickness / Br','2.00 mm / 1.20 T'),('Graphite size','2.00 mm x 2.00 mm x 0.05 mm'),('Density','2200 kg/m³'),('Susceptibility','parallel -8.5e-5; perpendicular -4.5e-4'),('CPU','Python / NumPy FP64 - executed'),('Official G10 categories','py='+backend_status['py']+'; cpp='+backend_status['cpp']+'; gpu='+backend_status['gpu']),('Independent SST closure','NOT EVALUABLE')]
rows=[[P('Quantity','AHeader'),P('Input / status','AHeader')]]+[[P(k,'ACell'),P(v,'ACell')] for k,v in keyvals]
t=Table(rows,colWidths=[0.40*W,0.60*W],hAlign='LEFT',repeatRows=1)
t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F3F7FA')]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,-1),(-1,-1),0.6,line)]))
story +=[t,Spacer(1,10),P('The model is a standard electromagnetic/material reference. Reproducing this geometry or changing the names of the material parameters does not provide an independent SST prediction.','ASmall'),PageBreak()]
story +=[P('Magnetic field and levitation','ATitle'),P('Surface-charge cuboid integration: B(r) follows directly from signed top/bottom magnetic face integrals. The graphite energy uses anisotropic B-transpose chi B integrated over the finite plate.','ABody')]
for fname,caption in [('field_xy.png','Field magnitude and transverse arrows at 0.70 mm above the top magnet faces.'),('force_height.png','Lift-force curve and the gravitational load; the crossing defines vertical static equilibrium.')]:
 img=Image(str(ref/'figures'/fname),width=0.89*W,height=0.89*W*0.73,kind='proportional')
 story +=[img,P(caption,'ASmall')]
story +=[PageBreak(),P('Lateral stiffness and convergence','ATitle')]
for fname,caption in [('lateral_stability.png','Magnetic potential change along x and y for a translating rigid plate at the refined equilibrium.'),('quadrature_convergence.png','Separate surface and graphite-area quadrature refinements; both must converge.')]:
 img=Image(str(ref/'figures'/fname),width=0.88*W,height=0.88*W*.70,kind='proportional')
 story +=[img,P(caption,'ASmall')]
story +=[PageBreak(),P('Reproducibility and gate audit','ATitle')]
story +=[P('Primary deterministic outputs','ASub')]
data=[('Equilibrium height',f"{1e3*results['equilibrium_z_m']:.9f} mm"),('Weight',f"{results['weight_N']*1e6:.6f} µN"),('Lateral stiffness kx',f"{results['horizontal_stiffness_N_m'][0]:.9g} N/m"),('Lateral stiffness ky',f"{results['horizontal_stiffness_N_m'][1]:.9g} N/m"),('Surface quadrature relative step',f"{results['last_order_relative_z_error']:.3e}"),('Plate quadrature relative step',f"{results['last_plate_order_relative_z_error']:.3e}"),('Pole reversal B relative error',f"{results['pole_reversal_relative_B_error']:.3e}"),('Normalized div(B) residual',f"{results['divergence_normalized']:.3e}")]
rows=[[P('Diagnostic','AHeader'),P('Computed value','AHeader')]]+[[P(k,'ACell'),P(v,'ACell')] for k,v in data]
t=Table(rows,colWidths=[.56*W,.44*W],repeatRows=1);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F3F7FA')]),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
story +=[t,P('Framework gates (if officially executed)','ASub')]
story +=[P(ledger_text,'ABody')]
story +=[P('A083-v0.2.0 adds independently executable Python FP64, pybind C++ FP64 and native Intel Arc DD32 scientific field kernels. Framework G10 requires verified execution plus matching input identity and preregistered numerical tolerance. GPU availability or a device probe alone is insufficient. No empirical SST validation is claimed.','ABody')]
story +=[P('Input hash and model identity','ASub'),P('Config SHA-256: <font face="'+fregular+'">'+results['input_config_sha256']+'</font>','ASmall'),P('CPU source SHA-256: '+results['cpu_source_sha256'],'ASmall')]
story +=[P('Outstanding scientific and engineering gates','ASub'),P('No measured levitation heights or thermal/laser trajectories. No rotational or dynamical stability certification. No thermal susceptibility model. No independent SST force law. Native Intel SYCL DD32 source is packaged; only actual hardware execution can close the GPU lane. No automatic FP32 fallback is permitted. The PDF Visualizer-style export was rendered locally with ReportLab because no callable app_07 visualizer runtime was available.','ABody')]

def footer(canv, doc):
 canv.saveState();w,h=A4
 canv.setStrokeColor(line);canv.line(18*mm,15*mm,w-18*mm,15*mm)
 canv.setFont(fregular,7);canv.setFillColor(muted);canv.drawString(18*mm,11*mm,'A083-v0.2.0 • synthetic magnetostatics • not SST validation')
 canv.drawRightString(w-18*mm,11*mm,str(doc.page));canv.restoreState()

doc.build(story,onFirstPage=footer,onLaterPages=footer)
manifest={'schema':'A083-VISUALIZER-ASSET-MANIFEST-1','integration':'standalone_pdf_export; no app_07 runtime invoked','pdf_name':pdf.name,'evidence_class':'synthetic_control','source_results':'reference/REFERENCE_RESULTS.json','figure_paths':[str(p.relative_to(OUT)) for p in sorted((ref/'figures').glob('*.png'))],'data_paths':[str(p.relative_to(OUT)) for p in sorted(ref.glob('*.csv'))]}
(OUT/'PDF_VISUALIZER_INPUT_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
print('PDF',pdf,pdf.stat().st_size,'bytes')
