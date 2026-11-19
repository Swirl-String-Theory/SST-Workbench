"""Time-dependent Euler field producer using the *existing* pinned ETG v0.4.0 Adapter.

This is a CPU source-verification branch. Pressure is reconstructed, not measured:
pressure-Poisson/Green tests are identity checks, not independent evidence for gravity.
"""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
import numpy as np
from .external import preflight,sha256
from .campaign import jsonwrite


def differential(u,box_length):
    n=u.shape[0];dx=box_length/n
    ks=[2*np.pi*np.fft.fftfreq(n,d=dx) for _ in range(3)]
    k=np.meshgrid(*ks,indexing='ij',sparse=False)
    vh=np.fft.fftn(u,axes=(0,1,2));A=np.empty((*u.shape[:3],3,3))
    for i in range(3):
        for j in range(3):A[...,i,j]=np.fft.ifftn(1j*k[j]*vh[...,i]).real
    S=.5*(A+np.swapaxes(A,-1,-2))
    w=np.stack([A[...,2,1]-A[...,1,2],A[...,0,2]-A[...,2,0],A[...,1,0]-A[...,0,1]],axis=-1)
    Qw=.5*np.einsum('...i,...i->...',w,w)
    Qs=np.einsum('...ij,...ij->...',S,S)
    source=Qw-Qs
    k2=sum(v*v for v in k)
    pi_hat=np.zeros_like(np.fft.fftn(source))
    qhat=np.fft.fftn(source-source.mean());mask=k2>0
    pi_hat[mask]=-qhat[mask]/k2[mask]
    pi=np.fft.ifftn(pi_hat).real
    div=A[...,0,0]+A[...,1,1]+A[...,2,2]
    source2=-np.einsum('...ij,...ji->...',A,A)
    return {'pi':pi,'w':w,'strain':S,'source':source,'source_direct':source2,'div':div,
       'closure_algebra_relative':float(np.linalg.norm(source-source2)/(np.linalg.norm(source2)+1e-30)),
       'divergence_relative':float(np.linalg.norm(div)/(np.linalg.norm(A)+1e-30)),
       'velocity_rms':float(np.sqrt(np.mean(u*u))),
       'enstrophy_l2':float(np.linalg.norm(Qw)),
       'strain_l2':float(np.linalg.norm(Qs))}


def produce(provider,grid=32,final_time=.004,dt=.002,out=Path('fields')):
    pre=preflight(need_a077=(provider=='a077'))
    if pre['status']!='PREFLIGHT_PATHS_HASHES_OK_NOT_RUNTIME_CERTIFIED':
        raise RuntimeError('OFFICIAL_EULER_SOURCE_UNAVAILABLE_OR_UNPINNED')
    root=Path(pre['roots']['euler']);src=Path(pre['roots'][provider]);sys.path.insert(0,str(root))
    from resolver.adapters import Adapter,check_source
    from resolver.run import rk4_shared
    assert check_source(provider,src)
    s=Adapter(provider,src,grid,source_case='toroidal_plus',a075_geometry='ruban')
    uh=s.initial_hat.copy()
    steps=int(np.ceil(final_time/dt));dt=final_time/steps
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    report={'grid':grid,'dt':dt,'t_final':final_time,'provider':provider,'source_root':str(src),
       'provenance':pre,'pressure_origin':'RECONSTRUCTED_FROM_VELOCITY_NOT_INDEPENDENT_MEASUREMENT',
       'passive_tracers_are_not_material_tubes':True,'snapshots':[]}
    for j in range(steps+1):
        if j in (0,steps):
            v=s.physical_velocity(uh)
            data=differential(v,s.L)
            path=out/f'{provider}_t{j:04d}.field.npz'
            np.savez_compressed(path,v=v,p=data['pi'],dx=s.dx,rho_f=1.0,boundary='periodic',unit_system='SOLVER_NONDIMENSIONAL',
                w=data['w'],source=data['source'])
            report['snapshots'].append({'j':j,'t':j*dt,'field_sha256':sha256(path),
                'field_path':str(path),'closure_algebra_relative':data['closure_algebra_relative'],
                'divergence_relative':data['divergence_relative'],
                'enstrophy_l2':data['enstrophy_l2'],'strain_l2':data['strain_l2']})
        if j<steps:
            # No particles: the official provider's *spectral Euler field* is evolved.
            uh,_=rk4_shared(s,uh,np.empty((0,3)),dt)
    report['science_status']='SOURCE_PINNED_EULER_CPU_FIELD_DIAGNOSTIC; GPU FIELD PARITY NOT_EXECUTED'
    jsonwrite(out/f'{provider}_field_report.json',report)
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument('--provider',choices=['a075','a077'],default='a075')
    p.add_argument('--grid',type=int,default=32);p.add_argument('--time',type=float,default=.004)
    p.add_argument('--dt',type=float,default=.002);p.add_argument('--out',default='field_samples')
    a=p.parse_args()
    print(json.dumps(produce(a.provider,a.grid,a.time,a.dt,Path(a.out)),indent=2,default=str))
if __name__=='__main__':main()
