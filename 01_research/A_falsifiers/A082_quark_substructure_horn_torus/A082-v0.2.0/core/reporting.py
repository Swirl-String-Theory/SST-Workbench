"""Human-readable scientific PDF: no false promotion of numerical or physical gates."""
from __future__ import annotations
from html import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether

def write_pdf(path,ledger,details,provenance):
    st=getSampleStyleSheet();st.add(ParagraphStyle(name='TinyA082',parent=st['BodyText'],fontSize=8,leading=10.5,spaceAfter=2))
    st.add(ParagraphStyle(name='SmallTitleA082',parent=st['Heading2'],spaceBefore=6,spaceAfter=3))
    normal=st['BodyText']; small=st['TinyA082']; title=st['Title']
    doc=SimpleDocTemplate(str(path),pagesize=A4,leftMargin=19*mm,rightMargin=19*mm,topMargin=17*mm,bottomMargin=17*mm)
    flow=[]
    def h(s):flow.append(Paragraph(escape(s),st['SmallTitleA082']))
    def p(s,style=normal):flow.append(Paragraph(s,style));flow.append(Spacer(1,2))
    flow.append(Paragraph('A082 v0.2.0',title))
    p('Quark Substructure &amp; Horn-Torus Scale - scientific falsification protocol',st['Heading2'])
    p('<b>DEVELOPMENT / NO PHYSICAL QUARK CONCLUSION</b> | Canonical Framework 1.1.2 | Euler Trajectory Generator 0.4.0 | Ruban A075 pinned provider')
    h('Research question and scope')
    p('Can a knotted, finite-core Euler-vorticity structure at a geometric scale near 10^-15 m support an effectively pointlike quark response near 10^-20 m? This report tests geometry, numerical Euler dynamics and a mathematical conservation-current candidate; it cannot infer a physical quark response until an independent gauge-consistent coupling is derived.')
    h('Separated structural hypotheses')
    p('<b>H1:</b> a hadronic horn-torus-like environment with a nominal outer radius of 10^-15 m. '
      '<b>H2:</b> finite-core knotted Euler-vorticity structures, with Ruban trefoil as a dynamical calibration seed, not a quark identification. '
      '<b>H3:</b> a potentially localized interaction current which may be spatially distinct from the hydrodynamic envelope. '
      '<b>H4:</b> a collider response, unavailable until H3 is physically derived.')
    h('Preregistered gate outcomes')
    rows=[[Paragraph('<b>Gate</b>',small),Paragraph('<b>Status</b>',small),Paragraph('<b>Scientific interpretation</b>',small)]]
    for r in ledger.get('records',[]):
        reason=r.get('reason','');reason=(reason[:360]+' ...') if len(reason)>360 else reason
        rows.append([Paragraph(escape(r['gate_id']),small),Paragraph(escape(r['status']),small),Paragraph(escape(reason),small)])
    tab=Table(rows,colWidths=[16*mm,40*mm,114*mm],repeatRows=1,hAlign='LEFT')
    tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DEE8F2')),
      ('LINEBELOW',(0,0),(-1,0),.75,colors.HexColor('#6E8092')),
      ('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#C3CDD5')),
      ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),
      ('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
    flow.append(tab)
    h('Controls and numerical evidence')
    for label,key in [('Ring J0 maximum absolute error','ring_max_abs_error'),
                      ('Numerically resolved maximum wave number (1/m)','q_max_resolved_m_inv'),
                      ('Target wave number (1/m)','q_target_m_inv'),
                      ('3D grid points/axis for direct target resolution','direct_grid_n_per_axis'),
                      ('Canonical core radius / envelope radius','core_over_envelope'),
                      ('Mathematical continuity normalized residual','continuity_normalized_residual')]:
        p('<b>'+label+':</b> '+escape(str(details.get('continuity_control',{}).get('dimensionless_max_residual','not measured') if key=='continuity_normalized_residual' else details.get(key,'not measured'))),small)
    flow.append(PageBreak())
    h('G4 - source-locked full-field Euler campaign')
    p('Independent spatial, temporal, core-profile, and perturbation ladders evolve the entire periodic spectral Euler velocity field. RK4 (fourth-order Runge-Kutta) advances each full field. The same absolute code-time end point is used across each ladder; SI conversion uses t_SI = t_code L_unit/U_unit. The original A075 euler3d.py and ruban.py SHA-256 pins and Ruban seed file are mandatory; no synthetic seed fallback is allowed.')
    p('The reference solve records total energy, helicity, enstrophy, spectral incompressibility, passive-centreline length, chord dispersion, curvature proxy, translation and best-fit rigid-motion-free deformation. A passive marker does not establish a material finite-core boundary; conserved circulation and knot isotopy are not independently verified. Neither visually small drift nor a low-resolution refinement ratio implies a restoring force or a stable quark.')
    e=details.get('euler_campaign',{});p('<b>Euler campaign:</b> '+escape(str(e.get('overall','NOT_EXECUTED'))),small)
    for typ in ('spatial_screen','temporal_screen'):
        d=e.get(typ,{})
        if d:p('<b>'+typ+':</b> '+escape(str({k:v for k,v in d.items() if k not in ('not_certified',)})),small)
    h('G5-G6 - genuinely independent GPU evolution')
    p('The GPU scientific backend uses a separately implemented torch complex128/float64 spectral RK4 Euler solver. It is only counted when a real NVIDIA CUDA or Intel XPU device completes complex128 FFT and the complete time evolution. CPU tensor emulation or FP32-only FFT cannot count as independent GPU evidence. Grid-matched full Fourier-state and passive-marker errors must be compared with the Python/NumPy/SciPy baseline before any numerical parity pass.')
    gpu=details.get('gpu_euler',{});p('<b>Actual GPU result:</b> '+escape(str({k:v for k,v in gpu.items() if k not in ('source_hashes',)})),small)
    h('G7 - candidate continuity current (mathematics only)')
    p('For a prescribed passive scalar rho_q and incompressible Euler velocity v, '
      'partial_t rho_q + div(rho_q v) = 0 and J_q = rho_q v. This is an exactly testable conservation construction with rho_q in C/m^3 and J_q in A/m^2. '
      'It is NOT derived from Euler vorticity or a color/electroweak gauge theory. An arbitrary microscopic response width must never be fitted to collider bounds and called a prediction.')
    c=details.get('continuity_control',{})
    p('<b>Continuity control:</b> '+escape(str({k:v for k,v in c.items() if k not in ('schema',)})),small)
    h('Falsification boundaries and next experiment')
    p('G1 rejects ONLY a literal finite core placed inside a smaller envelope, or the unregularized horn cusp when strict smoothness is assumed. It does not reject an environment and a localized interaction as separate fields. G3 checks a particular discrete quadrature and does not establish collider compositeness. G4 qualification requires effective core resolution and separate temporal/spatial convergence, material-tube checks and unperturbed/perturbed evolution. G8 remains UNRESOLVED without a derived gauge current and actual collider likelihood.')
    h('Provenance and reproducibility')
    p('Framework v1.1.2 files are checked against the immutable runtime SHA-256 manifest before execution. The Euler v0.4.0 adapter refuses mismatching A075 solver hashes and missing Ruban geometry. The current Workbench catalog index must be checked locally before admitting provisional ID A082. Per-run outputs and source manifests are SHA-256 recorded and saved without overwriting earlier runs.')
    h('References')
    p('H. Helmholtz (1858), On Integrals of the Hydrodynamical Equations which Express Vortex-motion, Journal fur die reine und angewandte Mathematik 55, 25-55. '
      'P. G. Saffman (1992), Vortex Dynamics, Cambridge University Press, DOI 10.1017/CBO9780511624063. '
      'ZEUS Collaboration (2016), Limits on the effective quark radius from inclusive ep scattering at HERA, Physics Letters B 757, 468-472, DOI 10.1016/j.physletb.2016.04.007. '
      '',small)
    doc.build(flow)
