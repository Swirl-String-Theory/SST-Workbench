"""Optional visual smoke diagnostics for 3-D vorticity snapshots; NOT a knot-topology test."""
from pathlib import Path
import numpy as np


def render_vorticity(npz_path,output=None,phase='final',quantile=.975,show=False):
    import matplotlib
    if not show:matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    src=Path(npz_path)
    d=np.load(src)
    w=d['omega_'+phase]
    n=w.shape[1];box=float(d['box'])
    amp=np.sqrt(np.sum(w*w,axis=0))
    cutoff=np.quantile(amp,quantile)
    mask=amp>=cutoff
    ijk=np.argwhere(mask)
    coords=(ijk+0.5)*box/n-box/2
    a=amp[mask]
    fig=plt.figure(figsize=(7,6))
    ax=fig.add_subplot(111,projection='3d')
    im=ax.scatter(coords[:,0],coords[:,1],coords[:,2],c=a,s=3,alpha=.75,cmap='viridis',rasterized=True)
    fig.colorbar(im,ax=ax,shrink=.7,label='|vorticity| (simulation units)')
    ax.set(xlabel='x',ylabel='y',zlabel='z',title=f'{phase} vorticity | n={n}, box={box:g} | threshold q={quantile:g}')
    ax.set_box_aspect((1,1,1))
    if output is None:output=src.with_name('vorticity_'+phase+'.png')
    fig.savefig(output,dpi=170,bbox_inches='tight')
    if show:plt.show()
    plt.close(fig)
    return str(output)
