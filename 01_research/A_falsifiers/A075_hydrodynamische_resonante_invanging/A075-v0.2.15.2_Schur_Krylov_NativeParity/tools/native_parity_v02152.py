"""Emit immutable backend receipts from REAL native execution; NO fallback.

This is a GL4 interaction-kernel parity experiment, not an independent full
Euler trajectory or complete Newton Krylov backend.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,struct,subprocess,sys
from pathlib import Path
import numpy as np
from ruban_equilibrium.diagnose_krylov_v0215 import starting_point
from ruban_equilibrium.gauss_fast import shifted_gauss_nodes
from ruban_equilibrium.independent_quadrature import weighted_biot_savart

ROOT=Path(__file__).resolve().parents[1]
def sh(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def make_input(n,out,state=None):
 g,y,source=starting_point(n)
 if state is not None:
  with np.load(state,allow_pickle=False) as z:
   y=z['y']
 x=np.ascontiguousarray(g.coordinates(y),dtype='<f8')
 src,dl=shifted_gauss_nodes(x,order=4)
 with Path(out).open('wb') as f:
  f.write(struct.pack('<iid',len(x),len(src),0.05))
  for a in (x,src,dl):f.write(np.ascontiguousarray(a,dtype='<f8').tobytes())
 return x,src,dl,source

def parse_bin(path,n):
 b=Path(path).read_bytes()
 if len(b)!=n*3*8:raise RuntimeError('INVALID_NATIVE_OUTPUT_LENGTH')
 a=np.frombuffer(b,dtype='<f8').reshape(n,3).copy()
 if not np.isfinite(a).all():raise RuntimeError('NONFINITE_NATIVE_OUTPUT')
 return a

def execute(kind,*,n=1280,out_dir,trial_state=None):
 out=Path(out_dir).resolve()
 if out.exists() and any(out.iterdir()):raise FileExistsError('IMMUTABLE_OUTPUT_EXISTS')
 out.mkdir(parents=True,exist_ok=True)
 binary=out/'A075_GL4_INPUT.bin'; x,src,dl,seed=make_input(n,binary,trial_state)
 result={'schema':'A075-NATIVE-PARITY-1','backend':kind,'status':'NOT_EXECUTED',
  'n':n,'source_sha256':seed['sha256'],'input_sha256':sh(binary),
  'precision':'C++17 FP64' if kind=='cpp' else ('CUDA native FP64' if kind=='cuda' else 'Intel Arc DD32 float-float'),
  'scientific_scope':'GL4_RECTANGULAR_INTERACTION_SUM_ONLY_NOT_FULL_EULER_OR_NK'}
 try:
  if kind=='cpp':
   compiler=shutil.which('g++') or shutil.which('clang++')
   if not compiler and os.name=='nt':compiler=shutil.which('cl')
   if not compiler:raise RuntimeError('CXX_COMPILER_UNAVAILABLE')
   exe=out/('a075_gl4_cpp.exe' if os.name=='nt' else 'a075_gl4_cpp')
   cmd=([compiler,'/nologo','/O2','/EHsc','/std:c++17',str(ROOT/'native/gl4_field_cpp.cpp'),'/Fe:'+str(exe)] if Path(compiler).stem.lower()=='cl' else [compiler,'-O3','-std=c++17',str(ROOT/'native/gl4_field_cpp.cpp'),'-o',str(exe)])
   comp=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
   if comp.returncode:raise RuntimeError('COMPILE_FAILED: '+comp.stderr[-1000:])
  elif kind=='intel':
   compiler=shutil.which('icpx')
   if not compiler:raise RuntimeError('ONEAPI_ICPX_UNAVAILABLE')
   exe=out/('a075_gl4_intel.exe' if os.name=='nt' else 'a075_gl4_intel')
   comp=subprocess.run([compiler,'-fsycl','-O3','-std=c++17',str(ROOT/'native/gl4_field_intel_sycl_dd32.cpp'),'-o',str(exe)],capture_output=True,text=True,timeout=180)
   if comp.returncode:raise RuntimeError('SYCL_BUILD_FAILED: '+comp.stderr[-1000:])
  elif kind=='cuda':
   compiler=shutil.which('nvcc')
   if not compiler:raise RuntimeError('NVCC_UNAVAILABLE')
   exe=out/('a075_gl4_cuda.exe' if os.name=='nt' else 'a075_gl4_cuda')
   comp=subprocess.run([compiler,'-O3','-std=c++17',str(ROOT/'native/gl4_field_cuda.cu'),'-o',str(exe)],capture_output=True,text=True,timeout=120)
   if comp.returncode:raise RuntimeError('CUDA_BUILD_FAILED: '+comp.stderr[-1000:])
  else:raise RuntimeError('UNSUPPORTED_GPU_PROVIDER')
  output=out/'GL4_NATIVE_INTERACTIONS.bin'
  cmd=subprocess.run([str(exe),str(binary),str(output)],capture_output=True,text=True,timeout=200)
  result['runtime_stdout']=cmd.stdout.strip();result['runtime_stderr']=cmd.stderr.strip()
  if cmd.returncode:raise RuntimeError('NATIVE_EXECUTION_FAILED rc='+str(cmd.returncode))
  actual=parse_bin(output,n)
  reference=weighted_biot_savart(x,src,dl,0.05,accelerator=False)
  rel=float(np.linalg.norm(actual-reference)/np.linalg.norm(reference))
  limit=1e-10 if kind=='cpp' else (2e-7 if kind=='intel' else 1e-9)
  result.update({'status':'PASS' if rel<=limit else 'FAIL','relative_l2_parity':rel,
      'tolerance':limit,'max_abs_error':float(np.max(np.abs(actual-reference))),
      'output_sha256':sh(output),'executable_sha256':sh(exe)})
 except Exception as exc:result.update({'status':'NOT_EXECUTED','reason':str(exc)})
 result['result_sha256']=None
 (out/'BACKEND_RECEIPT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
 print(json.dumps(result,indent=2))
 return 0 if result['status']=='PASS' else 3

def main():
 p=argparse.ArgumentParser();p.add_argument('backend',choices=['cpp','cuda','intel']);p.add_argument('--n',type=int,default=1280)
 p.add_argument('--output',required=True);p.add_argument('--state');a=p.parse_args()
 return execute(a.backend,n=a.n,out_dir=a.output,trial_state=a.state)
if __name__=='__main__':raise SystemExit(main())
