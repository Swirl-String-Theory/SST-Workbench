from pathlib import Path
import json
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib import colors
from reportlab.lib.units import cm

root=Path(__file__).resolve().parents[1]
out=root/'SST_Stochastic_Saturation_v0.1.0-outputs'
led=json.loads((out/'pilot_N96'/'result_ledger.json').read_text())
low=json.loads((out/'preflight_N48'/'result_ledger.json').read_text())
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='HeadSmallCustom',parent=styles['Heading2'],spaceBefore=13,spaceAfter=6,textColor=colors.HexColor('#16466e')))
styles['Normal'].leading=14
p=lambda s,style='Normal': Paragraph(s,styles[style])
path=out/'SST_Stochastic_Saturation_v0.1.0_FALSIFIER_REPORT.pdf'
doc=SimpleDocTemplate(str(path),pagesize=(21*cm,29.7*cm),rightMargin=1.65*cm,leftMargin=1.65*cm,topMargin=1.45*cm,bottomMargin=1.5*cm)
story=[]
story.extend([p('SST Stochastic Saturation Falsifier v0.1.0','Title'),p('Evidence-first standalone pilot | 30 October 2026','Italic'),Spacer(1,10)])
story.extend([p('<b>Status:</b> '+led['status']),p('<b>Scientific status:</b> INCONCLUSIVE. No full finite-core Euler solution, no repeated-event observation, and spatial/energy quality gates not closed.'),Spacer(1,9)])
story.append(p('1. Source and falsifiable claim','HeadSmallCustom'))
story.append(p('Source: O\'Hara et al. (2026), Physical Review E 114, 045409, DOI 10.1103/p9zp-hf26. In their experiment, electric charge fits a condenser-type saturation curve. This package tests a new, explicitly hypothetical transfer of that functional form to filament geometry; it does not simulate triboelectric charge.'))
story.append(p('<b>Candidate model:</b> Q(t) = Q_sat [1 - exp(-(t - t0)/tau)], with t0 = 0 fixed, tau &gt; 0.'))
story.append(p('<b>Primary observable:</b> Q(t) = [L_primary(t) - L_primary(0)] / L_primary(0); dimensionless. Primary filament is the trefoil in the coupled case. Negative Q denotes contraction. No use of Q as circulation or physical charge.'))
story.append(p('2. Solver and assumptions','HeadSmallCustom'))
story.append(p('Regularized Biot-Savart midpoint segments; RK4 time stepping; closed circular ring and T(2,3) torus knot; optional co-axial second ring with full symmetric mutual velocity coupling. Rosenhead-Moore smoothing has a fixed radius a/R_ref = 0.125. Nondimensional units: R_ref = Gamma_ref = 1, time R_ref^2/Gamma_ref. This is a regularized filament model, not a spatially resolved vortex core or proven solution of classical Euler. No viscosity, external forcing, imposed damping, or reconnection rule is added.'))
story.append(p('3. Model selection and numerical gates','HeadSmallCustom'))
story.append(p('Train on the first 75% of time samples; reserve the final 25% for chronological validation. Compare zero, linear, quadratic and fixed-onset exponential models by AICc (corrected Akaike Information Criterion) and holdout RMSE (root mean squared error). Exponential support requires a 6-point AICc advantage, better holdout RMSE, at least 90% modeled saturation within the window, and minimum |Q_sat| of 0.003. These are preselected engineering gates, not formal p-values.'))
cols=[['Gate','Result']]+[[k, v] for k,v in led['gates'].items()]
t=Table([[p(str(k),'BodyText'),p(str(v),'BodyText')] for k,v in cols],colWidths=[8.1*cm,9.4*cm],repeatRows=1,hAlign='LEFT')
t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e2edf5')),('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f6f8fb')]),('BOTTOMPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5)]))
story.append(t)
story.append(PageBreak())
story.append(p('4. Observed numerical results','HeadSmallCustom'))
headers=['Scenario','Final Q','Max |delta E|/|E0|','Best AICc']
rows=[headers]
for scenario,data in led['results'].items():
    rows.append([scenario, f"{data['final_Q']:+.5f}",f"{data['conservation']['relative_energy_drift']:.4f}",data['fit']['best_train_aicc']])
tr=Table(rows,colWidths=[4.0*cm,3*cm,5*cm,4*cm],hAlign='LEFT')
tr.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e2edf5')),('GRID',(0,0),(-1,-1),.3,colors.grey),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
story.append(tr)
story.append(Spacer(1,7))
checks=led['checks']
story.append(p(f"<b>Coupled case resolution:</b> N = 96 versus N = 144: normalized trace difference {checks['spatial_relative_trace_error']:.3%} (threshold 5%). Dt versus dt/2: normalized trace difference {checks['temporal_relative_trace_error']:.3e} (threshold 3%). The ring-only check keeps its geometry and the trefoil-only case differs from the coupled pair."))
story.append(p(f"<b>Conservation:</b> paired N=96 run relative regularized energy drift {led['results']['coupled']['conservation']['relative_energy_drift']:.3%}, versus threshold 2%; impulse drift {led['results']['coupled']['conservation']['relative_impulse_drift']:.3%}, versus 2%. No strong scientific inference is allowed after these gate failures."))
img=Image(str(out/'pilot_N96'/'pilot_diagnostics.png'),width=16.9*cm,height=15.0*cm)
story.append(img)
story.append(PageBreak())
story.append(p('5. Interpretation and falsification boundary','HeadSmallCustom'))
story.append(p('The coupled geometry first contracts and subsequently extends (Q changes sign), which conflicts with a single monotonic fixed-onset exponential for this observable in this simulation window. A quadratic model scores best among the tested candidates, but this is an empirical local fit, not an established dynamical law. The higher-resolution results reproduce the qualitative pattern without spatial convergence to the predetermined threshold. No resolved collision/re-encounter sequence was observed (event count 0).'))
story.append(p('A fit to the proposed law could not by itself demonstrate irreversible equilibration, physical charge transfer, particle identity, or topological stabilization. Since the original source experiment is dissipative and externally driven, its relaxation rate tau must not be imported as an Euler parameter.'))
story.append(p('6. Minimal upgrade sequence','HeadSmallCustom'))
story.append(p('G0: reproduce ring-translation sign, intact loop topology and constant prescribed circulation. G1: replace the fixed-width regularization by a validated finite-core Euler vorticity field and provide its conserved quantities. G2: reduce energy and impulse defects. G3: spatial and temporal convergence independently at the same physical final time. G4: add repeatable near-encounters or provide a NOT_EVALUABLE result. G5: fit the exponential without target leakage, compare against linear/quadratic/oscillatory alternatives and evaluate withheld late data. G6: test perturbations and initial geometry variants. Only after G1-G6 can a physical Euler-sector conclusion be considered.'))
story.append(p('7. References','HeadSmallCustom'))
for item in [
 'T. F. O\'Hara et al. (2026), It takes two to tribo, Physical Review E 114, 045409, doi:10.1103/p9zp-hf26.',
 'D. D. Holm, M. Nitsche and V. Putkaradze (2006), Euler-alpha and vortex blob regularization of vortex filament and vortex sheet motion, Journal of Fluid Mechanics 555, 149-176, doi:10.1017/S0022112006008846.',
 'A. Azzalini (1985), A class of distributions which includes the normal ones, Scandinavian Journal of Statistics 12, 171-178.',
 'W. Thomson (Lord Kelvin) (1869), On vortex motion, Transactions of the Royal Society of Edinburgh 25, 217-260.'
]: story.append(p(item))

footer=lambda canvas,doc: (canvas.setFont('Helvetica',8),canvas.setFillColor(colors.grey),canvas.drawString(1.65*cm,1.0*cm,'SST numerical falsifier - MODEL PILOT - NOT A FULL EULER CERTIFICATION'),canvas.drawRightString(19.3*cm,1.0*cm,str(doc.page)))
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(path)
