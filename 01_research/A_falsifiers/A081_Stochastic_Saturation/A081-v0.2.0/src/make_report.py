"""Reproducible pre-run technical scientific report; no invented empirical outcomes."""
from pathlib import Path
import json
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, KeepTogether, PageBreak
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import cm

ROOT=Path(__file__).resolve().parents[1]

def main():
    cfg=json.loads((ROOT/'configs/pilot.json').read_text())
    pins=json.loads((ROOT/'configs/PROVENANCE_PINS.json').read_text())
    out=ROOT/'SST_Stochastic_Saturation_v0.2.0-outputs'
    out.mkdir(exist_ok=True)
    fn=out/'SST_Stochastic_Saturation_v0.2.0_FALSIFIER_REPORT.pdf'
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='SSTTitle',parent=styles['Title'],fontName='Helvetica-Bold',fontSize=18,leading=21,textColor=colors.HexColor('#183C57'),spaceAfter=9))
    styles.add(ParagraphStyle(name='SSTHead',parent=styles['Heading2'],spaceBefore=11,spaceAfter=5,fontSize=11,leading=14,textColor=colors.HexColor('#183C57')))
    styles.add(ParagraphStyle(name='SSTBody',parent=styles['BodyText'],fontSize=9.2,leading=13,spaceAfter=6))
    styles.add(ParagraphStyle(name='SSTSm',parent=styles['BodyText'],fontSize=8.1,leading=11,spaceAfter=4))
    P=lambda x,style='SSTBody':Paragraph(x,styles[style])
    story=[P('SST Stochastic Saturation Falsifier v0.2.0','SSTTitle'),
           P('Scientific protocol and executable bridge | 31 October 2026','SSTSm'),
           P('<b>Release status:</b> DEVELOPMENT / PRE-RUN. Eight local software tests pass. The pinned A075 source tree, physical Intel Arc and NVIDIA CUDA devices are unavailable in this execution environment. <b>No Euler GPU run or physical falsification is claimed.</b>'),
           P('1. Claim, source and falsification criterion','SSTHead'),
           P('Original empirical finding: O\'Hara et al. (2026) report repeated binary-contact triboelectric charging with charge saturation. This work proposes to test only the <b>functional form</b> of saturation for a different, explicitly defined observable in ideal-fluid simulations. The article does not predict an Euler material-vortex relaxation law.'),
           P('Candidate: <b>Q(t) = Q_sat [1 - exp(-t / tau)]</b>; t0 = 0 and tau &gt; 0. Observable: <b>Q(t) = [L_markers(t) - L_markers(0)] / L_markers(0)</b>, a dimensionless change in the polygon length of a passively advected tracer loop initialized along a verified Ruban trefoil. This is neither electric charge nor Kelvin circulation.'),
           P('Null hypotheses: there is no uniquely supported exponential saturation under the fixed model and there is no universal relaxation rate independent of geometry/resolution. Competing zero, linear, quadratic and exponential fits are compared on early-time training versus chronological held-out data, with corrected Akaike information criterion (AICc).'),
           P('2. Pinning and solver configuration','SSTHead'),
           P('Euler Trajectory Resolution Generator <b>v0.4.0</b> provides a source-pinned A075 Gaussian-core periodic 3D Euler field and integrated tracer trajectories. The exact SHA256 hashes of its source files, the A075 Euler and Ruban source files, and the generator\'s Framework bootstrap are asserted in <b>configs/PROVENANCE_PINS.json</b>. The generator verifies the complete frozen <b>Framework v1.1.2 runtime (163 source files)</b> before GPU execution. This package reuses its Framework backend parity function and does not modify those sources.'),
           P('The Ruban trefoil is loaded from the pinned A075 source-defined PRIMARY input, with minor torus radius 77/500 in declared solver length units. It is not substituted by the analytic T(2,3) torus-knot formula from the former standalone pilot.'),
           P('Both scientific backends must use matched seed geometry, numerical grid, final solver time, time step, and marker indices. Python/NumPy full-Euler RK4 is the reference, paired with either Intel Arc XPU (upstream GPU runner) or NVIDIA CUDA (wrapper using upstream TorchField RK4). No device probe or CPU-test mode counts as GPU execution.'),
           P('3. Precision and model limitations','SSTHead'),
           P('The current upstream GPU solver evolves the Euler velocity field using FP32/complex64 FFT (fast Fourier transform). DD32 (two-component compensated FP32) may be used for tracer coordinate accumulation, not the Euler field. The CUDA wrapper retains the same limitation. A separate native FP64 Euler validation is not supplied here.'),
           P('The trajectories are passive tracer curves, not proven material vortex-tube centerlines or transported vorticity boundaries. A spectral Euler solution and two-backend agreement do not by themselves establish topology preservation, stability, recurrence statistics or a physical SST Swirl Clock.'),
           PageBreak(),
           P('4. Formal validation matrix','SSTHead')]
    data=[['Gate','Technical / scientific requirement','Local status']]+[
      ['G0','Pinned generator, Framework, A075 and Ruban seed hashes','NOT_EXECUTED'],
      ['G1','Actual Python/NumPy spectral Euler advancement','NOT_EXECUTED'],
      ['G2','Actual Arc XPU or NVIDIA CUDA full GPU advancement','NOT_EXECUTED'],
      ['G3','Framework parity relative L2 &lt;= 0.05, same time/data','NOT_EXECUTED'],
      ['G4','Relative field energy drift &lt;= 0.02 on both paths','NOT_EXECUTED'],
      ['G5','Independent spatial, temporal, core and box ladders','NOT_EXECUTED'],
      ['G6','At least three distinguishable nonlocal re-encounters','NOT_EVALUABLE'],
      ['G7','Material-core tracking, isotopy and circulation controls','NOT_EXECUTED'],
      ['G8','Official Framework FREEZE/BASIC/FULL/CERTIFY','NOT_EXECUTED']]
    tab=Table([[P(c,'SSTSm') for c in row] for row in data],colWidths=[1.6*cm,11.0*cm,4.4*cm],repeatRows=1)
    tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EAF0F4')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F6F8FB')]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),0.5,colors.grey)]))
    story.append(tab)
    nominal=(77/500)*cfg['grid']/cfg['box_length']
    story.extend([Spacer(1,10),P('5. Resolution and numerical prerequisites','SSTHead'),
       P(f'Baseline smoke settings: grid N={cfg["grid"]}, box L={cfg["box_length"]}, solver t_final={cfg["final_time"]}, dt={cfg["dt"]}, {cfg["markers"]} markers, seed {cfg["seed"]}. For the Ruban minor radius r=77/500=0.154, the nominal r / dx is only <b>{nominal:.4f}</b> cells at N=32. With two-thirds de-aliasing, the effective spectral-cell count is <b>{2*nominal/3:.4f}</b>. These values are too small for resolved physical-core claims.'),
       P('For a nominal four cells per minor radius at unchanged L=10, N must be at least 260. Four retained-spectral cells require N &gt;= 390 (with an even grid). These are screening limits, not proof of convergence; core-deposition width is a separate model parameter.'),
       P('6. Reproduction on the target Windows machine','SSTHead'),
       P('Set <b>SST_EULER_GENERATOR</b> to the installed v0.4.0 generator root and <b>SST_A075_ROOT</b> to the pinned A075 source version, then run <b>python -m pytest -q tests</b>, followed by <b>run_all.cmd arc</b> or <b>run_all.cmd cuda</b>. The wrapper refuses missing GPU, source drift, cross-device fallback or mismatched run artifacts. Outputs use an immutable timestamped root with separate reference/GPU logs and machine-readable gates.'),
       P('7. Stop conditions and interpretation','SSTHead'),
       P('A failed source hash or missing A075 primary seed blocks the entire run. Failure of a GPU scientific execution blocks the 2-backend claim. Failed backend parity prevents model inference. A non-evaluated event gate prevents a claim about repeated interactions. Exponential model selection requires AICc superiority over alternatives and lower held-out RMSE, but even a statistical pass without spatial, temporal and material-core gates is not physical certification.'),
       P('The Hamiltonian character of unforced Euler dynamics makes a universal irreversible attractor especially suspect. Observable-specific saturation is not forbidden, but does not imply damping or exchange of conserved filament circulation.'),
       P('8. References (copy-ready LaTeX bibliography)','SSTHead'),
       P(r'\\bibitem{OHara2026} T. F. O\'Hara, A. C. Barnes, J. W. E. Drewitt, N. C. Dawes and K. L. Aplin (2026), "It takes two to tribo: Stochastic charge evolution in repeated binary collisions of acoustically levitated particles," Physical Review E 114, 045409, DOI: 10.1103/p9zp-hf26.','SSTSm'),
       P(r'\\bibitem{Thomson1869} W. Thomson (Lord Kelvin) (1869), "On Vortex Motion," Transactions of the Royal Society of Edinburgh 25, 217-260.','SSTSm'),
       P(r'\\bibitem{Azzalini1985} A. Azzalini (1985), "A Class of Distributions Which Includes the Normal Ones," Scandinavian Journal of Statistics 12, 171-178.','SSTSm')])
    def footer(c,doc):
        c.setFillColor(colors.grey);c.setFont('Helvetica',8)
        c.drawString(1.7*cm,1*cm,'SST v0.2.0 | Development only | No scientific backend PASS')
        c.drawRightString(19.3*cm,1*cm,str(doc.page))
    SimpleDocTemplate(str(fn),pagesize=(21*cm,29.7*cm),rightMargin=1.7*cm,leftMargin=1.7*cm,topMargin=1.6*cm,bottomMargin=1.7*cm).build(story,onFirstPage=footer,onLaterPages=footer)
    print(fn)
if __name__=='__main__':main()
