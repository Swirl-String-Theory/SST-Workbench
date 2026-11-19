"""Optional visualization of exploratory time traces."""
import argparse, csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

parser=argparse.ArgumentParser()
parser.add_argument('--out',default='outputs')
a=parser.parse_args()
o=Path(a.out)
fig,axs=plt.subplots(2,1,figsize=(8.2,7),sharex=True,constrained_layout=True)
for label,sty in [('symmetric','-'),('shifted','--')]:
    with (o/f'{label}_trace.csv').open() as f:
        rows=list(csv.DictReader(f))
    t=np.array([float(r['t']) for r in rows]); r1=np.array([float(r['radius_mean_1']) for r in rows]);r2=np.array([float(r['radius_mean_2']) for r in rows]);
    axs[0].plot(t,r1,sty,label=f'{label}: helix 1')
    axs[0].plot(t,r2,sty,label=f'{label}: helix 2')
    phases=np.array([float(r['phase_diff']) for r in rows])
    axs[1].plot(t,np.unwrap(phases),sty,label=label)
axs[0].set_ylabel('Mean helix radius [dimensionless]')
axs[1].set_ylabel('Unwrapped relative helical phase [rad]')
axs[1].set_xlabel('Model time [dimensionless]')
axs[0].legend(ncol=2,fontsize=8);axs[1].legend(fontsize=8)
axs[0].grid(alpha=.25);axs[1].grid(alpha=.25)
fig.suptitle('Exploratory two-helix filament model — not Euler-certified')
fig.savefig(o/'helices_trace.png',dpi=150)
plt.close(fig)
print(o/'helices_trace.png')
