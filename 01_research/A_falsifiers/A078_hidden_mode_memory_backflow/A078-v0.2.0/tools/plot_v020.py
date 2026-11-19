"""Post-run (not preregistered) visualization from frozen, audited blind outputs.
Does not mutate output manifest or scientific data. Run with optional output PDF.
"""
from __future__ import annotations
from pathlib import Path
import argparse,json,sys
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiment.ring_model import exact_match_pair,rk4_step


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT.parent/'A078-v0.2.0_PILOT_DIAGNOSTICS.pdf');p=parser.parse_args()
    out=ROOT/'hidden_mode_memory_backflow_v0.2.0-outputs'/'science'
    src=np.load(out/'matched_history'/'MATCHED_HISTORY_RAW.npz')
    run=json.loads((out/'matched_history'/'MATCHED_HISTORY_METRICS.json').read_text())
    conv=json.loads((out/'convergence'/'CONVERGENCE.json').read_text())
    p.output.parent.mkdir(exist_ok=True,parents=True)
    def stamp(fig):
        fig.text(.5,.015,'A078-v0.2.0 / REDUCED MODEL ONLY / NOT A 3D EULER CONCLUSION',ha='center',fontsize=8)
    with PdfPages(p.output) as pdf:
        fig,ax=plt.subplots(figsize=(8.3,6.6))
        y=src['observed_future_z'];labels=src['history_bits'];edges=src['histogram_edges']
        for c,n in ((0,'earlier state 0'),(1,'earlier state 1')):
            ax.hist(y[labels==c],bins=edges,alpha=.6,label=n,density=True)
        ax.set_xlabel('Measured z of observed ring 1 at T = 0.40 [dimensionless]')
        ax.set_ylabel('Histogram probability density')
        ax.set_title('Matched initial geometry and velocity: history-conditioned outcomes')
        ax.legend()
        fig.text(.12,.89,f"JSD={run['statistic']['JS_observed']:.4f} nat; permutation p={run['statistic']['permutation_p']:.3f}; negative-control p={run['identical_hidden_negative_control']['permutation_p']:.3f}",fontsize=10)
        stamp(fig);fig.tight_layout(rect=[0,.04,1,.84]);pdf.savefig(fig);plt.close(fig)
        fig,ax=plt.subplots(figsize=(8.3,6.6))
        x,gm,gp,_=exact_match_pair();times=np.linspace(0,.4,21)
        vals=[]
        for g in (gm,gp):
            cur=x.copy();s=[cur[0,1]]
            for _ in range(20):cur=rk4_step(cur,g,.02);s.append(cur[0,1])
            vals.append(np.array(s))
        ax.plot(times,vals[0],label='hidden circulation variant -')
        ax.plot(times,vals[1],label='hidden circulation variant +')
        ax.set_xlabel('Time [dimensionless]')
        ax.set_ylabel('Observed ring 1 axial position z')
        ax.set_title('Same X(0), same dX/dt(0), distinct hidden states')
        ax.legend();stamp(fig);fig.tight_layout(rect=[0,.04,1,.95]);pdf.savefig(fig);plt.close(fig)
        fig,ax=plt.subplots(figsize=(8.3,6.6))
        v=conv['temporal'];data=[(v[i]['dt'],v[i]['difference_to_next_l2']) for i in range(len(v)-1)]
        ax.loglog([x[0] for x in data],[x[1] for x in data],'o-',label='Difference to next timestep level')
        ax.set_xlabel('Time step Δt [dimensionless]')
        ax.set_ylabel('L2 difference of final observed rings')
        ax.set_title(f"Temporal numerical check; estimated order {conv['temporal_error_reduction_order']:.3f}")
        ax.legend();ax.grid(True,which='both',alpha=.2);stamp(fig);fig.tight_layout(rect=[0,.04,1,.95]);pdf.savefig(fig);plt.close(fig)
        fig,ax=plt.subplots(figsize=(8.3,6.6))
        v=conv['spatial'];data=[(v[i]['nseg'],v[i]['difference_to_next_l2']) for i in range(len(v)-1)]
        ax.plot([x[0] for x in data],[x[1] for x in data],'o-',label='Difference to next quadrature level')
        ax.axhline(5e-5,ls='--',label='Registered spatial tolerance')
        ax.set_yscale('log');ax.set_xlabel('Segments per ring')
        ax.set_ylabel('L2 difference of final observed rings')
        ax.set_title('Spatial-convergence gate FAIL / unclosed initial matching off-base resolution')
        ax.legend();ax.grid(True,which='both',alpha=.2);stamp(fig);fig.tight_layout(rect=[0,.04,1,.95]);pdf.savefig(fig);plt.close(fig)
    print(p.output)
if __name__=='__main__':main()
