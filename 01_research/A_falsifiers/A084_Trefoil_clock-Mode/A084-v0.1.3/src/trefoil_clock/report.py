"""Generate scientific PDF + PNG diagnostics from measured run.json, not invented PASS."""
from __future__ import annotations
import argparse,csv,json,os,textwrap
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor

def render(run_dirs,output_dir):
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    records=[]
    for d in run_dirs:
        path=Path(d)
        if (path/'run.json').is_file():records.append((path,json.loads((path/'run.json').read_text())))
    fig,ax=plt.subplots(figsize=(7.8,3.6))
    for path,r in records:
        with open(path/'timeseries.csv',newline='') as f:ts=list(csv.DictReader(f))
        ax.plot([float(x['t']) for x in ts],[float(x['projection']) for x in ts],label=path.name)
    ax.set(xlabel='absolute Euler time (simulation units)',ylabel='linear tangent projection',
           title='Trefoil tangent responses: screening only')
    ax.grid(alpha=.25)
    if records:ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(output/'tangent_projection.png',dpi=180);plt.close(fig)
    pdf=output/'FALSIFIER_REPORT.pdf'
    c=canvas.Canvas(str(pdf),pagesize=A4);W,H=A4
    def pg_title(name,subtitle):
        c.setFillColor(HexColor('#142D3E'));c.rect(0,H-115,W,115,fill=1,stroke=0)
        c.setFillColor(HexColor('#FFFFFF'));c.setFont('Helvetica-Bold',19);c.drawString(38,H-49,name)
        c.setFont('Helvetica',10);c.drawString(38,H-73,subtitle)
        c.setFillColor(HexColor('#142D3E'))
    def wrapped(text,x,y,width=95,fs=10,leading=15):
        c.setFont('Helvetica',fs)
        for line in textwrap.wrap(text,width=width):
            c.drawString(x,y,line);y-=leading
        return y
    pg_title('Trefoil Clock-Mode Falsifier','v0.1.2 | DEVELOPMENT | scientific certification NOT EVALUATED')
    y=H-145
    for text in [
      'QUESTION: Does a free Ruban T(2,3) trefoil have a stable intrinsic Euler mode whose frequency responds to dynamically coupled background vorticity, and can the SAME mode be explained by M/K/G?',
      'SCOPE: 3D periodic, incompressible, unforced Euler, Gaussian finite-width vorticity, nonlinear base plus tangent-linear Euler. This is not a simulation of a material tube boundary or a certified eigenmode.',
      'IMPORTANT: Background shear is part of the same evolving Euler field. There is no prescribed frozen external field. Uniform-flow control is Galilean only.',
      'The Ruban nominal centerline is T(2,3), R0=1, B0=0.154. Gaussian Euler core and Ruban filament delta=0.05 are not interchangeable.',
      'G0: Actual v0.4.0 & v1.1.2 source manifests are embedded for exact hash verification of the local original. Missing sources remain BLOCKED. Pinned source is not rewritten.',
      'A detected Fourier peak is only SPECTRAL_FEATURE_ONLY. Clock physics requires relative equilibrium/Floquet orbit, mode isolation, material geometry, cross-mode universality and converged two-backend replication.',
    ]:y=wrapped(text,38,y,91,9.2,13)-9
    y-=7
    c.setFont('Helvetica-Bold',11);c.drawString(38,y,'Executions available in this output:');y-=22
    for path,r in records:
        c.setFont('Helvetica-Bold',10);c.drawString(38,y,f"{path.name}: {r['backend']}");y-=15
        c.setFont('Helvetica',9)
        v=r['stationarity_translation_only'];g=r['scientific_gates'];num=r['numerical_gates']
        for line in [f"N={r['resolution']['N']} | dx={r['resolution']['dx']:.4g} | core effective cells={r['resolution']['core_effective_cells_2over3']:.2f}",
         f"Drift(E) <= {num['max_energy_relative_drift']:.2e}; divergence RMS <= {num['max_divergence_rms']:.2e}",
         f"Relative-translation residual={v['relative_residual']:.4g} (no rotation removal)",
         f"Eigenmode G4={g['G4_INTRINSIC_EIGENMODE']}; M/K/G G6={g['G6_M_K_G_IDENTIFIABILITY']}; GPU G7={g['G7_REFERENCE_GPU_PARITY']}"]:
            c.drawString(49,y,line);y-=14
        y-=8
        if y<140:break
    c.setFont('Helvetica-Oblique',8);c.drawString(38,60,'No electromagnetic target values or SST clock factors enter the simulation.')
    c.showPage()
    pg_title('Diagnostics and falsification','No physical PASS is inferred from source hashes or unit tests')
    c.drawImage(str(output/'tangent_projection.png'),38,H-380,width=W-76,height=245,preserveAspectRatio=True)
    y=H-415
    lines=[
     'G1 Geometry: require >=4 effective cells per physical core and B0, no undetected self-contact.',
     'G2 Conservation: bound |dE/E|, div(u), helicity drift; compare resolution and fixed time.',
     'G3 Equilibrium: determine true relative equilibrium incl. rigid rotation, else use Floquet.',
     'G4 Eigenmode: isolated eigenvalue, positive time stability, mode shape and independent probes.',
     'G5 Backreaction: same Euler field for knot/background; separate periodic-image null controls.',
     'G6 M/K/G: M mass metric, G antisymmetric symplectic term, K constrained Hessian from the SAME certified mode; identifiable with independent perturbations.',
     'G7 Independent CPU FP64 and actual CUDA/Intel Arc execution; no CPU-emulated GPU results.',
     'G8 Fixed-final-time spatial/temporal/finite-core/box sweeps; topology and contact maps.',
     'G9 Mode-independent clock scaling, then GR comparison separately: not a precondition for the hydrodynamic test.',
    ]
    for line in lines:y=wrapped(line,38,y,94,9,14)-10
    c.showPage()
    pg_title('References and methods','Selected independent foundations')
    y=H-145
    for x in [
     'B. J. Cantwell, Elements of Potential Flow, AA200 course notes, Section 10.9, Virtual Mass (2013).',
     'P. G. Saffman (1992), Vortex Dynamics, Cambridge University Press, doi:10.1017/CBO9780511624062.',
     'T. Kolokolnikov, C. Ticknor, P. G. Kevrekidis (2020), Toroidal Vortex Filament Knots and Links: Existence, Stability and Dynamics, SIAM J. Applied Dynamical Systems, doi:10.1137/19M1307019.',
     'J. Dávila, M. del Pino, M. Musso, J. Wei (2024), Leapfrogging Vortex Rings for the Three-Dimensional Incompressible Euler Equations, Commun. Pure Appl. Math., doi:10.1002/cpa.22199.',
     'Arnold energy-Casimir / isovortical stability: only a conceptual starting point for this package; no energy-Casimir stability proof is claimed.',
     'Pinned source: EulerTrajectoryResolutionGenerator v0.4.0 SOURCE_FILE_MANIFEST.json and Framework v1.1.2 FRAMEWORK_CANONICAL_FREEZE.json (user project).',
    ]: y=wrapped(x,40,y,87,10,16)-16
    c.setFont('Helvetica-Bold',10);c.drawString(40,y,'Reproducibility: run.json, timeseries.csv, config JSON, SHA-256 inventories.')
    c.save();return pdf
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--inputs',nargs='+',required=True);p.add_argument('--output',required=True);a=p.parse_args();print(render(a.inputs,a.output))
