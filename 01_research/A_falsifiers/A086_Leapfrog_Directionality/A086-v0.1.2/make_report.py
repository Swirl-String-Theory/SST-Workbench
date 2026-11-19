#!/usr/bin/env python3
"""Human-readable diagnostic PDF for A086, deliberately NOT certification."""
from __future__ import annotations
import argparse,json,os
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle,getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

BOLD='#16334c';MUTED='#596877'
def p(text,style):return Paragraph(escape(text),style)
def create(src,out=None):
    src=Path(src); out=Path(out or src/'FALSIFIER_REPORT.pdf')
    data=json.loads((src/'GATE_LEDGER.json').read_text('utf8'))
    cfg=json.loads((src/'RUN_CONFIG.json').read_text('utf8'))
    sources=json.loads((src/'SOURCES.json').read_text('utf8'))
    normal='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    if os.path.isfile(normal):pdfmetrics.registerFont(TTFont('DejaVu',normal))
    if os.path.isfile(bold):pdfmetrics.registerFont(TTFont('DejaVuBold',bold))
    f='DejaVu' if 'DejaVu' in pdfmetrics.getRegisteredFontNames() else 'Helvetica'
    fb='DejaVuBold' if 'DejaVuBold' in pdfmetrics.getRegisteredFontNames() else 'Helvetica-Bold'
    sty={
      'title':ParagraphStyle('title',fontName=fb,fontSize=19,leading=25,spaceAfter=10,textColor=colors.HexColor(BOLD)),
      'h':ParagraphStyle('h',fontName=fb,fontSize=11,leading=15,spaceBefore=11,spaceAfter=6,textColor=colors.HexColor(BOLD)),
      'body':ParagraphStyle('b',fontName=f,fontSize=8.2,leading=13,spaceAfter=6),
      'cell':ParagraphStyle('c',fontName=f,fontSize=7.1,leading=10),
      'small':ParagraphStyle('s',fontName=f,fontSize=7,leading=10,textColor=colors.HexColor(MUTED))}
    doc=SimpleDocTemplate(str(out),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=44,bottomMargin=45,
                          title=data.get('version','A086')+' - Diagnostic Falsifier Report',author='SST-Workbench')
    content=[]
    content.append(p('A086 | Leapfrogging Directionality',sty['title']))
    content.append(p('Research-only diagnostic · Not certified · Not a demonstration of a fluidic diode',sty['body']))
    content.append(p('1. Research question',sty['h']))
    content.append(p('Can mutual induction of finite-core Euler vortex tubes produce an orientation-dependent material transport asymmetry without solid walls, viscosity or external forcing?',sty['body']))
    content.append(p('2. Physical model and symmetry controls',sty['h']))
    content.append(p('Incompressible, inviscid, unforced periodic 3-D Euler; 2/3-dealiased pseudo-spectral Fourier projection. CPU lane: FP64 RK4; optional verified Euler Generator v0.4.0 shared field/tracer RK4. GPU lane: separate Intel SYCL native DD32 (FP32x2) Euler, if actually executed.',sty['body']))
    content.append(p('A: co-circulating probe from negative z. B: counter-circulating probe from positive z, with unchanged background. C: exact polar spatial mirror of A. D: true reversal from the final state of A, with the complete velocity field negated. The B comparison is actively changed and cannot establish a passive valve.',sty['body']))
    content.append(p('3. Test matrix and observed gates',sty['h']))
    def label(v):
        return {'UNRESOLVED_NO_TRANSMISSION':'NO CROSSING',
                'NOT_EXECUTED':'NOT RUN','MEASURED_DIAGNOSTIC':'MEASURED',
                'NOT_IMPLEMENTED_NATIVE_WORKER_HAS_NO_TRACER_ADVECTION':'NO TRACERS'}.get(v,v)
    rows=[[p(s,sty['cell']) for s in ('Family / pitch','CPU field','Mirror C','Reversal D','Transmission','GPU DD32')]]
    families=data['families']
    for name,entry in families.items():
        g=entry['cpu_gates'];gg=entry['gpu_gates'];status=lambda key: g.get(key,{}).get('status','-') if isinstance(g,dict) else 'NOT_EXECUTED'
        gp=gg.get('G7_NATIVE_INTEL_DD32_EULER',{}).get('status','-') if isinstance(gg,dict) else 'NOT_EXECUTED'
        rows.append([p(name,sty['cell']),p(label(status('G2_EULER_NUMERICS')),sty['cell']),
                     p(label(status('G3_MIRROR_PARITY')),sty['cell']),p(label(status('G4_TIME_REVERSAL')),sty['cell']),
                     p(label(status('G5_DIRECTIONAL_MATERIAL_TRANSMISSION')),sty['cell']),p(label(gp),sty['cell'])])
    tbl=Table(rows,colWidths=[116,65,70,74,125,65],repeatRows=1,hAlign='LEFT')
    tbl.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e9f1f6')),
                            ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.8,colors.HexColor('#9baebc')),
                            ('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#d4dfe7')),
                            ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
                            ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
    content.append(tbl)
    content.append(p('4. Provenance',sty['h']))
    content.append(p('Euler Generator source: '+sources['generator']['status']+'; Framework 1.1.2: '+sources['framework']['status']+'; integrator: '+str(data['generator_execution']),sty['body']))
    content.append(p('Numerical settings: N='+str(cfg['grid'])+', box='+str(cfg['box'])+', core='+str(cfg['core'])+', T='+str(cfg['time'])+', dt_max='+str(cfg['dt'])+'. Length/time normalized as R0=1, Gamma0=1.',sty['body']))
    content.append(p('5. Interpretation and blockers',sty['h']))
    content.append(p('A PASS for mirror parity or reversal is a code/symmetry regression only. A zero crossing count is UNRESOLVED, not proof that directional transport is impossible. A/B have differently prepared incident circulations and generally different total interaction energies. This active change prevents certification of a passive-diode effect.',sty['body']))
    content.append(p('Mandatory next gates: actual Ruban XYZ source and topology audit, core/dx >= 4, multiple N/dt/core/box, matched incident invariant controls, material crossing at a measurable plane, full GPU DD32 tracer transport and independent field parity. Source-attested Framework release does not certify Euler physics.',sty['body']))
    content.append(p('6. References',sty['h']))
    content.append(p('Nguyen, Q. M., Abouezzi, J., Ristroph, L. (2021), Nature Communications 12, 2884. doi:10.1038/s41467-021-23009-y. Saffman, P. G. (1992), Vortex Dynamics, Cambridge University Press. doi:10.1017/CBO9780511624063. Arnold, V. I., Khesin, B. A. (1998), Topological Methods in Hydrodynamics, Springer. doi:10.1007/b97593.',sty['small']))
    def footer(c,doc):
        c.saveState();c.setFont(f,7);c.setFillColor(colors.HexColor(MUTED))
        c.drawString(42,27,data.get('version','A086')+' | RESEARCH SCREENING ONLY')
        c.drawRightString(A4[0]-42,27,f'Page {doc.page}')
        c.restoreState()
    doc.build(content,onFirstPage=footer,onLaterPages=footer)
    print(out)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('run_dir');a=ap.parse_args();create(a.run_dir)
