"""A083-v0.3.0: visual-diagnostic PDF (ReportLab, not app_07 binary)."""
from __future__ import annotations
from pathlib import Path
import json
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle,Image,KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT.parent/'A083-v0.3.0-outputs'/'photothermal'
DEST=ROOT.parent/'A083-v0.3.0_PDF_Visualizer_Diagnostic.pdf'

def make(out=None):
    output=Path(out or DEST)
    if not (DATA/'PHOTOTHERMAL_RESULTS.json').is_file():
        from tools.run_photothermal import main
        main()
    r=json.loads((DATA/'PHOTOTHERMAL_RESULTS.json').read_text())
    doc=SimpleDocTemplate(str(output),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=48,bottomMargin=48,
                          title='A083-v0.3.0 - Photothermal Optical Control numerical diagnostic')
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='T2',parent=styles['Title'],fontSize=19,leading=24,spaceAfter=10,textColor=colors.HexColor('#162e44')))
    styles.add(ParagraphStyle(name='H2small',parent=styles['Heading2'],fontSize=13,leading=16,spaceBefore=12,textColor=colors.HexColor('#174561')))
    styles.add(ParagraphStyle(name='Warn2',parent=styles['Normal'],fontSize=9,leading=13,textColor=colors.HexColor('#8c4432'),spaceBefore=9,spaceAfter=8))
    styles.add(ParagraphStyle(name='Normal2',parent=styles['Normal'],fontSize=9.3,leading=14,spaceAfter=8))
    sty=styles
    story=[]
    def title(t):story.append(Paragraph(t,sty['T2']))
    def h(t):story.append(Paragraph(t,sty['H2small']))
    def p(t,cls='Normal2'):story.append(Paragraph(t,sty[cls]))
    def im(name):
        path=DATA/name
        if not path.is_file():return
        image=Image(str(path));aspect=image.imageHeight/image.imageWidth
        image.drawWidth=490;image.drawHeight=490*aspect
        if image.drawHeight>235:
            image.drawHeight=235;image.drawWidth=235/aspect
        story.append(image)
    def tbl(rows,widths=[240,240]):
        t=Table([[Paragraph(str(x),sty['Normal2']) for x in row] for row in rows],colWidths=widths,hAlign='LEFT',repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#17344d')),
            ('TEXTCOLOR',(0,0),(-1,0),colors.white),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.whitesmoke,colors.white]),
            ('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,-1),(-1,-1),0.4,colors.lightgrey)]))
        # Header is Paragraph white overridden by table style may not propagate: keep simple header via text font.
        story.append(t)
    def new():story.append(PageBreak())
    title('A083-v0.3.0 - Photothermal Optical Control')
    p('Framework v1.1.2 | synthetic magneto-optical reference | generated from recorded Python numerical output')
    p('<b>STATUS: SYNTHETIC CONTROL ONLY.</b> No material calibration, no experimental graphite run, no SST constitutive force law. Intel Arc GPU results are not claimed unless the target-machine Framework ledger proves execution.','Warn2')
    h('Declared numerical experiment')
    tbl([['Quantity','Model value'],
      ['Field array','2 x 2 cuboid chessboard; 3.0 mm edge, 0.1 mm gap'],
      ['Graphite plate','2.0 x 2.0 x 0.05 mm; 2200 kg/m3'],
      ['Laser','8 mW, 65% absorptance, 0.32 mm spot; on 2-55 ms'],
      ['Heat','11 x 11 cells, 50 microsecond step, 80 ms final'],
      ['Susceptibility','Synthetic linear anisotropic chi(T)'],
      ['Mechanical response','6 generalized coordinates, cold Hessian approximation'],
      ['Cold equilibrium',f"{r['equilibrium_height_m']*1e3:.6f} mm"],
      ['Absorption during illumination',f"{r['laser_absorbed_while_on_W']*1e3:.3f} mW"],
      ['Thermal maximum (all recorded checkpoints)',f"{r['max_deltaT_over_transient_K']:.6f} K"],
      ['Heat-balance residual',f"{r['thermal_energy_relative_error']:.3e}"]])
    p('Model validity: the short trajectory is not evidence of six-degree-of-freedom stability. The cold Hessian contains a negative yaw eigenvalue. Numerical parameters are illustrative, not fitted to Kobayashi-Abe measurements.')
    new()
    title('Heat diffusion and laser absorption')
    p('Prescribed Gaussian beam in plate coordinates. Heat equation includes in-plane finite-volume transport, zero flux through the plate edges, and linear heat loss to the environment.')
    im('temperature_map.png');im('temperature_history.png')
    new()
    title('Magnetic force and torque')
    p('Krachts- en koppelrespons berekend uit de lokale temperatuurafhankelijke anisotrope susceptibiliteit en afgeleiden van de magnetische energie, bij vaste lokale temperatuur.')
    im('force.png');im('torque.png')
    new()
    title('Short-time motion: six coordinates')
    p('Linearized cold stiffness and specified damping. Center-of-mass displacements, roll, pitch, and yaw are not full nonlinear rigid-body integration; the yaw mode is locally unstable.')
    im('motion_xyz.png');im('rotation.png')
    new()
    title('Falsifier gates, limits and provenance')
    ledgers=list(ROOT.glob('diamagnetic_optical_levitation_v0.3.0-outputs/GATE_LEDGER.json'))
    gates={}
    if ledgers:
        ledger=json.loads(ledgers[-1].read_text())
        gates={x.get('gate_id'):x.get('status') for x in ledger.get('records',[])}
    else:
        gates={'G0':'NOT_RUN','G1':'NOT_RUN','G2':'NOT_RUN','G5':'NOT_RUN','G6':'NOT_RUN','G10':'NOT_RUN','G3':'UNRESOLVED','G8':'UNRESOLVED'}
    tbl([['Gate','Recorded status']]+[[k,v] for k,v in gates.items()])
    h('Key scientific limits')
    p('The demonstration assumes a thin graphite sheet, a phenomenological heat-transfer coefficient, a prescribed optical footprint and linear chi(T). The energy balance applies only to the thermal subsystem. Air flows, radiometric forces, contact-free position sensing, measured chi(T), and a unique SST closure are not included.')
    p('<b>Backend policy:</b> Python or C++ must be compared with a real Intel Arc SYCL DD32 device for dual-path validation. A preflight probe is insufficient. The development build has <b>not</b> executed the native SYCL kernel.')
    h('Source citations')
    p('Kobayashi and Abe, <i>J. Am. Chem. Soc.</i> (2012), doi:10.1021/ja310365k; Fujimoto and Koshino, <i>Phys. Rev. B</i> (2019), doi:10.1103/PhysRevB.100.045405; Ewall-Wice et al., <i>IEEE Trans. Magn.</i> (2019), doi:10.1109/TMAG.2019.2892332.')
    def foot(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.grey)
        canvas.drawString(42,28,'A083 v0.3.0 - synthetic photothermal control; no SST physical validation')
        canvas.drawRightString(A4[0]-42,28,str(doc.page))
    doc.build(story,onFirstPage=foot,onLaterPages=foot)
    print('PDF',output,output.stat().st_size)
    return output
if __name__=='__main__':make()
