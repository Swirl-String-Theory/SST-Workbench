"""Independent tensor implementation using real Intel XPU/NVIDIA CUDA devices only."""
from __future__ import annotations
import numpy as np

def detect():
    import torch
    if torch.cuda.is_available():
        device=torch.device('cuda:0'); kind='cuda'; name=torch.cuda.get_device_name(0)
    elif hasattr(torch,'xpu') and torch.xpu.is_available():
        device=torch.device('xpu:0');kind='xpu';name=torch.xpu.get_device_name(0)
    else:
        raise RuntimeError('GPU_UNAVAILABLE: no CUDA/Intel XPU; CPU substitution prohibited')
    return device,kind,name

def compute_gpu(x,q,sigma):
    import torch
    device,kind,name=detect()
    # Use native FP64 and complex128; if unavailable refuse, do not label FP32 as FP64.
    xt=torch.tensor(np.asarray(x),device=device,dtype=torch.float64)
    qt=torch.tensor(np.asarray(q),device=device,dtype=torch.float64)
    dd=torch.linalg.vector_norm(torch.roll(xt,-1,0)-xt,dim=1)
    w=dd/torch.sum(dd)
    phases=qt@xt.T
    result=torch.sum(torch.complex(torch.cos(phases),torch.sin(phases))*w[None,:],dim=1)
    env=torch.exp(-.5*(sigma*torch.linalg.vector_norm(qt,dim=1))**2)
    result=result*env
    # Synchronization makes this real device execution, not asynchronous queued work.
    if kind=='cuda': torch.cuda.synchronize()
    else: torch.xpu.synchronize()
    return result.cpu().numpy(),{'actual_backend':'torch_'+kind,'device_name':name,'precision':'float64/complex128','executed':True,'device_type':kind}
