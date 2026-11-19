"""Independent native CUDA-FP64 *field-kernel* GL4 parity, NOT full A075 solver certification.

All Biot-Savart sums, Fourier source shifts, and curvature LIA run on CUDA in
native float64/complex128. Fails closed if CUDA is not present. Intel Arc DD32
needs a separate dedicated native algorithm: never substitute torch FP32.
"""
from __future__ import annotations
import argparse,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from numpy.polynomial.legendre import leggauss
ROOT=Path(__file__).resolve().parents[1]
# Direct CLI execution must also resolve the A075 scientific package.
sys.path.insert(0,str(ROOT))

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def cuda_field(x, delta=.05, order=4, chunk=64):
 import torch
 if not torch.cuda.is_available():raise RuntimeError('CUDA_NOT_AVAILABLE_NO_CPU_FALLBACK')
 d=torch.device('cuda:0')
 if not torch.cuda.get_device_capability(d):raise RuntimeError('CUDA_DEVICE_IDENTITY_NOT_VERIFIED')
 x=torch.as_tensor(np.asarray(x,dtype=np.float64),device=d,dtype=torch.float64)
 n=x.shape[0];h=2*math.pi/n
 freqs=torch.fft.fftfreq(n,d=1/n,device=d,dtype=torch.float64)
 X=torch.fft.fft(x,dim=0)
 z,w=leggauss(order)
 src=[];dl=[]
 for zi,wi in zip(z,w):
  a=.5*h*(1+float(zi));phase=torch.exp(1j*freqs*a)
  src.append(torch.fft.ifft(X*phase[:,None],dim=0).real)
  dl.append(torch.fft.ifft(X*((1j*freqs)*phase)[:,None],dim=0).real*(.5*h*float(wi)))
 src=torch.stack(src,dim=1).reshape(-1,3)
 dl=torch.stack(dl,dim=1).reshape(-1,3)
 out=torch.empty_like(x)
 for i in range(0,n,chunk):
  r=x[i:i+chunk,None,:]-src[None,:,:]
  den=(torch.sum(r*r,dim=-1)+delta*delta).pow(-1.5)
  out[i:i+chunk]=.5*torch.sum(torch.linalg.cross(dl[None,:,:].expand_as(r),r)*den[:,:,None],dim=1)
 d1=torch.fft.ifft(X*(1j*freqs)[:,None],dim=0).real
 d2=torch.fft.ifft(X*(-freqs*freqs)[:,None],dim=0).real
 # Ruban local coefficient with fixed Lambda; same local law as CPU scientific source.
 local=.5*(1.4+.5*math.log(200.)+math.log(delta))
 out+=local*torch.linalg.cross(d1,d2)/torch.linalg.vector_norm(d1,dim=1).pow(3)[:,None]
 torch.cuda.synchronize(d)
 return out.cpu().numpy(), {'device':str(torch.cuda.get_device_name(d)), 'precision':'CUDA_NATIVE_FP64', 'dtype':str(x.dtype),'torch_version':torch.__version__}

def main():
 p=argparse.ArgumentParser()
 p.add_argument('mode',choices=['CUDA_PARITY','GPU_CUDA_FP64'])
 p.add_argument('--n',type=int,default=64)
 p.add_argument('--out',required=True)
 a=p.parse_args()
 try:
  from tools.canonical_basis import verify_seed,verify_framework
 except ImportError:
  sys.path.insert(0,str(ROOT/'tools'));from canonical_basis import verify_seed,verify_framework
 try:
  verify_seed();verify_framework()
  if a.n not in (64,128,256,512,1024,1280,1536,2048):raise RuntimeError('UNSUPPORTED_CHECK_GRID')
  from scipy.interpolate import CubicSpline
  from ruban_equilibrium.gauss_fast import field_gauss_fast
  seed=ROOT/'inputs/a007/RUBAN_T23_B0_0p154_N2048_EQUAL_ARCLENGTH.xyz'
  points=np.loadtxt(seed,comments='#',usecols=(0,1,2))
  # Periodic interpolation for testing parity only; high-N physical qualification requires additional core convergence.
  s=np.arange(2049,dtype=float)/2048
  x=CubicSpline(s,np.vstack((points,points[:1])),bc_type='periodic')(np.arange(a.n)/a.n)
  ref=field_gauss_fast(x,order=4,delta=.05,accelerator=True)
  gpu,dev=cuda_field(x,delta=.05,order=4)
  r=float(np.linalg.norm(gpu-ref)/max(np.linalg.norm(ref),1e-30))
  result={'schema':'A075-CUDA-FP64-GL4-PARITY-1','version':'v0.2.15.1','n':a.n,
  'seed_sha256':sha(seed),'backend':dev,'cpu_reference':'Python FP64 GL4',
  'relative_l2':r,'parity_threshold':5e-9,'parity_kernel_status':'PASS' if r<=5e-9 else 'FAIL',
  'whole_newton_krylov_gpu_validation':'NOT_EXECUTED','euler_generator_validation':'NOT_EXECUTED',
  'scientific_equilibrium_certification':'UNRESOLVED','not_a_native_dd32_run':True}
  out=Path(a.out).resolve()
  if out.exists():raise FileExistsError('IMMUTABLE_OUTPUT_EXISTS')
  out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')
  print(json.dumps(result,indent=2))
  return 0 if r<=5e-9 else 3
 except Exception as exc:
  print('CUDA_FP64_FAIL_CLOSED',type(exc).__name__,str(exc),file=sys.stderr);return 3
if __name__=='__main__':raise SystemExit(main())
