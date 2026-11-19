"""A078 v0.2 torch device-native coaxial-ring RK4 implementation.
GPU runs ONLY on actual Intel XPU or NVIDIA CUDA. CPU use is allowed only
for development unit tests and is never reported as scientific GPU evidence.
"""
from __future__ import annotations
import math


def evolve_torch(state, circulation, T, dt, nseg=32, core=.16, *, device,
                 precision='float32', allow_cpu_test=False):
    import torch
    dev=torch.device(device)
    if dev.type not in ('xpu','cuda') and not (allow_cpu_test and dev.type=='cpu'):
        raise RuntimeError('Real XPU/CUDA mandatory; no simulated GPU execution')
    typ={'float32':torch.float32,'float64':torch.float64}[precision]
    x=torch.as_tensor(state,dtype=typ,device=dev).clone()
    gamma=torch.as_tensor(circulation,dtype=typ,device=dev)
    if x.ndim!=2 or x.shape[1]!=2 or len(gamma)!=len(x):raise ValueError('bad input geometry')
    n=int(round(abs(T)/dt))
    if n<1 or not math.isclose(n*dt,abs(T),rel_tol=0,abs_tol=1e-12):raise ValueError('integer timestep count required')
    dt=float(T/n)
    angles=torch.arange(nseg,device=dev,dtype=typ)*2*math.pi/nseg
    a1=angles+2*math.pi/nseg
    c0x,c0y=torch.cos(angles),torch.sin(angles)
    c1x,c1y=torch.cos(a1),torch.sin(a1)
    def deriv(s):
        R=s[:,0]; z=s[:,1]
        mx=R[:,None]*(c0x+c1x)[None,:]/2
        my=R[:,None]*(c0y+c1y)[None,:]/2
        dx=R[:,None]*(c1x-c0x)[None,:]
        dy=R[:,None]*(c1y-c0y)[None,:]
        rx=R[:,None,None]-mx[None,:,:]
        ry=-my[None,:,:]
        rz=z[:,None,None]-z[None,:,None]
        inv=(rx*rx+ry*ry+rz*rz+core*core).pow(-1.5)
        weights=gamma[None,:,None]/(4*math.pi)
        vR=((dy[None,:,:]*rz)*inv*weights).sum((1,2))
        vZ=((dx[None,:,:]*ry-dy[None,:,:]*rx)*inv*weights).sum((1,2))
        return torch.stack((vR,vZ),dim=-1)
    for _ in range(n):
        k1=deriv(x); k2=deriv(x+dt*.5*k1);k3=deriv(x+dt*.5*k2);k4=deriv(x+dt*k3)
        x=x+dt*(k1+2*k2+2*k3+k4)/6
    if dev.type=='cuda': torch.cuda.synchronize(dev)
    elif dev.type=='xpu': torch.xpu.synchronize(dev)
    return x.cpu().numpy()
