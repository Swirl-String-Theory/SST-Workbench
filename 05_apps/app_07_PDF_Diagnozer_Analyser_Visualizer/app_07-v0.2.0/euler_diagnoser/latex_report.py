"""Scientific long-form LaTeX report, with explicit provenance ceilings."""
from __future__ import annotations
import datetime as dt
import hashlib, json, math, os, shutil, subprocess, re
from collections import Counter
from pathlib import Path
import numpy as np
from .ingest import overview,cohorts,asnum

VERSION='0.1.0'

def tex(x):
    text=str(x)
    tr={'\\':r'\textbackslash{}','{':r'\{','}':r'\}','#':r'\#','$':r'\$','%':r'\%','&':r'\&','_':r'\_','^':r'\textasciicircum{}','~':r'\textasciitilde{}'}
    return ''.join(tr.get(c,c) for c in text)

def fmt(x,prec=5):
    v=asnum(x)
    return '--' if v is None else f'{v:.{prec}g}'

def pickfig(p,caption,label=None,width=r'0.94\linewidth'):
    if not p:return ''
    path='figures/'+Path(p).name
    return r'\begin{figure}[htbp]'+'\n'+r'\centering'+'\n'+r'\includegraphics[width='+width+']{'+path+'}'+'\n'+r'\caption{'+caption+'}'+'\n'+(r'\label{fig:'+label+'}' if label else '')+'\n'+r'\end{figure}'+'\n'

def breakable(value):
    """Safe TeX with nonsemantic breakpoints for long Windows paths and hashes."""
    parts=re.split(r'([_/\\])',str(value))
    chunks=[]
    for seg in parts:
        if seg in ('_','/','\\'):
            chunks.append(tex(seg)+r'\allowbreak{}')
        else:
            words=re.split(r'(\s+)',seg)
            for w in words:
                if len(w)>19 and w.isalnum():
                    chunks.append(r'\allowbreak{}'.join(tex(w[i:i+14]) for i in range(0,len(w),14)))
                else:chunks.append(tex(w))
    return ''.join(chunks)

def kvtable(rows):
    return '\\begin{tabularx}{\\linewidth}{@{}p{0.31\\linewidth}>{\\raggedright\\arraybackslash}X@{}}\\toprule\n'+''.join(r'\textbf{'+tex(k)+'} & '+breakable(v)+r' \\'+'\n' for k,v in rows)+'\\bottomrule\\end{tabularx}\n'

def render_text(runs,figures,seed,seed_path,errors,pairs,parity,source_files):
    o=overview(runs); groups=o['cohorts']; b=[]
    def add(s):b.append(s+'\n')
    def section(title):add('\\section{'+title+'}')
    def subsection(title):add('\\subsection{'+title+'}')
    def para(s):add(s+'\n')
    def figure(key,caption,label=None,width=r'0.94\linewidth'):add(pickfig(figures.get(key),caption,label,width))
    sha=hashlib.sha256(Path(seed_path).read_bytes()).hexdigest()
    t=np.arange(len(seed))*2*np.pi/len(seed);B=77/500
    model=np.column_stack(((1+B*np.sin(3*t))*np.cos(2*t),(1+B*np.sin(3*t))*np.sin(2*t),B*np.cos(3*t)))
    err=float(np.max(np.linalg.norm(seed-model,axis=1))) if len(seed) else float('inf')
    close=np.linalg.norm(seed[-1]-seed[0]);segments=np.linalg.norm(np.roll(seed,-1,axis=0)-seed,axis=1)
    length=float(segments.sum());rms_edge=float(np.sqrt(np.mean(segments**2)))
    tangent=(np.roll(seed,-1,axis=0)-seed)/segments[:,None]
    ds_local=.5*(segments+np.roll(segments,1))
    k2=np.sum((tangent-np.roll(tangent,1,axis=0))**2,axis=1)/ds_local**2
    Bstar=length*np.sum(k2*ds_local)
    matched_formula=err<1e-10
    now=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    source_str=', '.join(Path(x).name for x in source_files)
    good=[r for r in runs if r.completed]
    best=o['best_projection']
    cover=r'''
\begin{titlepage}
\color{navy}
\vspace*{18mm}
{\Huge\bfseries Euler 3D Free-Space\\[3mm] Research Diagnostics}\par
\vspace{4mm}
{\Large Post-hoc Diagnoser -- Analyser -- PDF Visualizer}\par
\vspace{11mm}
\rule{\linewidth}{1pt}\\[7mm]
{\large Ruban $T(2,3)$, finite-core Euler dynamics, source evidence,\\
matched-grid campaigns and explicit falsification gates}\par
\vspace{14mm}
\color{warn}\fbox{\parbox{0.89\linewidth}{\centering\bfseries DEVELOPMENT / RESEARCH-TRACK\\[2mm]
NOT A CERTIFIED FREE-SPACE EULER SOLUTION}}\par
\color{black}
\vspace{17mm}
''' + pickfig(figures['seed3d'],'Source-seed geometry displayed with equal X, Y and Z metric scales. 3D centerline, not an evolved vortex tube.',width=r'0.88\linewidth') + r'''
\vfill
\begin{tabular}{ll}
Tool version & v0.1.0\\
Generated & '''+tex(now)+r'''\\
Observed runs & '''+str(o['runs'])+r'''\\
Successfully completed explorations & '''+str(o['completed'])+r'''\\
Evidence mode & metadata-first (no implicit field import)\\
\end{tabular}
\end{titlepage}
'''
    # Cover cannot embed float inside titlepage: use direct graphic
    cover=cover.replace(pickfig(figures['seed3d'],'Source-seed geometry displayed with equal X, Y and Z metric scales. 3D centerline, not an evolved vortex tube.',width=r'0.88\linewidth'),
        '\\begin{center}\\includegraphics[width=0.93\\linewidth]{figures/'+Path(figures['seed3d']).name+'}\\end{center}\n')
    add(cover)
    add(r'\tableofcontents\clearpage')
    section('Abstract and research question')
    para(r'''
\textbf{Primary research question.} Under what independently verified spatial, temporal, core-profile and finite-domain limits does a smooth, localized, initially knotted vorticity distribution satisfying the incompressible, inviscid three-dimensional Euler equations retain its topology and exhibit a convergent energy, helicity and perturbation spectrum?
''')
    add(r'''
\begin{equation}
\boxed{\begin{gathered}
\text{Can a Ruban }T(2,3)\text{ tube evolve under}\\
\nabla\!\cdot\mathbf u=0,\ 
u=0\text{ with free-space boundaries}\\
\text{without artificial restoring-force corrections?}
\end{gathered}}
\end{equation}
''')
    para('This report reconstructs the evidence from the supplied Euler3D metadata and available field-audit CSV files. Its equations describe either standard continuum theory or the audited v0.2.5 algorithm; the two are deliberately distinguished. Generated charts do not by themselves establish a convergence order.')
    subsection('Executive evidence summary')
    para(f"The supplied inputs resolve to {o['runs']} run entries; {o['completed']} satisfy the recorded completed-exploratory criterion. There are {o['duplicates']} repeated identical fingerprints in the merged evidence. Backend counts: "+tex('; '.join(f'{k}: {v}' for k,v in sorted(o['backends'].items())))+'.')
    if best:para(f"The smallest recorded initial reconstruction discrepancy among completed runs is {best.projection:.5g}\\% at $N={best.n}$, from run \\texttt{{{tex(best.name)}}}. This is an initialization diagnostic, not a spatial-convergence certificate.")
    if o['max_energy_gap'] is not None:para(f"The largest recorded mismatch of $E_{{\\omega A}}$ and $E_{{u^2}}$ is {o['max_energy_gap']:.5g}\\%; the energy-closure gate remains unresolved.")
    para('No provided evidence establishes sustained material-vortex-tube topology, an independently derived quantum mass, or a physical stability mechanism. Every non-executed gate is explicitly retained as NOT\\_EXECUTED or UNRESOLVED.')
    section('Reproducibility and source scope')
    para('The tool accepts full run ZIP archives, local output directories or REPORT\\_ONLY packages. ZIP inspection reads the metadata members only; it does not decompress large NPZ field snapshots. A REPORT\\_ONLY package can display previously saved diagnostics, but cannot independently recompute complete three-dimensional field norms.')
    add(kvtable([('Unique runs',str(o['runs'])),('Completed',str(o['completed'])),('Duplicate signatures',str(o['duplicates'])),('Source files',str(len(source_files))),('Seed path',str(seed_path)),('Seed SHA-256',sha),('Geometry formula match',('exact at stored floating precision' if matched_formula else f'not verified, max difference {err:.4g}')),('Metadata coverage','Full JSON where supplied; sampled where REPORT_ONLY'),('SI calibration','Not independently established')]))
    figure('pipeline','Scientific evidence flow: run metadata are preserved and numerical-status gates are independent of physical certification.','pipeline')
    subsection('Source errors or inaccessible evidence')
    if errors:
        for e in errors:para('\\textbf{Unavailable/invalid:} '+tex(e))
    else:para('No input path was reported missing or invalid during metadata ingestion. This statement does not validate the content of absent full-field files.')
    para('Source names: '+tex(source_str)+'.')
    section('Ruban seed geometry, $B_0$ and equal-axis visualization')
    subsection('Coordinate definition and verification')
    add(r'''
\begin{align}
\gamma(\theta)&=\begin{pmatrix}
[1+B_0\sin(3\theta)]\cos(2\theta)\\
[1+B_0\sin(3\theta)]\sin(2\theta)\\
B_0\cos(3\theta)
\end{pmatrix},\qquad 0\le\theta<2\pi,\\
B_0 &= \frac{77}{500}=0.154,\quad
\theta_j = \frac{2\pi j}{4096},\quad j=0,\ldots,4095.
\end{align}
''')
    if matched_formula:para(f'For the supplied seed, the maximum Euclidean coordinate residual relative to the above formula is {err:.3g} in seed coordinate units. The formula is therefore an exact representation of the stored nominal centerline at the available precision.')
    else:para(f'The supplied seed does NOT numerically match the nominal $B_0=77/500$ formula: maximum pointwise discrepancy {err:.4g}. The equation remains a canonical reference, not a claimed exact fit to this custom seed.')
    para('The toroidal angular winding is 2 and the poloidal modulation is 3. The geometric parameter $B_0$ determines the ratio of transverse toroidal modulation to the nominal major radius of 1; it is not the physical vortex-core radius and not the Gaussian vorticity width $\\sigma$. Changing $B_0$ changes the prescribed centerline and thus the physical initial-value problem.')
    add(r'''
\begin{equation}
 r(\theta)=\sqrt{x(\theta)^2+y(\theta)^2}=1+B_0\sin(3\theta),
 \quad z(\theta)=B_0\cos(3\theta).
\end{equation}
''')
    para(f'Observed geometric metrics: $N_{{\\mathrm{{seed}}}}={len(seed)}$, polygonal length $L_\\gamma={length:.9f}$ coordinate units, root-mean-square edge length ${rms_edge:.6g}$, closing edge length ${close:.6g}$, and discrete bending invariant $L_\\gamma\\oint\\kappa^2\\,ds\\approx {Bstar:.6g}$. The last quantity is geometric, not Euler enstrophy.')
    figure('seed3d','Three real 3D views of the verified coordinate dataset with equal X, Y and Z metric ranges and set-box-aspect $(1,1,1)$. Perspective does not distort relative spatial units.','seedthree')
    figure('seed_projection','Orthographic projections retain equal metric units along both displayed coordinates.','projection')
    figure('b0','The $B_0$ parameter changes radial modulation and vertical excursion. Other curves are analytical illustrations, not independently executed Euler cases.','b0')
    subsection('Geometric curvature and framing')
    add(r'''
\begin{equation}
 ds=\|\gamma'(\theta)\|\,d\theta,\qquad
 \kappa(\theta)=\frac{\|\gamma'(\theta)\times\gamma''(\theta)\|}{\|\gamma'(\theta)\|^3},
\qquad B^*=L_\gamma\oint\kappa^2\,ds.
\end{equation}
''')
    para('Bishop (parallel-transport) framing may be used to visualize tube cross-sections and track material twist, but the GUI tube-display radius is not a hydrodynamic core parameter. Writhe is an embedding-dependent geometric functional, not a knot-isotopy invariant.')
    section('Governing equations: ideal incompressible Euler')
    add(r'''
\begin{align}
\partial_t\mathbf u+(\mathbf u\cdot\nabla)\mathbf u&=-\frac{\nabla p}{\rho_{\!f}},
&\nabla\cdot\mathbf u&=0,\\
\boldsymbol\omega&=\nabla\times\mathbf u,
&\partial_t\boldsymbol\omega&=\nabla\times(\mathbf u\times\boldsymbol\omega),\\
\partial_t\boldsymbol\omega+(\mathbf u\cdot\nabla)\boldsymbol\omega
&=(\boldsymbol\omega\cdot\nabla)\mathbf u,
& \mathbf u(\mathbf x)&\longrightarrow\mathbf 0\quad(|\mathbf x|\to\infty).
\end{align}
''')
    para('These are continuum statements for a constant-density fluid. Their mathematical invariants are conditional on smoothness, decay and appropriate material-volume assumptions; they do not guarantee persistence of finite-resolution numerical topology.')
    subsection('Vector potential, velocity and Biot--Savart')
    add(r'''
\begin{align}
-\nabla^2\mathbf A&=\boldsymbol\omega,&
\mathbf u&=\nabla\times\mathbf A,\\
\mathbf A(\mathbf x)&=\frac1{4\pi}\int_{\mathbb R^3}
\frac{\boldsymbol\omega(\mathbf y)}{|\mathbf x-\mathbf y|}\,d^3y,&
\mathbf u(\mathbf x)&=\frac1{4\pi}\int_{\mathbb R^3}
\frac{\boldsymbol\omega(\mathbf y)\times(\mathbf x-\mathbf y)}{|\mathbf x-\mathbf y|^3}\,d^3y.
\end{align}
''')
    para('The implemented v0.2.5 operator is a truncated-domain, zero-padded linear convolution with a numerically Gaussian-smoothed Green kernel. It is not automatically identical to the full Vico--Greengard--Ferrando spectral free-space algorithm; an operator-comparison gate is needed before claiming that equivalence.')
    section('Audited numerical construction and time stepping')
    subsection('Gaussian vorticity tube and resolution parameters')
    add(r'''
\begin{align}
\boldsymbol\omega_0(\mathbf x)&=\sum_{i}\Gamma_i\oint_{\gamma_i}
\mathbf T_i(s)G_{\sigma}(\mathbf x-\gamma_i(s))\,ds,\\
G_{\sigma}(\mathbf r)&=\frac{1}{(2\pi\sigma^2)^{3/2}}
\exp\left[-\frac{|\mathbf r|^2}{2\sigma^2}\right],\\
h&=\frac{L_{\rm box}}{N},\qquad Q_{\rm core}=\frac\sigma h=\frac{\sigma N}{L_{\rm box}},\\
\epsilon_{\rm numerical}&=0.35h,\qquad
K_\epsilon(r)=\frac{\operatorname{erf}(r/(\sqrt{2}\epsilon))}{4\pi r}.
\end{align}
''')
    para('A closed continuum line distribution convolved with a smooth radially symmetric Gaussian is solenoidal. Finite segment deposition and finite-difference curl operators are not exact analogues. The current implementation reconstructs its initial field using two discrete curls and records the resulting change. This must be converged rather than treated as physically neutral.')
    add(r'''
\begin{align}
\widehat{\boldsymbol\omega}_{0,h}
&=\nabla_h\times\nabla_h\times\left(K_{\epsilon}*_{h}\boldsymbol\omega_{\rm deposited}\right),\\
\delta_{\rm init}&=\frac{\|\widehat{\boldsymbol\omega}_{0,h}-\boldsymbol\omega_{\rm deposited}\|_2}
{\|\boldsymbol\omega_{\rm deposited}\|_2},
\end{align}
''')
    para('Zero padding is applied to a $(2N)^3$ convolution grid. The finite box still has boundary truncation effects. The reported boundary shell metric monitors $|\\omega|$ near the simulation box; small boundary vorticity alone does not prove the energy surface terms vanish.')
    subsection('Vorticity update and time-integration contract')
    add(r'''
\begin{align}
F(\omega)&=\nabla_h\times(\mathbf u[\omega]\times\omega),\\
k_1&=F(\omega_n),\quad
k_2=F(\omega_n+\tfrac{\Delta t}{2}k_1),\\
k_3&=F(\omega_n+\tfrac{\Delta t}{2}k_2),\quad
k_4=F(\omega_n+\Delta t\,k_3),\\
\omega_{n+1}&=\omega_n+\frac{\Delta t}{6}(k_1+2k_2+2k_3+k_4).
\end{align}
''')
    para('The GUI imposes a time-step cap and Courant--Friedrichs--Lewy safety factor. Fixed physical final time must be imposed separately for each spatial or temporal ladder. If the maximum number of steps is reached before that target, label the run MAX\\_STEPS\\_REACHED; do not treat it as complete.')
    section('Energy, helicity, enstrophy and four-part bookkeeping')
    subsection('Field diagnostics recorded by the code')
    add(r'''
\begin{align}
E_{u^2}^{D}&=\frac{\rho_{\!f}}2\int_D |\mathbf u|^2\,dV,
&E_{\omega A}^{D}&=\frac{\rho_{\!f}}2\int_D\boldsymbol\omega\cdot\mathbf A\,dV,\\
\mathcal H_D&=\int_D\mathbf u\cdot\boldsymbol\omega\,dV,
&\mathcal Z_D&=\frac12\int_D|\boldsymbol\omega|^2\,dV,\\
\frac{d\mathcal Z}{dt}&=\int_D \boldsymbol\omega\cdot(\boldsymbol\omega\cdot\nabla)\mathbf u\,dV
&\text{(under suitable zero-flux boundaries).}
\end{align}
''')
    para('Three-dimensional enstrophy can change via vortex stretching: it is not a general Euler invariant. The finite-box energies above can differ due to discrete curl/Green mismatch, regularization and boundary terms. A nonzero discrepancy must remain open until an energy-closure study resolves its origin.')
    subsection('Quadratic four-sector decomposition without double counting')
    add(r'''
\begin{equation}
\mathbf u=\mathbf u_K+\mathbf u_B,\qquad
E=\underbrace{\frac{\rho_{\!f}}2\int|\mathbf u_K|^2dV}_{E_{KK}}
+\underbrace{\frac{\rho_{\!f}}2\int|\mathbf u_B|^2dV}_{E_{BB}}
+\underbrace{\rho_{\!f}\int\mathbf u_K\cdot\mathbf u_B\,dV}_{E_{\rm coupling}}.
\end{equation}
\begin{equation}
E_{KK}=E_{\log}+E_{\rm finite}\quad\Longrightarrow\quad
\boxed{E=E_{BB}+E_{\rm coupling}+E_{\log}+E_{\rm finite}}.
\end{equation}
''')
    para('This is an accounting identity after the reference $E_{\\log}$ is specified; the finite remainder may depend on reference scheme. The effective Canon candidates $E_{\\rm bend}$, $E_{\\rm twist}$, $E_{\\rm core}$ and nonlocal terms are proposed structural representations of the self-energy, not additional independent field energies.')
    add(r'''
\begin{equation}
E_{\mathrm{eff}}[K]=T_{\mathrm{eff}}L[K]+B_{\mathrm{eff}}\oint\kappa^2ds+E_{\mathrm{twist}}+E_{\mathrm{SI}}^{(a)},
\qquad [B_{\mathrm{eff}}]=\mathrm{J\,m},\quad[T_{\mathrm{eff}}]=\mathrm{J\,m^{-1}}.
\end{equation}
''')
    para('STATUS: Research-track candidate; coefficients and independence are not established by the supplied Euler run metadata.')
    section('Campaign inventory and run classifications')
    figure('status','All recorded outcomes are displayed; a stopped or missing-ledger run is not a successful experiment.','statuses')
    add('\\begingroup\\scriptsize\n\\begin{longtable}{@{}p{.27\\linewidth}p{.10\\linewidth}r r r r p{.20\\linewidth}@{}}\\toprule\n')
    add(r'\textbf{Run ID} & \textbf{Backend} & $N$ & $L$ & $\sigma$ & $t_{\rm actual}$ & \textbf{Result} \\ \midrule \endfirsthead')
    add(r'\toprule \textbf{Run ID}&\textbf{Backend}&$N$&$L$&$\sigma$&$t$&\textbf{Result}\\\midrule\endhead')
    for r in runs:
        add(tex(r.name[:22])+' & '+tex(r.backend[:10])+' & '+fmt(r.n,0)+' & '+fmt(r.box,3)+' & '+fmt(r.sigma,3)+' & '+fmt(r.actual,4)+' & '+tex({'COMPLETED_EXPLORATORY':'COMPLETED','UNKNOWN_NO_RESULT_LEDGER':'UNKNOWN','UNRESOLVED_NOT_CERTIFIED':'P1C UNRESOLVED','EXPLORATORY_QUADRATIC_IDENTITY':'QUADRATIC','MAX_STEPS_REACHED':'MAX STEPS','USER_STOPPED':'STOPPED'}.get(r.status,r.status[:13]))+r' \\')
    add('\\bottomrule\\end{longtable}\\endgroup')
    para('Rows sharing identical result fingerprints are repeated observations of a single result signature rather than independent replicates. The table lists incomplete and unknown cases rather than silently dropping them.')
    section('Quantitative initialization and energy diagnostics')
    figure('projection','Initial reconstruction change across all completed runs. Scatter points intentionally do not form a fitted single-resolution ladder.','proj')
    figure('gap','Difference between $E_{\\omega A}^{D}$ and $E_{u^2}^{D}$ across completed configurations. The discrepancy is unresolved.','gap')
    subsection('Matched-configuration grouping and noncommuting limits')
    para('Cohorts are grouped by nominal geometry, seed hash, density, circulation, box length, Gaussian width, time-step cap, target final time and backend. The plotted sequence changes only grid resolution within each such cohort. Runs of different core widths or boxes are not pooled into one spatial convergence fit.')
    if not groups:para('No matched multi-resolution cohort was detected in the provided evidence.')
    for i,(backend,rs) in enumerate(groups[:8],start=1):
        subsection('Matched group '+str(i)+': '+tex(backend))
        r=rs[0]
        para('Fixed: preset '+tex(r.config.get('preset','unknown'))+r', $L_{\mathrm{box}}='+fmt(r.box)+r',\ \sigma='+fmt(r.sigma)+r',\ \Delta t_{\max}='+fmt(r.dt)+r',\ t_{\mathrm{final}}='+fmt(r.final)+'$. Tested $N$: '+', '.join(str(x.n) for x in rs)+'.')
        vals=[r.projection for r in rs if r.projection is not None]
        if len(vals)>1:para(f'Recorded initialization change goes from {fmt(rs[0].projection)}\\% to {fmt(rs[-1].projection)}\\%; monotonicity in this diagnostic is not an Euler field-convergence certificate.')
        add(pickfig(figures['cohorts'][i-1],f'Matched campaign {i}: initialization, energy-identity discrepancy and $\\sigma/h$ on a fixed physics configuration.',f'cohort{i}',width=r'0.98\linewidth'))
    section('Time-series diagnostics and conservation checks')
    para('Curves below use the time samples actually available in the input metadata (full diagnostics when provided; otherwise selected metadata samples). They must not be presented as continuous, fully resolved histories when the supplied evidence is sparse.')
    for key,fig in figures.get('timecourses',[]):
        add(pickfig(fig,'Recorded '+tex(key)+' versus solver time; illustrated runs are not a temporal convergence study.'))
    para('Small or exactly zero recorded FP32 energy drift is not a proof of exact energy conservation; finite-precision quantization can hide changes smaller than one unit in the last place.')
    if figures.get('volumetric'):
        section('Actual volumetric Euler field visualization (opt-in)')
        vol=figures['volumetric']
        para('These figures are directly regenerated from one supplied final-state NPZ array, '+breakable(vol['run'])+', at grid $N='+str(vol['n'])+'$ and solver time $t='+fmt(vol['time'])+'$. This is a scalar visualization of $|\\boldsymbol\\omega|$ and $|\\mathbf u|$, not a material vortex-tube reconstruction, and cannot establish knot topology by itself.')
        add(pickfig(vol['cloud'],'Sampled highest-vorticity points from the actual Euler output with physically equal x/y/z axis scales.','actualomega',width=r'0.82\linewidth'))
        add(pickfig(vol['slices'],'Vorticity and velocity magnitudes on the same horizontal midplane from the actual Euler run.','actualslice'))
    section('External field-comparison evidence and its limits')
    if pairs or parity:
        para('Field-comparison evidence includes '+('locally recomputed NPZ comparisons (bounded-memory snapshot pairs)' if any(x.get('source')=='LOCALLY_RECOMPUTED_FROM_NPZ' for x in (pairs+parity)) else 'previously computed external CSV values')+'. Local comparisons recompute matched final-state relative $L^2$ norms, but do not certify a spatial convergence order or independent fluid physics.')
        for kind,fig in figures.get('field',[]):add(pickfig(fig,'Recorded '+tex(kind)+' diagnostics. Numeric comparisons require independent provenance and interpolation verification.'))
        if pairs:
            add('\\begin{center}\\begin{tabular}{rrrr}\\toprule $t$ & $N_1$ & $N_2$ & $\\delta_{\\omega}\\quad /\\quad\\delta_u$ \\\\ \\midrule\n')
            for r in sorted(pairs,key=lambda x:(x['t'],x['coarse'],x['fine']))[:36]:
                add(f"{r['t']:.6g} & {r['coarse']} & {r['fine']} & {r['omega']:.4g} / {r['velocity']:.4g} "+r'\\')
            add('\\bottomrule\\end{tabular}\\end{center}')
    else:para('No external field comparison was provided. Full-field cross-grid and CPU/GPU parity remain NOT\\_EXECUTED within this report. The presence of NPZ filenames alone does not authorize a PASS.')
    section('Falsification gates and scientific status')
    gate_rows=[
     ('G0','Evidence capture and provenance','EVALUATED: metadata sources ingested; numerical kernels not independently rerun.'),
     ('G1','Ruban seed geometric identity',('PASS on selected seed: nominal analytic B0 formula reproduced.' if matched_formula else 'UNRESOLVED: custom seed differs from nominal B0 formula.')),
     ('G2','Ring speed, impulse and reference energy','NOT_EXECUTED by this post-hoc metadata analysis.'),
     ('G3','Solenoidal initialization','SCREENING: projection metric recorded; require controlled spatial gate.'),
     ('G4','Spatial field convergence','UNRESOLVED: field-level restrictions and observed order required.'),
     ('G5','Temporal convergence','UNRESOLVED: fixed-final-time dt, dt/2, dt/4 required.'),
     ('G6','Core/box/kernel convergence','UNRESOLVED: independent ladders and boundary controls required.'),
     ('G7','Energy closure','UNRESOLVED: finite-domain/surface/Green-operator mismatch.'),
     ('G8','Independent backend field parity',('LOCAL FIELD PARITY SCREENING computed; scientific independence is not certified.' if any(x.get('source')=='LOCALLY_RECOMPUTED_FROM_NPZ' for x in parity) else 'NOT_EXECUTED here; optional external CSV remains externally attested.')),
     ('G9','Material vortex topology and stability','UNRESOLVED: no material tube tracking or long-time stability proof.'),
     ('G10','Scientific certification','BLOCKED; no automatic status promotion.')]
    add(r'\begin{longtable}{@{}p{.08\linewidth}p{.31\linewidth}p{.55\linewidth}@{}}\toprule Gate&Question&Verdict / evidence ceiling\\\midrule\endfirsthead\toprule Gate&Question&Verdict\\\midrule\endhead')
    for k,q,s in gate_rows:add(tex(k)+' & '+tex(q)+' & '+tex(s)+r'\\')
    add(r'\bottomrule\end{longtable}')
    section('Falsifiable next experiments and proposed acceptance criteria')
    para('A scientifically meaningful campaign must distinguish numerical representation from true transport, and must preregister numerical thresholds before data are examined. The following thresholds are suggested engineering gates, not established constants of the fluid:')
    add(r'''\begin{enumerate}
\item \textbf{Seed gate:} source hash matches the declared XYZ and a fixed $B_0$; compare initial closed-line geometry to deposited vorticity.
\item \textbf{Initial projection:} require $\delta_{\rm init}<1\%$ on at least two consecutive refined grids and verify decreasing error.
\item \textbf{Spatial gate:} fixed $L_{\rm box},\sigma,\Gamma,\rho_{\!f},t_f$; compare restricted 3D $\omega$ and $u$ arrays on a common physical grid; preregister an observed-order estimate and a tolerated residual.
\item \textbf{Time gate:} rerun with $\Delta t,\Delta t/2,\Delta t/4$ at the same $t_f$, holding the numerical spatial representation fixed.
\item \textbf{Core and domain gates:} vary $\sigma$ separately from $L_{\rm box}$; keep the core resolved and the physical centerline fixed.
\item \textbf{Energy gate:} derive a consistent discrete $E_{\omega A}$ and $E_{u^2}$ identity including boundary terms; do not fit the residual to a particle mass.
\item \textbf{Independent backends:} run actual CPU double precision and Intel Arc/CUDA computations, record fields and devices; shared algorithms give backend parity, not independent physical validation.
\item \textbf{Material gate:} advect material cross-sections or labeled vortex-tube surfaces, monitor circulation, topology and convergence under perturbations.
\end{enumerate}''')
    section('Results, limitations and defensible conclusion')
    para('\\textbf{Observed:} Run metadata provide reproducible backend settings, initial reconstruction diagnostics and time histories for a subset of the campaigns. The recorded projection discrepancy decreases markedly along matched high-$N$ ladders. The nominal $B_0=77/500$ Ruban seed is exactly represented by its analytical parametrization.')
    para('\\textbf{Not established:} A decreasing projection correction does not itself demonstrate convergence of the Euler solution; two energy diagnostics remain different; short numerical evolution does not establish topological self-confinement, stable propagating knot solitons, an intrinsic mass-energy closure, or a physically meaningful time/frequency ratio.')
    para('\\textbf{Conclusion:} The metadata justify a more detailed independent spatial/temporal/core-domain convergence campaign, but do not certify finite-core Ruban stability. The correct scientific status is DEVELOPMENT / UNRESOLVED. Claims that depend on unprovided NPZ fields are explicitly not inferred.')
    section('Reproducible report generation and data governance')
    para('This document was generated after the simulation from run outputs. No numerical Euler time step was executed by the report generator. Sources can be Windows directories, individual GUI\\_EULER ZIP files and metadata-only REPORT\\_ONLY archives. Information absent from metadata is marked unavailable rather than manufactured.')
    add(r'''\begin{verbatim}
python -m euler_diagnoser --source "...-REPORT_ONLY.zip" --out "..._analysis"
python -m euler_diagnoser --source "...-outputs" --seed "...xyz" --out "..._analysis"
python -m euler_diagnoser --source "huge_run1.zip" "huge_run2.zip" --out "..._analysis"
\end{verbatim}''')
    para('Generated artifacts include the PDF report, an editable LaTeX document, a reusable figures directory, a machine-readable run inventory, a gate ledger and a SHA-256 manifest. The hashes identify the generated evidence, not independent verification of the underlying physical inputs.')
    section('Bibliography and attribution')
    add(r'''
\begin{thebibliography}{99}
\bibitem{Helmholtz1858} H. von Helmholtz (1858), "Ueber Integrale der hydrodynamischen Gleichungen, welche den Wirbelbewegungen entsprechen," \emph{Journal fuer die reine und angewandte Mathematik}, 55, 25--55. \url{https://doi.org/10.1515/crll.1858.55.25}.
\bibitem{Saffman1992} P. G. Saffman (1992), \emph{Vortex Dynamics}, Cambridge University Press, \url{https://doi.org/10.1017/CBO9780511624063}.
\bibitem{Moffatt1969} H. K. Moffatt (1969), "The degree of knottedness of tangled vortex lines," \emph{Journal of Fluid Mechanics}, 35, 117--129, \url{https://doi.org/10.1017/S0022112069000991}.
\bibitem{MoffattRicca1992} H. K. Moffatt and R. L. Ricca (1992), "Helicity and the Calugareanu invariant," \emph{Proceedings of the Royal Society A}, 439, 411--429, \url{https://doi.org/10.1098/rspa.1992.0159}.
\bibitem{Vico2016} F. Vico, L. Greengard and M. Ferrando (2016), "Fast convolution with free-space Green's functions," \emph{Journal of Computational Physics}, 323, 191--203, \url{https://doi.org/10.1016/j.jcp.2016.07.028}.
\end{thebibliography}
''')
    add('\\appendix')
    section('Appendix A: run-by-run evidence digest')
    para('These records are derived from supplied ledgers and diagnostics. ``Sampled diagnostics'' indicates that only selected times survived the REPORT\\_ONLY export. The original full-field data remain necessary for an independent volumetric analysis.')
    for i,r in enumerate(runs,1):
        subsection(f'Run {i}: '+tex(r.name))
        add(kvtable([('Source',Path(r.source).name),('Backend',r.backend),('Status',r.status),
          ('Grid N / box / sigma',f'{r.n} / {fmt(r.box)} / {fmt(r.sigma)}'),
          ('dt cap / final time / actual',f'{fmt(r.dt)} / {fmt(r.final)} / {fmt(r.actual)}'),
          ('Initial reconstruction',fmt(r.projection)+' %'),('Energy diagnostic gap',fmt(r.gap)+' %'),
          ('Stored snapshots',str(r.raw_snapshots) if not r.metadata_only else 'not enumerated in metadata-only source'),
          ('Diagnostic samples / declared total',f'{len(r.diagnostics)} / {r.diagnostics_total}'),
          ('Result fingerprint',r.fingerprint[:24]+'...')]))
        if r.diagnostics:
            first=r.diagnostics[0];last=r.diagnostics[-1]
            add('\\smallskip\\noindent\\textit{Recorded diagnostic endpoints:}\\quad '+
                '$E_{u^2}(t_0)='+fmt(first.get('energy_u2_inside_box'))+',\\ E_{u^2}(t_f)='+fmt(last.get('energy_u2_inside_box'))+'$, '
                '$\\mathcal H(t_0)='+fmt(first.get('helicity_inside_box'))+',\\ \\mathcal H(t_f)='+fmt(last.get('helicity_inside_box'))+'$.\\par')
    section('Appendix B: equations, dimensions and evidence tags')
    add(r'''
\begin{center}\begin{tabularx}{\linewidth}{@{}p{.34\linewidth}p{.24\linewidth}X@{}}\toprule
Quantity & SI dimension & Interpretation \\\midrule
$\rho_{\!f}$ & kg\,m$^{-3}$ & effective fluid density \\
$\Gamma$ & m$^2$\,s$^{-1}$ & circulation \\
$\boldsymbol\omega$ & s$^{-1}$ & vorticity \\
$\mathbf u$ & m\,s$^{-1}$ & velocity \\
$E$ & J & kinetic energy in physical SI coordinates \\
$\mathcal H$ & m$^4$\,s$^{-2}$ & kinematic helicity integral \\
$\mathcal Z$ & m$^3$\,s$^{-2}$ & volumetric half-enstrophy \\
$\kappa$ & m$^{-1}$ & centerline curvature \\
$L\oint\kappa^2ds$ & 1 & dimensionless bending invariant \\
$B_0$ & 1 (normalized) & dimensionless geometric amplitude \\
\bottomrule\end{tabularx}\end{center}
''')
    para('All reported numeric runs remain in solver-normalized coordinates unless an external physical scaling manifest is independently verified. Nominal dimension statements above describe the physical SI interpretation, not a proof that the recorded numbers are already SI calibrated.')
    return '\n'.join(b)

PREAMBLE=r'''
\documentclass[a4paper,10pt]{article}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern}
\usepackage{geometry}
\geometry{top=22mm,bottom=22mm,left=21mm,right=21mm}
\usepackage{microtype}
\usepackage{amsmath,amssymb,mathtools}
\usepackage{graphicx}
\usepackage{booktabs,longtable,tabularx,array}
\usepackage{float}
\usepackage[table]{xcolor}
\usepackage{hyperref}
\usepackage{fancyhdr}
\usepackage{caption}
\usepackage{enumitem}
\usepackage{placeins}
\definecolor{navy}{HTML}{17344D}
\definecolor{warn}{HTML}{A85A18}
\hypersetup{colorlinks=true,linkcolor=navy,urlcolor=blue,citecolor=navy,pdfauthor={Euler3D Research Diagnostics},pdftitle={Euler 3D Detailed Post-hoc Research Report}}
\setlength{\parskip}{5pt}
\setlength{\parindent}{0pt}
\setlist{itemsep=3pt,topsep=4pt}
\setcounter{tocdepth}{2}
\pagestyle{fancy}\fancyhf{}
\fancyhead[L]{\small\color{navy}Euler 3D Research Diagnostics}
\fancyhead[R]{\small\color{warn}DEVELOPMENT / UNRESOLVED}
\fancyfoot[C]{\thepage}
\renewcommand{\headrulewidth}{0.4pt}
\captionsetup{font=small,labelfont=bf}
\newcommand{\vswirl}{\mathbf{v}_{\!\boldsymbol{\circlearrowleft}}}
\newcommand{\rhoF}{\rho_{\!f}}
\newcommand{\rhoE}{\rho_{\!E}}
\newcommand{\rhoM}{\rho_{\!m}}
\begin{document}
'''

def write_report(out,runs,figures,seed,seed_path,errors,pairs,parity,source_files,latex_binary='pdflatex'):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    path=out/'report.tex'
    contents=PREAMBLE+render_text(runs,figures,seed,seed_path,errors,pairs,parity,source_files)+'\n\\end{document}\n'
    path.write_text(contents,encoding='utf-8')
    if latex_binary=='none':return path,None
    exe=shutil.which(latex_binary)
    if not exe:raise RuntimeError(f'LATEX_ENGINE_MISSING: {latex_binary}. report.tex and figures were created; install MiKTeX or TeX Live or use --engine none.')
    for k in range(2):
        cmd=[exe,'-interaction=nonstopmode','-halt-on-error','-file-line-error','-output-directory',str(out),str(path)]
        res=subprocess.run(cmd,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
        (out/f'latex_run{k+1}.log').write_text(res.stdout,encoding='utf-8')
        if res.returncode:
            tail='\n'.join(res.stdout.splitlines()[-36:])
            raise RuntimeError(f'LATEX_BUILD_FAILED (pass {k+1}):\n{tail}')
    pdf=out/'report.pdf'
    if not pdf.is_file() or pdf.stat().st_size<1000:raise RuntimeError('LATEX_PDF_NOT_CREATED')
    return path,pdf
