"""Create the reproducible v0.2.4 gatepatch release PDF (no Euler work)."""
from pathlib import Path
import json,sys
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_LEFT

BASE=Path(__file__).resolve().parents[1]
STATUS=json.loads((BASE/'docs'/'RELEASE_VALIDATION.json').read_text())


def build_report(target):
    target=Path(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='small_a081',parent=styles['BodyText'],fontSize=9.2,leading=13,spaceAfter=7))
    styles.add(ParagraphStyle(name='little_a081',parent=styles['BodyText'],fontSize=7.8,leading=11,spaceAfter=4))
    H=colors.HexColor('#17324d')
    flow=[Paragraph('A081-v0.2.4  |  G5 Gatepatch',styles['Title']),
          Paragraph('Stochastic Saturation Falsifier - release and audit record',styles['Heading2']),
          Spacer(1,7),
          Paragraph('<b>Release:</b> 12 November 2026  |  <b>Scientific status:</b> UNRESOLVED',styles['small_a081']),
          Paragraph('<b>Scope.</b> Repair the temporal convergence-gate orientation and re-evaluate archived Euler evidence. No change to either scientific solver, the Ruban seed, or the underlying trajectory observable.',styles['small_a081']),
          Paragraph('1. Corrected temporal gate',styles['Heading2']),
          Paragraph('The time step keys were sorted fine-to-coarse: 0.001, 0.002, 0.003 (model time units). v0.2.3 applied the spatial coarse-to-fine criterion to this reversed ordering. v0.2.4 compares the fine pair against the coarse pair, retaining the pre-existing relative 5% screen.',styles['small_a081']),
          Paragraph('Fine-pair discrepancy: ||Q(0.001)-Q(0.002)||_inf; coarse-pair discrepancy: ||Q(0.002)-Q(0.003)||_inf. Passing requires fine &lt;= coarse and a relative fine-pair error &lt;= 0.05.',styles['small_a081']),
          Paragraph('2. Verified reanalysis of v0.2.3 results',styles['Heading2'])]
    rows=[['Numerical gate','Python reference','Intel Arc A770'],
          ['Temporal Q screen','SCREEN_PASS','SCREEN_PASS'],
          ['Spatial Q screen','NOT_RESOLVED','NOT_RESOLVED'],
          ['Core sensitivity','RECORDED','RECORDED'],
          ['Box sensitivity','RECORDED','RECORDED']]
    tab=Table(rows,colWidths=[5.5*cm,5.3*cm,5.3*cm])
    tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),H),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),9),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#d3dce3')),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8)]))
    flow+=[tab,Spacer(1,12),Paragraph('A prior completed convergence run contributed 18 SHA-256 verified backend artifacts. The original v0.2.3 ZIP, solver data and gates are unmodified. The offline review creates its own A081-v0.2.4 ZIP with a new manifest and audit PDF.',styles['small_a081']),
           Paragraph('<b>G5 remains NOT_QUALIFIED.</b> Inadequate spectral resolution of the core still blocks spatial qualification. Temporal SCREEN_PASS is only an engineering check, not a convergence-order proof.',styles['small_a081']),
           PageBreak(),Paragraph('3. Validation boundaries',styles['Heading2'])]
    rows2=[['Gate group','Disposition'],
           ['G0-G4','Historical v0.2.3 result; no new v0.2.4 solver validation'],
           ['G5','Temporal SCREEN_PASS both; spatial NOT_RESOLVED; overall NOT_QUALIFIED'],
           ['G6','No sufficient nonlocal interaction events'],
           ['G7','Material vorticity transport NOT_EXECUTED'],
           ['G8','Official Canonical Framework certification NOT_EXECUTED'],
           ['G9','Physical exponential-saturation falsification NOT_EVALUABLE']]
    tab2=Table(rows2,colWidths=[3.2*cm,12.9*cm])
    tab2.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),H),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8.7),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#d3dce3')),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8)]))
    flow.extend([tab2,Spacer(1,14),Paragraph('4. Reproduction',styles['Heading2']),
        Paragraph('Software tests (Linux builder): 32/32 PASS. Windows and hardware-specific verification must be repeated on the research workstation. The prior complete A081-v0.2.3 archive and its .zip.sha256 sidecar are required for the offline reanalysis.',styles['small_a081']),
        Paragraph('Run from A081-v0.2.4:',styles['small_a081']),
        Paragraph('<font name="Courier" size="8">python -m pytest -q tests</font>',styles['little_a081']),
        Paragraph('<font name="Courier" size="8">python -m src.gate_recheck --archive &quot;..\\A081-v0.2.3_outputs\\A081-v0.2.3-20261112T083817451370Z.zip&quot;</font>',styles['little_a081']),
        Paragraph('Output: ../A081-v0.2.4_outputs/A081-v0.2.4-&lt;run-ID&gt;.zip and adjacent .zip.sha256. The output contains only the audited G5 reanalysis, not duplicates of original large raw trajectory files.',styles['small_a081']),
        Paragraph('5. Pinned science dependencies',styles['Heading2']),
        Paragraph('Euler Trajectory Generator v0.4.0; Canonical Framework v1.1.2; Ruban Trefoil T(2,3) from A075-v0.2.9. Source trees and numerical model units are not silently modified, substituted or treated as SI-calibrated.',styles['small_a081']),
        Paragraph('Reference: T. F. O\'Hara et al. (2026), "It takes two to tribo: Stochastic charge evolution in repeated binary collisions of acoustically levitated particles," Physical Review E 114, 045409; DOI 10.1103/p9zp-hf26.',styles['little_a081'])])
    def decorate(canvas,doc):
        canvas.setStrokeColor(H);canvas.setLineWidth(.4)
        canvas.line(1.8*cm,1.5*cm,19.2*cm,1.5*cm)
        canvas.setFillColor(colors.grey);canvas.setFont('Helvetica',7.5)
        canvas.drawString(1.8*cm,1.12*cm,'A081-v0.2.4  |  verified gatepatch, not physical certification')
        canvas.drawRightString(19.2*cm,1.12*cm,str(doc.page))
    SimpleDocTemplate(str(target),pagesize=(21*cm,29.7*cm),leftMargin=1.8*cm,rightMargin=1.8*cm,topMargin=1.8*cm,bottomMargin=1.8*cm).build(flow,onFirstPage=decorate,onLaterPages=decorate)
    return target

if __name__=='__main__':
    result=Path(sys.argv[1]) if len(sys.argv)>1 else BASE/'docs'/'A081-v0.2.4_RELEASE_REPORT.pdf'
    print(build_report(result))
