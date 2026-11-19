"""Opt-in, bounded-memory local audits of actual 3D NPZ fields.

Reads at most initial/end snapshots from original ZIPs and output folders.
Uses a temporary file for nested compressed ZIP members, no arbitrary pickle.
Never labels this as a full Euler certification.
"""
from __future__ import annotations
import csv,io,math,shutil,tempfile,zipfile
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import numpy as np

@dataclass
class Snapshot:
    source:Path
    member:str
    from_zip:bool
    n:int


def index_sources(sources):
    """Map exact run identifiers to snapshot references, independent of raw field sizes."""
    out=defaultdict(list);problems=[]
    for src in sources:
        p=Path(src).expanduser()
        if not p.exists():continue
        if p.is_file() and p.suffix.lower()=='.zip':
            try:
                with zipfile.ZipFile(p) as z:
                    for f in z.infolist():
                        if f.is_dir() or not Path(f.filename).name.startswith('field_step_') or not f.filename.endswith('.npz'):continue
                        parent=Path(f.filename).parent.name or p.stem
                        out[parent].append(Snapshot(p,f.filename,True,f.file_size))
            except (OSError,zipfile.BadZipFile) as e:problems.append(f'ZIP_INDEX_FAILED {p}: {e}')
        elif p.is_dir():
            for f in p.rglob('field_step_*.npz'):
                name=f.parent.name
                out[name].append(Snapshot(f,'',False,f.stat().st_size))
    for x in out.values():x.sort(key=lambda v:v.member if v.from_zip else v.source.name)
    return dict(out),problems

@contextmanager
def _materialize(snapshot,max_member_bytes):
    if snapshot.n > max_member_bytes:
        raise RuntimeError(f'SNAPSHOT_MEMBER_TOO_LARGE: {snapshot.n} bytes > {max_member_bytes}')
    if not snapshot.from_zip:
        yield snapshot.source
        return
    with tempfile.TemporaryDirectory(prefix='sst_euler_field_') as td:
        file=Path(td)/'field.npz'
        with zipfile.ZipFile(snapshot.source) as z, z.open(snapshot.member,'r') as inp, file.open('wb') as dst:
            shutil.copyfileobj(inp,dst,1024*1024)
        yield file

def _safe_fields(snapshot,max_member_bytes):
    with _materialize(snapshot,max_member_bytes) as path:
        with np.load(path,allow_pickle=False) as z:
            if not {'omega','velocity','t','box'} <= set(z.files):raise ValueError('NPZ_KEYS_NOT_AVAILABLE')
            omega=z['omega'];vel=z['velocity']
            t=float(z['t']);box=float(z['box'])
            if omega.ndim!=4 or vel.shape!=omega.shape or omega.shape[0]!=3 or len(set(omega.shape[1:]))!=1:
                raise ValueError('INCOMPATIBLE_FIELD_ARRAYS')
            if not (np.isfinite(omega).all() and np.isfinite(vel).all() and math.isfinite(t) and math.isfinite(box)):
                raise ValueError('NONFINITE_FIELD_ARRAY')
            return {'omega':omega,'velocity':vel,'t':t,'box':box,'n':omega.shape[1]}

def _diff(a,b):
    if a.shape!=b.shape:raise ValueError('FIELD_ARRAY_SHAPE_MISMATCH')
    da=a.astype('float64')-b.astype('float64')
    return float(np.linalg.norm(da.ravel())/max(np.linalg.norm(a.astype('float64').ravel()),1e-30))

def _restrict_fine(fine,coarse_n):
    from scipy.ndimage import map_coordinates
    nf=fine.shape[1]
    # Grid cells are centered at (i+0.5)*box/N-box/2. For matching box:
    # fine-coordinate index = ((i+.5)*Nf/Nc-.5).
    c=(np.arange(coarse_n,dtype='float64')+.5)*(nf/coarse_n)-.5
    yy,zz=np.meshgrid(c,c,indexing='ij')
    result=np.empty((3,coarse_n,coarse_n,coarse_n),dtype='float64')
    for i,xx in enumerate(c):
        xyz=np.stack([np.full_like(yy,xx),yy,zz])
        for k in range(3):result[k,i]=map_coordinates(fine[k],xyz,order=1,mode='nearest',prefilter=False)
    return result

def _memory_check(n1,n2,max_gib):
    # 2 vector fields (omega+u), 3 components each, FP64 conservative,
    # two runs and one interpolation result, plus transient arrays.
    upper=8*3*2*(n1**3+n2**3)+8*3*n1**3+8*3*n1**2*8
    upper*=2.2
    if upper>max_gib*2**30:raise MemoryError(f'PREDICTED_MEMORY_{upper/2**30:.2f}_GiB_EXCEEDS_{max_gib:g}_GiB')

def _pair_snapshots(runa,runb,index,max_member_bytes,max_gib,spatial=False):
    aa=index.get(runa.name,[]);bb=index.get(runb.name,[])
    if not aa or not bb:return None,'SNAPSHOT_NOT_FOUND'
    _memory_check(runa.n,runb.n,max_gib)
    if not spatial:
        # Matched snapshot step index: first or final; choose end for published parity.
        x,y=aa[-1],bb[-1]
    else:x,y=aa[-1],bb[-1]
    a=_safe_fields(x,max_member_bytes);b=_safe_fields(y,max_member_bytes)
    if abs(a['box']-b['box'])>1e-9:return None,'BOX_MISMATCH'
    if abs(a['t']-b['t'])>max(1e-8,1e-5*max(abs(a['t']),abs(b['t']))):return None,'TIME_MISMATCH'
    if spatial:
        if a['n']>b['n']:a,b=b,a
        w=_restrict_fine(b['omega'],a['n']);u=_restrict_fine(b['velocity'],a['n'])
        return {'t':a['t'],'coarse':a['n'],'fine':b['n'],'omega':_diff(a['omega'],w),
                'velocity':_diff(a['velocity'],u)},None
    if a['n']!=b['n']:return None,'BACKEND_N_MISMATCH'
    return {'t':a['t'],'grid':a['n'],'box':a['box'],'omega':_diff(a['omega'],b['omega']),
            'velocity':_diff(a['velocity'],b['velocity'])},None

def audit(sources,runs,out,max_member_gib=1.0,max_mem_gib=4.0,max_pairs=14,max_grid=196):
    index,problems=index_sources(sources)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    # Avoid duplicate experiments; preserve the latest source identity for each distinct run name.
    eligible={r.name:r for r in runs if r.completed and r.n and r.n<=max_grid and r.name in index}
    byphysics=defaultdict(list)
    for r in eligible.values():byphysics[r.physical_key].append(r)
    spatial=[];backend=[];count=0
    for key,rr in byphysics.items():
        for b in ('xpu','cuda','numpy','numpy-fp64'):
            g=sorted([r for r in rr if r.backend==b],key=lambda x:x.n)
            uniq={r.n:r for r in g};g=sorted(uniq.values(),key=lambda x:x.n)
            for a,bb in zip(g,g[1:]):
                if count>=max_pairs:break
                try:
                    result,error=_pair_snapshots(a,bb,index,int(max_member_gib*2**30),max_mem_gib,spatial=True)
                    if error:problems.append(f'{a.name}/{bb.name}: {error}')
                    elif result:spatial.append({**result,'source':'LOCALLY_RECOMPUTED_FROM_NPZ','backend':b,'run_coarse':a.name,'run_fine':bb.name})
                except (ValueError,MemoryError,RuntimeError,OSError,zipfile.BadZipFile) as exc:problems.append(f'{a.name}/{bb.name}: {type(exc).__name__}: {exc}')
                count+=1
        for n in sorted({r.n for r in rr}):
            cpus=[r for r in rr if r.n==n and r.backend.startswith('numpy')]
            gpus=[r for r in rr if r.n==n and r.backend in ('xpu','cuda')]
            if not cpus or not gpus or count>=max_pairs:continue
            a,bb=cpus[-1],gpus[-1]
            try:
                result,error=_pair_snapshots(a,bb,index,int(max_member_gib*2**30),max_mem_gib,spatial=False)
                if error:problems.append(f'{a.name}/{bb.name}: {error}')
                elif result:backend.append({**result,'source':'LOCALLY_RECOMPUTED_FROM_NPZ','cpu_run':a.name,'gpu_run':bb.name})
            except (ValueError,MemoryError,RuntimeError,OSError,zipfile.BadZipFile) as exc:problems.append(f'{a.name}/{bb.name}: {type(exc).__name__}: {exc}')
            count+=1
        if count>=max_pairs:break
    if spatial:
        with (out/'locally_computed_spatial_field_pairs.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(spatial[0]));w.writeheader();w.writerows(spatial)
    if backend:
        with (out/'locally_computed_backend_parity.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(backend[0]));w.writeheader();w.writerows(backend)
    return spatial,backend,problems

def visualize_one_field(sources,runs,fig_dir,max_member_gib=1.0,max_mem_gib=4.0,max_grid=196):
    """Create honest images from one actual final-step NPZ; optional and memory-bounded."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from .figures import BLUE,NAVY
    index,errors=index_sources(sources)
    eligible=[r for r in runs if r.completed and r.n is not None and r.n<=max_grid and index.get(r.name)]
    if not eligible:return None,errors+['NO_COMPLETE_RAW_FIELD_SNAPSHOT_TO_VISUALIZE']
    eligible.sort(key=lambda r:(int('Ruban T(2,3) B0=77/500' in r.config.get('preset','')),r.n,r.name),reverse=True)
    selected=eligible[0]
    _memory_check(selected.n,selected.n,max_mem_gib)
    try:fld=_safe_fields(index[selected.name][-1],int(max_member_gib*2**30))
    except (OSError,RuntimeError,ValueError,MemoryError) as exc:return None,errors+[f'FIELD_PLOT_SKIPPED: {exc}']
    w=fld['omega'];u=fld['velocity'];n=fld['n'];box=fld['box'];h=box/n
    ma=np.sqrt(np.sum(w.astype('float64')**2,axis=0))
    vu=np.sqrt(np.sum(u.astype('float64')**2,axis=0))
    fig_dir=Path(fig_dir);fig_dir.mkdir(parents=True,exist_ok=True)
    # Honest axis-equal 3D sampled point cloud. No implied material tube surface.
    sample=np.unique(np.linspace(0,n-1,min(55,n)).round().astype('int'))
    cut=ma[np.ix_(sample,sample,sample)]
    thresh=float(np.quantile(cut,.985)) if np.any(cut>0) else 0
    ijk=np.argwhere(cut>thresh)
    if len(ijk)>6000:ijk=ijk[::max(1,len(ijk)//6000)]
    x=(sample[ijk]+.5)*h-box/2 if len(ijk) else np.zeros((0,3))
    fig=plt.figure(figsize=(8.2,6.7));ax=fig.add_subplot(111,projection='3d')
    if len(x):
        cf=ax.scatter(x[:,0],x[:,1],x[:,2],c=cut[tuple(ijk.T)],cmap='viridis',s=5,alpha=.72,rasterized=True)
        fig.colorbar(cf,ax=ax,shrink=.65,label=r'$|\omega|$ (solver units)')
    for axis in ('x','y','z'):getattr(ax,f'set_{axis}lim')((-box/2,box/2))
    ax.set_box_aspect((1,1,1));ax.set_xlabel('x');ax.set_ylabel('y');ax.set_zlabel('z')
    ax.set_title(f'Actual vorticity field (sampled top 1.5%), {selected.backend}, N={n}, t={fld["t"]:.6g}\nXYZ metric scale 1:1:1; not a tracked material surface',color=NAVY,fontsize=11)
    path3=fig_dir/'actual_omega_cloud_equal_xyz.png';fig.savefig(path3,dpi=160,bbox_inches='tight');plt.close(fig)
    mid=n//2
    fig,axs=plt.subplots(1,2,figsize=(11.8,5),constrained_layout=True)
    for ax,arr,title in [(axs[0],ma[:,:,mid],'Vorticity magnitude'),(axs[1],vu[:,:,mid],'Velocity magnitude')]:
        im=ax.imshow(arr.T,origin='lower',extent=(-box/2,box/2,-box/2,box/2),cmap='viridis',aspect='equal')
        fig.colorbar(im,ax=ax,shrink=.72);ax.set_xlabel('x');ax.set_ylabel('y');ax.set_title(title)
    fig.suptitle(f'Measured midpoint XY sections, {selected.backend}, N={n}, z≈0, t={fld["t"]:.6g}',fontsize=11,color=NAVY)
    path2=fig_dir/'actual_field_xy_sections.png';fig.savefig(path2,dpi=160,bbox_inches='tight');plt.close(fig)
    return {'cloud':path3,'slices':path2,'run':selected.name,'n':n,'backend':selected.backend,'time':fld['t']},errors
