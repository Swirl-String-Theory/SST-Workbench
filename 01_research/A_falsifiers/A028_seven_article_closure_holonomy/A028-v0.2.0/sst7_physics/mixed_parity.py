"""Independent Euler float64 / XPU complex64 evidence parity, no false physical PASS."""
from __future__ import annotations
import argparse,json
from pathlib import Path
import numpy as np
from .campaign import jsonwrite

def compare(cdir,gdir):
    c=Path(cdir);g=Path(gdir)
    for p in [c/'RUN_MANIFEST.json',g/'RUN_MANIFEST.json',c/'passive_trajectories.npz',g/'passive_trajectories.npz']:
        if not p.is_file():return {'status':'NOT_EVALUABLE','missing':str(p)}
    cm=json.loads((c/'RUN_MANIFEST.json').read_text());gm=json.loads((g/'RUN_MANIFEST.json').read_text())
    if gm.get('backend_actually_executed')!='torch_xpu_complex64' or not gm.get('gpu_scientific_executed'):
        return {'status':'GPU_NOT_EXECUTED','reason':'No verified Intel XPU Euler evolution'}
    for key in ['scenario','n','t_final','dt','sigma_euler_Gaussian','box_length']:
        if cm[key]!=gm[key]:return {'status':'FAIL_CONFIGURATION_MISMATCH','key':key,'cpu':cm[key],'gpu':gm[key]}
    with np.load(c/'passive_trajectories.npz',allow_pickle=False) as u,np.load(g/'passive_trajectories.npz',allow_pickle=False) as v:
        a=u['points'];b=v['points'];ta=u['times'];tb=v['times']
    if a.shape!=b.shape or ta.shape!=tb.shape:return {'status':'FAIL_SHAPE_MISMATCH'}
    if not np.allclose(ta,tb,rtol=0,atol=1e-12):return {'status':'FAIL_TIME_MISMATCH'}
    if not np.allclose(a[0],b[0],rtol=0,atol=1e-6):return {'status':'FAIL_INITIAL_MARKER_MISMATCH'}
    scale=max(np.sqrt(np.mean(np.sum((a[0]-a[0].mean(axis=0))**2,axis=-1))),1e-30)
    err=np.sqrt(np.mean(np.sum((a-b)**2,axis=-1),axis=-1))/scale
    out={'status':'INDEPENDENT_SOLVER_SCREEN_ONLY','scenario':cm['scenario'],'t_final':float(ta[-1]),
         'n_points':int(a.shape[1]),'times':ta.tolist(),'normalized_rms_error_series':err.tolist(),
         'maximum_normalized_mismatch':float(np.max(err)),
         'cpu_backend':'NUMPY_FP64_PINNED_A075_EULER','gpu_backend':'TORCH_XPU_COMPLEX64_PINNED_ETG_0.4.0',
         'physically_certified':False,
         'critical_warning':'This tests field-integrated passive markers, NOT material vortex identity or leapfrogging stability.'}
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--cpu',required=True);p.add_argument('--gpu',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();result=compare(a.cpu,a.gpu);jsonwrite(a.out,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['times','normalized_rms_error_series']},indent=2))
    if result['status']!='INDEPENDENT_SOLVER_SCREEN_ONLY':raise SystemExit(3)
if __name__=='__main__':main()
