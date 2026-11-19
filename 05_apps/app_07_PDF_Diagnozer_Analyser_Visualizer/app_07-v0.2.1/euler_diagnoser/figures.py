"""Publication quality plots. XYZ axes are physically equal: aspect=(1,1,1)."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .ingest import cohorts,asnum

NAVY='#132c44'; CYAN='#168b9c'; BLUE='#2b658f'; ORANGE='#c3772b'; PURPLE='#7459a8'; GREEN='#3b806b'

def style(ax):
    ax.grid(alpha=.18);ax.spines[['top','right']].set_visible(False)
    ax.tick_params(labelsize=8)

def save(fig,dst):
    fig.savefig(dst,dpi=175,bbox_inches='tight',facecolor='white');plt.close(fig)
    return Path(dst)

def seed_xyz(points,folder):
    p=np.asarray(points)
    extent=float(np.max(abs(p))) * 1.055
    fig=plt.figure(figsize=(12.5,4.5),constrained_layout=True)
    views=[('Isometric view',26,-64),('Top view',90,-90),('Side view',0,-90)]
    t=np.linspace(0,1,len(p),endpoint=False)
    for i,(title,el,az) in enumerate(views):
        ax=fig.add_subplot(1,3,i+1,projection='3d')
        # Scatter suppressed for large seeds; use a naturally varying main curve.
        ax.plot(p[:,0],p[:,1],p[:,2],color=BLUE,lw=1.75,alpha=.86)
        ax.scatter(p[::max(1,len(p)//90),0],p[::max(1,len(p)//90),1],p[::max(1,len(p)//90),2],
                   s=3.0,c=np.linspace(0,1,len(p[::max(1,len(p)//90)])),cmap='viridis',alpha=.82)
        for axis in ('x','y','z'):
            getattr(ax,f'set_{axis}lim')((-extent,extent))
        ax.set_box_aspect((1,1,1))
        ax.set_xlabel('x',fontsize=9,labelpad=-5);ax.set_ylabel('y',fontsize=9,labelpad=-5);ax.set_zlabel('z',fontsize=9,labelpad=-6)
        ax.set_title(title,fontsize=11,color=NAVY,pad=8)
        ax.view_init(elev=el,azim=az)
        ax.tick_params(labelsize=6,pad=-4)
    fig.suptitle('Ruban T(2,3) centerline | identical scale on x, y and z',fontsize=14,color=NAVY)
    return save(fig,folder/'seed_3d_equal_xyz.png')

def seed_projections(points,folder):
    p=np.asarray(points);pairs=[(0,1,'XY projection'),(0,2,'XZ projection'),(1,2,'YZ projection')]
    fig,axs=plt.subplots(1,3,figsize=(11.6,3.8),constrained_layout=True)
    for ax,(i,j,name) in zip(axs,pairs):
        ax.plot(p[:,i],p[:,j],lw=1.15,color=BLUE)
        ax.set_aspect('equal',adjustable='box')
        ax.set_title(name);ax.set_xlabel('xyz'[i]);ax.set_ylabel('xyz'[j]);style(ax)
    fig.suptitle('Coordinate projections (metric aspect 1:1 in every plane)',fontsize=13,color=NAVY)
    return save(fig,folder/'seed_projections.png')

def seed_amplitude(folder):
    t=np.linspace(0,2*np.pi,2000)
    fig,axs=plt.subplots(1,2,figsize=(11.4,3.5),constrained_layout=True)
    for b,c in [(0.10,BLUE),(0.154,GREEN),(0.20,ORANGE)]:
        r=1+b*np.sin(3*t);z=b*np.cos(3*t)
        axs[0].plot(t/(2*np.pi),r,label=f'B0={b:g}',lw=1.7,color=c)
        axs[1].plot(t/(2*np.pi),z,label=f'B0={b:g}',lw=1.7,color=c)
    for a in axs:
        a.set_xlabel(r'$\theta/(2\pi)$');a.legend(fontsize=8);style(a)
    axs[0].set_ylabel(r'$r(\theta)$');axs[1].set_ylabel(r'$z(\theta)$')
    axs[0].set_title('Toroidal radius modulation');axs[1].set_title('Vertical displacement')
    return save(fig,folder/'b0_principle.png')

def status_chart(runs,folder):
    from collections import Counter
    cnt=Counter(r.status for r in runs)
    fig,ax=plt.subplots(figsize=(11.6,3.5),constrained_layout=True)
    names=list(cnt);val=[cnt[n] for n in names]
    bars=ax.barh(range(len(names)),val,color=[GREEN if n=='COMPLETED_EXPLORATORY' else ORANGE for n in names])
    ax.set_yticks(range(len(names)),[s.replace('_',' ') for s in names]);ax.invert_yaxis();ax.set_xlabel('Number of run ledgers')
    for bar,n in zip(bars,val):ax.text(bar.get_width()+.3,bar.get_y()+bar.get_height()/2,str(n),va='center',fontsize=8)
    ax.set_xlim(0,max(val+[1])*1.17);style(ax);ax.set_title('Run classification: completed versus incomplete')
    return save(fig,folder/'run_status.png')

def plot_trend(runs,folder,metric,filename,title,ylabel):
    good=[r for r in runs if r.completed and r.n is not None and getattr(r,metric) is not None]
    if not good:return None
    fig,ax=plt.subplots(figsize=(10.9,3.6),constrained_layout=True)
    for b,marker,col in [('xpu','o',CYAN),('numpy','s',ORANGE),('cuda','^',PURPLE),('numpy-fp64','x',GREEN)]:
        rr=[r for r in good if r.backend==b]
        if rr:ax.scatter([r.n for r in rr],[getattr(r,metric) for r in rr],label=b,s=35,c=col,marker=marker,alpha=.79)
    ax.set_xlabel('Grid points per axis N');ax.set_ylabel(ylabel);ax.set_title(title,color=NAVY);style(ax);ax.legend(fontsize=8)
    return save(fig,folder/filename)

def plot_cohorts(groups,folder):
    images=[]
    for ci,(backend,rs) in enumerate(groups[:8]):
        fig,axs=plt.subplots(1,3,figsize=(12,3.35),constrained_layout=True)
        n=[r.n for r in rs]
        proj=[r.projection if r.projection is not None else np.nan for r in rs]
        gap=[r.gap if r.gap is not None else np.nan for r in rs]
        samples=[r.resolution if r.resolution is not None else np.nan for r in rs]
        for ax,y,title,ylabel,c in zip(axs,[proj,gap,samples],
          ['Initial reconstruction change','Energy diagnostic mismatch','Core resolution'],
          ['relative change (%)','relative mismatch (%)',r'$\sigma/h$'],[CYAN,ORANGE,GREEN]):
            ax.plot(n,y,'-o',color=c,lw=1.6,ms=5);ax.set_xlabel('Grid N');ax.set_ylabel(ylabel);ax.set_title(title,fontsize=10);style(ax)
        if all(np.isfinite(samples)):axs[2].axhline(1.5,ls='--',color=ORANGE,lw=1,label='GUI minimum');axs[2].legend(fontsize=7)
        fig.suptitle(f'Matched campaign {ci+1} | {backend} | box {rs[0].box:g} | sigma {rs[0].sigma:g} | dt cap {rs[0].dt:g} | t final {rs[0].final:g}',fontsize=10.8,color=NAVY)
        images.append(save(fig,folder/f'cohort_{ci+1:02d}.png'))
    return images

def plot_timecourses(runs,folder):
    unique={}
    for r in sorted(runs,key=lambda r:len(r.diagnostics)):
        if r.completed and r.n is not None and len(r.diagnostics)>=3:
            unique[(r.backend,r.n,r.box,r.sigma,r.dt,r.final)]=r
    rr=sorted(unique.values(),key=lambda r:r.n or 0,reverse=True)
    if not rr:return []
    # Pick distinct representatives, high N first, one from each backend
    picked=[];backends=set()
    for r in rr:
        if r.backend in backends:continue
        picked.append(r);backends.add(r.backend)
        if len(picked)>=2:break
    figs=[]
    keys=[('energy_u2_inside_box',r'$E_u$', 'Kinetic energy inside box'),
          ('helicity_inside_box',r'$\mathcal{H}$','Helicity inside box'),
          ('enstrophy_inside_box',r'$\mathcal{Z}$','Volumetric enstrophy'),
          ('div_u_max',r'$\|\nabla\cdot u\|_\infty$','Divergence diagnostic')]
    for name,ylabel,title in keys:
        fig,ax=plt.subplots(figsize=(10.8,3.15),constrained_layout=True)
        used=False
        for r in picked:
            vals=[(asnum(d.get('time')),asnum(d.get(name))) for d in r.diagnostics]
            vals=[(t,v) for t,v in vals if t is not None and v is not None]
            if len(vals)<2:continue
            ax.plot([x[0] for x in vals],[x[1] for x in vals],label=f'{r.backend} N={r.n}',lw=1.4)
            used=True
        if not used:plt.close(fig);continue
        ax.set_title(title,color=NAVY);ax.set_xlabel('Solver time');ax.set_ylabel(ylabel);style(ax);ax.legend(fontsize=8)
        figs.append((name,save(fig,folder/f'timecourse_{name}.png')))
    return figs

def plot_field_csv(pairs,parity,folder):
    figs=[]
    if pairs:
        at=max(x['t'] for x in pairs)
        valid=[x for x in pairs if abs(x['t']-at)<1e-10]
        valid=sorted(valid,key=lambda x:(x['coarse'],x['fine']))
        labels=[f"{r['coarse']}-{r['fine']}" for r in valid]
        fig,ax=plt.subplots(figsize=(11.4,3.6),constrained_layout=True)
        x=np.arange(len(valid))
        ax.plot(x,[r['omega']*100 for r in valid],'-o',label='Vorticity',color=CYAN)
        ax.plot(x,[r['velocity']*100 for r in valid],'-s',label='Velocity',color=ORANGE)
        ax.set_xticks(x,labels,rotation=35,ha='right');ax.set_ylabel('Relative L2 mismatch (%)')
        ax.set_title(f'Cross-grid field comparisons at t={at:g} (evidence labeled)');style(ax);ax.legend()
        figs.append(('crossgrid',save(fig,folder/'external_crossgrid.png')))
    if parity:
        fig,ax=plt.subplots(figsize=(11.4,3.5),constrained_layout=True)
        for box in sorted({x['box'] for x in parity})[:8]:
            rr=sorted([x for x in parity if x['box']==box],key=lambda x:x['t'])
            ax.plot([x['t'] for x in rr],[x['omega'] for x in rr],label=f'box {box:g}')
        ax.set_yscale('log');ax.set_xlabel('Solver time');ax.set_ylabel('Relative L2 vorticity mismatch')
        ax.set_title('CPU / XPU field parity (evidence labeled)');style(ax);ax.legend()
        figs.append(('parity',save(fig,folder/'external_parity.png')))
    return figs

def flowchart(folder):
    fig,ax=plt.subplots(figsize=(11,2.5),constrained_layout=True)
    ax.set_xlim(0,10);ax.set_ylim(0,2);ax.axis('off')
    stages=['Run ZIP / JSON','Evidence inventory','Matched cohorts','Plots + LaTeX','PDF + gate ledger']
    for i,t in enumerate(stages):
        x=.15+i*2
        ax.add_patch(plt.Rectangle((x,.65),1.7,.75,facecolor='#e9f2f7',edgecolor=BLUE,lw=1.1))
        ax.text(x+.85,1.03,t,ha='center',va='center',fontsize=8.5,color=NAVY)
        if i<4:ax.annotate('',xy=(x+1.93,1.03),xytext=(x+1.72,1.03),arrowprops={'arrowstyle':'->','color':ORANGE})
    ax.set_title('Post-hoc evidence pipeline: no Euler rerun, no implicit physics promotion',fontsize=11,color=NAVY)
    return save(fig,folder/'pipeline.png')

def all_figures(runs,seed,folder,pairs=None,parity=None):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    fig={'seed3d':seed_xyz(seed,folder),'seed_projection':seed_projections(seed,folder),'b0':seed_amplitude(folder),
      'status':status_chart(runs,folder),'pipeline':flowchart(folder)}
    fig['projection']=plot_trend(runs,folder,'projection','projection_scatter.png','Initial solenoidal reconstruction versus N','Initial reconstruction change (%)')
    fig['gap']=plot_trend(runs,folder,'gap','energy_gap_scatter.png','Mismatch of two energy diagnostics','Initial relative mismatch (%)')
    fig['cohorts']=plot_cohorts(cohorts(runs),folder)
    fig['timecourses']=plot_timecourses(runs,folder)
    fig['field']=plot_field_csv(pairs or [],parity or [],folder)
    return fig
