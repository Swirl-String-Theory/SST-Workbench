from __future__ import annotations
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
import json

def write_pdf(path,ledger,details,provenance):
    styles=getSampleStyleSheet();normal=styles['BodyText']
    doc=SimpleDocTemplate(str(path),pagesize=A4,topMargin=20*mm,bottomMargin=20*mm,leftMargin=21*mm,rightMargin=21*mm)
    flow=[Paragraph('A082-v0.1.0 | Quark Substructure and Horn-Torus Scale',styles['Title']),Spacer(1,8),
          Paragraph('Scientific falsifier report - DEVELOPMENT / NON-CERTIFIED',styles['Heading2']),Spacer(1,6),
          Paragraph('Question: can a knotted Euler-vorticity structure at 10^-15 m produce pointlike quark interactions at scales around 10^-20 m?',normal),Spacer(1,8),
          Paragraph('Scope: geometric admissibility, Fourier-form-factor controls, spatial resolution, pinned Ruban Euler provider availability, and dual-backend execution. It does NOT derive a quark scattering current.',normal),Spacer(1,10),
          Paragraph('Framework v1.1.2 source-locked; Euler Trajectory Generator v0.4.0 A075 source-pinned optional provider.',normal),Spacer(1,10),
          Paragraph('Gate results',styles['Heading2'])]
    rows=[['Gate','Status','Reason / numerical result']]
    for rec in ledger['records']:
        reason=rec.get('reason',''); reason=(reason[:115]+' ...') if len(reason)>115 else reason
        rows.append([rec['gate_id'],rec['status'],reason])
    t=Table(rows,colWidths=[17*mm,34*mm,116*mm],repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfebf5')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#adbac6')),('VALIGN',(0,0),(-1,-1),'TOP'),('FONTSIZE',(0,0),(-1,-1),8.3),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5)]))
    # Wrap long cells for page safety
    wrapped=[]
    for j,row in enumerate(rows):wrapped.append([Paragraph(str(c).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;'),normal) for c in row])
    t=Table(wrapped,colWidths=[16*mm,34*mm,117*mm],repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfebf5')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#adbac6')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
    flow+=[t,Spacer(1,12),Paragraph('Numerical evidence',styles['Heading2'])]
    for k in ['q_threshold_m_inv','q_max_m_inv','q_max_resolved_m_inv','n_grid_required_3d','canonical_core_fits_outer','reference_exact_max_abs_error','reference_f_zero','max_proxy_deviation_resolved']:
        flow.append(Paragraph('<b>'+k+'</b>: '+str(details.get(k,'n/a')),normal))
    flow += [Spacer(1,10),Paragraph('Interpretation and falsification boundary',styles['Heading2']),Paragraph('G1 can falsify a literal finite core packed into a smaller horn envelope. G2 is only a form-factor calculation for a chosen proxy interaction density. A form-factor suppression at large q does not by itself establish agreement with compositeness bounds. G8 remains unresolved until the electromagnetic/weak/strong interaction current is derived and compared to data.',normal),Spacer(1,10),Paragraph('Independent scientific implementations',styles['Heading2']),Paragraph('CPU NumPy FP64 is locally executed; the GPU must be executed on physical NVIDIA CUDA or Intel XPU hardware. If unavailable, GPU is explicitly NOT EXECUTED rather than PASS.',normal),Spacer(1,10),Paragraph('References',styles['Heading2']),Paragraph('Saffman (1992), Vortex Dynamics, Cambridge University Press, doi:10.1017/CBO9780511624063; ZEUS Collaboration (2016), Phys. Lett. B 757, 468-472, doi:10.1016/j.physletb.2016.04.007; Framework 1.1.2 and Euler Generator 0.4.0: pinned SST-Workbench project sources.',normal)]
    doc.build(flow)
