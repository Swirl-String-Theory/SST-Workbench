"""CUDA adapter for the actual v0.4.0 Euler generator TorchField scientific kernel.
This is a new port/wrapper, not an upstream v0.4.0 CUDA provider nor a certified FP64 solve.
"""
from __future__ import annotations
import argparse,datetime,json,hashlib,sys,csv
from pathlib import Path
import numpy as np

def main():
    p=argparse.ArgumentParser();p.add_argument('--generator',required=True);p.add_argument('--a075',required=True)
    p.add_argument('--output-parent',required=True);p.add_argument('--grid',type=int,required=True)
    p.add_argument('--time',type=float,required=True);p.add_argument('--dt',type=float,required=True)
    p.add_argument('--markers',type=int,required=True);p.add_argument('--core',type=float,required=True)
    p.add_argument('--box-length',type=float,required=True);p.add_argument('--seed',type=int,required=True)
    a=p.parse_args()
    if a.dt<=0 or a.time<=0 or a.grid<16 or a.grid%2 or a.markers<16:raise ValueError('invalid input')
    from .contract import checked_sources
    att=checked_sources(a.generator,a.a075)
    sys.path.insert(0,str(Path(a.generator).resolve()))
    from resolver.adapters import Adapter
    from resolver.gpu_core import TorchField
    import torch
    if not torch.cuda.is_available():raise RuntimeError('CUDA_UNAVAILABLE - never fallback to CPU')
    dev=torch.device('cuda:0');name=torch.cuda.get_device_name(dev)
    if 'NVIDIA' not in name.upper() and not ('GTX' in name.upper() or 'RTX' in name.upper()):
        raise RuntimeError('CUDA_DEVICE_IDENTITY_UNVERIFIED: '+name)
    steps=int(np.ceil(a.time/a.dt));dt=a.time/steps
    source=Adapter('a075',Path(a.a075),a.grid,a075_geometry='ruban',a075_core=a.core,box_length=a.box_length)
    field=TorchField(source,dev)
    idx=np.linspace(0,len(source.marker_curve)-1,a.markers,dtype=np.int64)
    marks=np.asarray(source.marker_curve[idx],float)
    xhi=torch.as_tensor(marks.astype('float32'),device=dev)
    xlo=torch.as_tensor((marks-marks.astype('float32')).astype('float32'),device=dev)
    uh=field.uh
    pos=np.empty((steps+1,a.markers,3),float); vel=np.empty_like(pos)
    def snap():return xhi.detach().cpu().numpy().astype(float)+xlo.detach().cpu().numpy().astype(float)
    pos[0]=snap();vel[0]=field.interpolate(uh,xhi+xlo).detach().cpu().numpy()
    d0=field.diagnostics(uh);rows=[{'t':0.,**d0}];maxcfl=0.
    for k in range(steps):
        cfl=rows[-1]['max_velocity']*dt/field.dx
        if cfl>0.16:raise RuntimeError('CFL_LIMIT_BREACH '+str(cfl))
        maxcfl=max(maxcfl,cfl)
        uh,xhi,xlo=field.step(uh,xhi,xlo,dt,True)
        pos[k+1]=snap();vel[k+1]=field.interpolate(uh,xhi+xlo).detach().cpu().numpy()
        rows.append({'t':(k+1)*dt,**field.diagnostics(uh)})
    if not np.all(np.isfinite(pos)):raise FloatingPointError('NONFINITE_CUDA_POSITIONS')
    torch.cuda.synchronize()
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=Path(a.output_parent).resolve()/f'SaturationCuda_v0.2.0-outputs'/(f'a075_ruban_n{a.grid}_{stamp}')
    sub=out/'trial_0000';sub.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(sub/'trajectory.npz',times_solver=np.linspace(0,a.time,steps+1),
      positions_unwrapped_solver=pos,velocity_solver=vel,initial_seed_positions_solver=marks)
    with (sub/'conservation.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    maxerr=max(abs(r['energy']-d0['energy']) for r in rows)/max(abs(d0['energy']),1e-30)
    man={'schema':'SST-SATURATION-CUDA-TRAJECTORY-2','version':'v0.2.0','provider':'a075','case':'ruban',
      'device_type':'cuda','device_name':name,'actual_cuda_execution':True,'precision_authority':'FP32_COMPLEX64_EULER_DD32_TRACER_ONLY',
      'kernel_source':'EulerTrajectoryResolutionGenerator_v0.4.0/resolver/gpu_core.py:TorchField',
      'framework_version':'1.1.2','generator_provenance':att,'n':a.grid,'t_final':a.time,'dt':dt,'n_tracers':a.markers,
      'trials_summary':[{'max_cfl':maxcfl,'energy_drift_max_rel':maxerr}],
      'status':'GPU_EXECUTED_SCREEN_ONLY','physics_status':'UNRESOLVED_MATERIAL_VORTEX'}
    (out/'RUN_MANIFEST.json').write_text(json.dumps(man,indent=2,default=str))
    from .analysis import sha
    files={str(f.relative_to(out)):sha(f) for f in sorted(out.rglob('*')) if f.is_file()}
    (out/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':files},indent=2))
    print('CUDA_OUTPUT:',out,flush=True)
    return 0
if __name__=='__main__':raise SystemExit(main())
