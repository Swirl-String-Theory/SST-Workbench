"""Create a non-certifying visual report from recorded A078 pilot outputs.
Usage: python tools/plot_pilot.py [path/to/PILOT_METRICS.json] [destination.pdf]
The figure PDF is derived documentation, outside the frozen scientific protocol.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

ROOT=Path(__file__).resolve().parents[1]
def make(metrics_path:Path,destination:Path):
    metrics=json.loads(metrics_path.read_text(encoding='utf8'))
    base=metrics_path.parent
    arrays={p.stem:dict(np.load(p)) for p in sorted(base.glob('*.npz'))}
    if not arrays:raise FileNotFoundError('No diagnostic traces found beside PILOT_METRICS.json')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with PdfPages(destination) as pdf:
        for name,mode in [('A','one'),('B','several')]:
            x=arrays[f'{mode}_undeformed'];y=arrays[f'{mode}_history_deformed']
            distance=np.linalg.norm(x['trace']-y['trace'],axis=1)
            fig,ax=plt.subplots(figsize=(9.3,5.5))
            ax.plot(x['time'],distance,linewidth=2,label='Centroid history contrast')
            ax.set(title=f'{name} | {mode.title()} background: post-initial centroid separation',
                xlabel='Dimensionless evolution time',ylabel='Ring centroid separation (dimensionless)')
            ax.grid(alpha=.25)
            conf=metrics['contrasts'][mode]
            fig.text(.10,.04,f"WARNING: velocity mismatch = {conf['ring_velocity_mismatch_l2']:.6g}. This is not a matched-state memory demonstration.", fontsize=10)
            fig.subplots_adjust(bottom=.22);pdf.savefig(fig);plt.close(fig)
        fig,ax=plt.subplots(figsize=(9.3,5.5))
        x=arrays['one_history_deformed']
        for key,title in [('E_ring','Tracked rings'),('E_background','Background'),('E_interaction','Interaction'),('E_total','Total')]:
            ax.plot(x['time'], x[key]-x[key][0],label=title,linewidth=2)
        ax.set(title='C | Regularized model: energy redistribution from initial value',
            xlabel='Dimensionless evolution time',ylabel='Energy surrogate change (dimensionless)')
        ax.grid(alpha=.25);ax.legend(loc='best',fontsize=9)
        fig.text(.1,.035,'Conservative regularized centerline surrogate; NOT a certified 3D Euler energy flux.',fontsize=10)
        fig.subplots_adjust(bottom=.22);pdf.savefig(fig);plt.close(fig)
        fig,ax=plt.subplots(figsize=(9.3,5.5))
        cv=metrics['convergence']
        for dt in sorted(set(x['dt'] for x in cv),reverse=True):
            selected=sorted((x for x in cv if x['dt']==dt),key=lambda x:x['N'])
            ax.plot([x['N'] for x in selected],[x['relative_energy_drift'] for x in selected],marker='o',label=f'dt={dt:g}')
        ax.set(title='D | Energy-surrogate drift: resolution screening only',xlabel='Points per closed filament N',ylabel='Relative total-energy drift')
        ax.grid(alpha=.25);ax.legend()
        fig.text(.1,.035,'Not proof of spatial/temporal/finite-core convergence; fixed dimensionless T=0.048.',fontsize=10)
        fig.subplots_adjust(bottom=.22);pdf.savefig(fig);plt.close(fig)
    return destination
if __name__=='__main__':
    metrics=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'hidden_mode_memory_backflow_v0.1.0-outputs'/'science'/'analytic_control'/'PILOT_METRICS.json'
    destination=Path(sys.argv[2]) if len(sys.argv)>2 else ROOT.parent/'A078-v0.1.0_PILOT_DIAGNOSTICS.pdf'
    print(make(metrics,destination))
