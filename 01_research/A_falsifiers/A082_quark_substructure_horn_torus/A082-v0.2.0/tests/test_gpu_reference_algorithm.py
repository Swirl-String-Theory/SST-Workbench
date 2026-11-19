"""CPU-only mathematical unit parity for torch Euler RHS. NOT a GPU execution attestation."""
from types import SimpleNamespace
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.gpu_euler import TorchEuler

def test_torch_cpu_math_matches_numpy_spectral_rhs():
    import torch
    n=8;L=4.0;dx=L/n
    k0=np.fft.fftfreq(n,d=dx)*2*np.pi
    k=np.meshgrid(k0,k0,k0,indexing='ij')
    k2=k[0]*k[0]+k[1]*k[1]+k[2]*k[2]
    safe=np.where(k2>0,k2,1)
    mask=np.ones((n,n,n),dtype=float)
    xx=(np.arange(n)+.5)*dx-L/2
    X,Y,Z=np.meshgrid(xx,xx,xx,indexing='ij')
    physical=np.stack((np.sin(2*np.pi*Y/L),np.sin(2*np.pi*Z/L),np.sin(2*np.pi*X/L)),axis=-1)
    uhat=np.fft.fftn(physical,axes=(0,1,2))
    marker=np.stack((np.cos(2*np.pi*np.arange(32)/32),np.sin(2*np.pi*np.arange(32)/32),np.zeros(32)),axis=1)
    s=SimpleNamespace(c=SimpleNamespace(n=n), k=k, k2safe=safe,mask=mask)
    p=SimpleNamespace(sim=s,initial_hat=uhat,marker_curve=marker,L=L,dx=dx)
    gt=TorchEuler(p,torch.device('cpu'))
    uk=gt.initial.detach().numpy()
    omega=np.stack((1j*(k[1]*uk[...,2]-k[2]*uk[...,1]),
                    1j*(k[2]*uk[...,0]-k[0]*uk[...,2]),
                    1j*(k[0]*uk[...,1]-k[1]*uk[...,0])),axis=-1)
    rhs_hat=np.fft.fftn(np.cross(np.fft.ifftn(uk,axes=(0,1,2)).real,
                                    np.fft.ifftn(omega,axes=(0,1,2)).real),axes=(0,1,2))
    dot=sum(k[j]*rhs_hat[...,j] for j in range(3))/safe
    ref=rhs_hat-np.stack(k,axis=-1)*dot[...,None]
    ref[0,0,0]=0
    y=gt.rhs(gt.initial).detach().numpy()
    assert np.linalg.norm(y-ref)/max(1.,np.linalg.norm(ref))<1e-12
