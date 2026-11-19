"""Genuine mixed Ruban + unknot full-grid Euler using unchanged ETG 0.4.0 kernels.

The source-pinned A075 Euler3D/Adapter and TorchField are reused read-only.
We add divergence-free Gaussian tube vorticity only through an explicit initial
condition adapter. Neither the A075 nor the ETG v0.4.0 code is rewritten.

This is a new independent SST7 research initial condition, not the published
Ruban model. Euler Gaussian core width sigma != Ruban filament delta.
"""
from __future__ import annotations
import argparse,json,math,sys
from pathlib import Path
import numpy as np
from .seeds import ring
from .external import preflight,sha256
from .campaign import jsonwrite
from .fields import differential

MODES=['ruban_isolated','ruban_plus_unknot','ruban_plus_two_unknots',
       'ruban_plus_opposite_unknot','leapfrog_pair','leapfrog_pair_opposite','leapfrog_far_null']

def tubes(mode,nseg=192):
    # All positions in normalized R0=1 A075 coordinate system; Gamma=2pi.
    # Opposite is an explicit circulation null, not a model calibration.
    R=.80; g=2*np.pi
    if mode=='ruban_isolated':return []
    if mode=='ruban_plus_unknot':return [(ring(nseg,R,.80),g)]
    if mode=='ruban_plus_two_unknots':return [(ring(nseg,R,.80),g),(ring(nseg,R,-.80),g)]
    if mode=='ruban_plus_opposite_unknot':return [(ring(nseg,R,.80),-g)]
    if mode=='leapfrog_pair':return [(ring(nseg,.70,-.20),g),(ring(nseg,.70,.20),g)]
    if mode=='leapfrog_pair_opposite':return [(ring(nseg,.70,-.20),g),(ring(nseg,.70,.20),-g)]
    if mode=='leapfrog_far_null':return [(ring(nseg,.70,-1.20),g),(ring(nseg,.70,1.20),g)]
    raise ValueError('unrecognized geometry mode')

def smooth_tube_omega(centers,grid,n,box_length,sigma):
    """Weighted Gaussian convolution of 1-D circulation measure on periodic grid.

    omega [T^-1] = Gamma int tangent dl (2*pi*sigma^2)^(-3/2)
                            exp(-|x-X|^2/(2*sigma^2)).
    """
    if sigma<=0 or box_length<=0:raise ValueError('positive core and box required')
    x0=-box_length/2 + box_length/(2*n)
    xs=x0+np.arange(n)*box_length/n
    X,Y,Z=np.meshgrid(xs,xs,xs,indexing='ij')
    coords=np.stack([X,Y,Z],axis=-1)
    omega=np.zeros((*coords.shape[:3],3),np.float64)
    factor=(2*np.pi*sigma**2)**(-1.5)
    for pts,gamma in centers:
        diff=np.roll(pts,-1,axis=0)-pts
        mid=pts+.5*diff
        for p,dl in zip(mid,diff):
            d=coords-p
            d-=box_length*np.rint(d/box_length)
            ker=np.exp(-np.sum(d*d,axis=-1)/(2*sigma*sigma))*factor
            omega+=gamma*ker[...,None]*dl
    return omega

def induction_hat(a,omega):
    """A075 velocity spectral representation: uhat=i k cross omegahat / k^2."""
    sim=a.sim
    what=sim.fft(omega)
    k=sim.k
    # Helmholtz inverse-curl operator, projected to solenoidal, k=0 zero.
    u=np.stack([1j*(k[1]*what[...,2]-k[2]*what[...,1])/sim.k2safe,
                1j*(k[2]*what[...,0]-k[0]*what[...,2])/sim.k2safe,
                1j*(k[0]*what[...,1]-k[1]*what[...,0])/sim.k2safe],axis=-1)
    return sim.project(u)

def local_diagnostics(v,a,sigma,unit='SOLVER_NONDIMENSIONAL'):
    f=differential(v,a.L)
    # Important: reconstructed pressure is not an independently measured field.
    return f

def ring_vorticity_peaks(w,L,sigma):
    """Unlabelled 2-D |omega_phi| maxima; NOT persistent material-core identity."""
    n=w.shape[0];dx=L/n;coord=-L/2+(np.arange(n)+.5)*dx
    X,Y,Z=np.meshgrid(coord,coord,coord,indexing='ij')
    radius=np.sqrt(X*X+Y*Y)
    wphi=(-w[...,0]*Y+w[...,1]*X)/np.maximum(radius,1e-12)
    ri=np.floor(radius/dx).astype(int);ri=np.clip(ri,0,n-1)
    zi=np.broadcast_to(np.arange(n)[None,None,:],(n,n,n))
    accum=np.zeros((n,n));count=np.zeros_like(accum)
    np.add.at(accum,(ri.ravel(),zi.ravel()),np.abs(wphi).ravel())
    np.add.at(count,(ri.ravel(),zi.ravel()),1)
    hist=accum/np.maximum(count,1)
    # Smoothing does not affect Euler evolution, only analysis.
    hh=(hist+np.roll(hist,1,axis=0)+np.roll(hist,-1,axis=0)
       +np.roll(hist,1,axis=1)+np.roll(hist,-1,axis=1))/5
    chosen=[];work=hh.copy()
    for _ in range(2):
        ir,iz=np.unravel_index(np.argmax(work),work.shape)
        if work[ir,iz]<=0:break
        chosen.append({'R':float((ir+.5)*dx),'z':float(coord[iz]),'amplitude_proxy':float(work[ir,iz])})
        rr,zz=np.ogrid[:n,:n]
        work[((rr-ir)*dx)**2+((zz-iz)*dx)**2<max(2*dx,.5*sigma)**2]=0
    return {'candidate_peaks':chosen,'identity_tracking':'NOT_AVAILABLE',
            'threshold_and_ring_overlap_caveat':True,
            'description':'Unlabelled omega_phi field maxima, not passive tracer centers'}

def produce(mode,backend='cpu',n=48,t_final=.02,dt=.002,sigma=.42,out='mixed_euler',markers=48,box_length=10.0):
    if mode not in MODES:raise ValueError(mode)
    if n<16 or n%2 or sigma<=0 or box_length<=0:raise ValueError('invalid grid/core/box')
    if backend not in ('cpu','xpu'):raise ValueError('GPU must use Intel XPU; never silently CPU fallback')
    pre=preflight(need_a077=False)
    if pre['status']!='PREFLIGHT_PATHS_HASHES_OK_NOT_RUNTIME_CERTIFIED':
        raise RuntimeError('FAIL_CLOSED: verified Euler 0.4.0 / Framework 1.1.2 / A075 source required')
    root=Path(pre['roots']['euler']);source=Path(pre['roots']['a075'])
    sys.path.insert(0,str(root))
    from resolver.adapters import Adapter,check_source
    from resolver.run import rk4_shared
    assert check_source('a075',source)
    from framework_bootstrap import resolve_framework_root
    frozen=resolve_framework_root()  # exact 163-file hash check, fail closed
    a=Adapter('a075',source,n,a075_core=sigma,a075_geometry='ruban',box_length=box_length)
    centers=tubes(mode)
    field=a.initial_hat.copy()
    if mode.startswith('leapfrog_'):field[:]=0  # same official Euler solver, rings only
    omega=smooth_tube_omega(centers,n,n,a.L,sigma) if centers else np.zeros((n,n,n,3))
    field=a.proj(field+induction_hat(a,omega))
    steps=math.ceil(t_final/dt);dt=t_final/steps
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    manifest={'version':'v0.2.0','scenario':mode,'backend_requested':backend,'n':n,'t_final':t_final,'dt':dt,'box_length':a.L,
              'sigma_euler_Gaussian':sigma,'ruban_delta_filament':.05,'distinct_core_model_objects':True,
              'source_pins':pre['pin_matches'],'framework':str(frozen),
              'initial_condition':'CUSTOM_GAUSSIAN_TUBE_SUPERPOSITION_ON_PINNED_A075_EULER',
              'physics_conclusions':'UNRESOLVED','dynamic_topology':'NOT_CERTIFIED',
              'core_cells':sigma*n/a.L,'retained_spectral_core_cells':(2/3)*sigma*n/a.L,
              'core_adequacy':'SCREEN_ONLY' if (2/3)*sigma*n/a.L<4 else 'WIDTH_PRECHECK_ONLY',
              'component_count':(0 if mode=='ruban_isolated' else len(centers))+(0 if mode.startswith('leapfrog') else 1),
              'snapshots':[],'trace_status':'PASSIVE_TRACERS_NOT_MATERIAL_CENTERLINES'}
    pts=a.marker_curve[np.linspace(0,len(a.marker_curve)-1,markers,dtype=int)] if not mode.startswith('leapfrog') else np.concatenate([p[0][::max(1,len(p[0])//(markers//2))] for p in centers])[:markers]
    uh=field
    if backend=='xpu':
        from resolver.gpu_core import TorchField,device_preflight
        device,info=device_preflight('xpu',12.,n)
        cpu=a;cpu.initial_hat=field
        tf=TorchField(cpu,device);uh=tf.uh
        import torch
        xhi=torch.as_tensor(pts.astype('float32'),device=device)
        xlo=torch.zeros_like(xhi)
        manifest['gpu_preflight']=info
    hist=[];times=[]
    for j in range(steps+1):
        if j in (0,steps) or (steps>=4 and j==steps//2):
            v=a.physical_velocity(uh) if backend=='cpu' else tf.physical(uh).detach().cpu().numpy().astype('float64')
            f=local_diagnostics(v,a,sigma)
            path=out/f'field_{j:05d}.npz'
            np.savez_compressed(path,v=v,p=f['pi'],rho_f=1.,dx=a.dx,boundary='periodic',
                unit_system='SOLVER_NONDIMENSIONAL',omega=f['w'],source=f['source'],
                phase_not_inferred=True)
            manifest['snapshots'].append({'step':j,'t':j*dt,'sha256':sha256(path),
                  'closure_algebra_relative':f['closure_algebra_relative'],
                  'divergence_relative':f['divergence_relative'],
                  'field_energy':float(.5*np.sum(v*v)*a.dx**3),
                  'field_helicity':float(np.sum(v*f['w'])*a.dx**3),
                  'field_enstrophy':float(.5*np.sum(f['w']*f['w'])*a.dx**3),
                  'material_vorticity_peak_diagnostics':ring_vorticity_peaks(f['w'],a.L,sigma) if mode.startswith('leapfrog') else 'NOT_APPLICABLE'})
        if j%max(1,steps//50)==0 or j==steps:
            pos=(pts if backend=='cpu' else (xhi+xlo).detach().cpu().numpy())
            times.append(j*dt);hist.append(np.array(pos,dtype='float64'))
        if j<steps:
            if backend=='cpu':uh,pts=rk4_shared(a,uh,pts,dt)
            else:uh,xhi,xlo=tf.step(uh,xhi,xlo,dt,False)
    p=out/'passive_trajectories.npz';np.savez_compressed(p,times=np.array(times),points=np.stack(hist),
             original_sample_points=hist[0])
    manifest['trajectory_sha256']=sha256(p)
    manifest['backend_actually_executed']='torch_xpu_complex64' if backend=='xpu' else 'numpy_scipy_fft_fp64'
    manifest['gpu_scientific_executed']=backend=='xpu'
    manifest['science_ceiling']='NUMERICAL_EULER_SCREEN_ONLY; MATERIAL TUBE LABELS AND FINITE_CORE CONVERGENCE UNRESOLVED'
    jsonwrite(out/'RUN_MANIFEST.json',manifest)
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=MODES,default='ruban_plus_two_unknots')
    p.add_argument('--backend',choices=['cpu','xpu'],default='cpu');p.add_argument('--grid',type=int,default=48)
    p.add_argument('--time',type=float,default=.02);p.add_argument('--dt',type=float,default=.002)
    p.add_argument('--sigma',type=float,default=.42);p.add_argument('--box-length',type=float,default=10.0);p.add_argument('--out',required=True)
    a=p.parse_args();print(json.dumps(produce(a.mode,a.backend,a.grid,a.time,a.dt,a.sigma,a.out,box_length=a.box_length),indent=2))
if __name__=='__main__':main()
