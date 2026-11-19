"""Independent torch GPU surface quadrature; device must be actual CUDA or XPU.
Never emits GPU evidence for CPU computation. A torch GPU route is an independent
scientific implementation but NOT the framework's native SYCL/CUDA attestation.
"""
from __future__ import annotations
import numpy as np
from numpy.polynomial.legendre import leggauss

def field_gpu(points,mag,order=12,provider='cuda'):
    import torch
    if provider not in ('cuda','xpu'):raise ValueError('provider must be cuda or xpu')
    if provider=='cuda' and not torch.cuda.is_available():raise RuntimeError('NO_CUDA_DEVICE: native GPU required')
    if provider=='xpu' and (not hasattr(torch,'xpu') or not torch.xpu.is_available()):raise RuntimeError('NO_XPU_DEVICE: native GPU required')
    device=torch.device(provider)
    # Distinct torch implementation of surface quadrature; 64-bit CUDA, no Intel FP64 claim.
    if provider=='xpu':raise RuntimeError('INTEL_DD32_NOT_IMPLEMENTED: refusing float32 fallback')
    coords=torch.as_tensor(points,dtype=torch.float64,device=device).reshape(-1,3)
    xx,ww=leggauss(order)
    centers=[];weights=[]
    n=mag.lattice_side;pitch=mag.side_m+mag.gap_m
    for a in range(n):
      for b in range(n):
        sg=(-1 if mag.pole_inverted else 1)*(1 if (a+b)%2==0 else -1)
        xc=(a-(n-1)/2)*pitch; yc=(b-(n-1)/2)*pitch
        for zz,sface in ((0.0,1),(-mag.thickness_m,-1)):
          for i in range(order):
            for j in range(order):
              centers.append([xc+xx[i]*mag.side_m/2,yc+xx[j]*mag.side_m/2,zz])
              weights.append(sg*sface*ww[i]*ww[j]*(mag.side_m/2)**2)
    centers=torch.tensor(centers,device=device,dtype=torch.float64)
    weights=torch.tensor(weights,device=device,dtype=torch.float64)
    accum=[]
    for k in range(0,coords.shape[0],64):
      dr=coords[k:k+64,None,:]-centers[None,:,:]
      inv=torch.sum(dr*dr,dim=2).pow(-1.5)
      accum.append(torch.sum(dr*(inv*weights)[...,None],dim=1))
    b=mag.remanence_T/(4*np.pi)*torch.cat(accum,dim=0)
    return b.reshape(tuple(np.asarray(points).shape)).detach().cpu().numpy(),torch.cuda.get_device_name(0)
