"""Independent backend receipts are post-run evidence, never inferred pass.

Run this after native CPU and optional GPU attempts, before app07 reporting.
"""
from __future__ import annotations
import argparse,json
from pathlib import Path
from .native_parity_v02152 import sh

def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
def consolidate(path):
 root=Path(path).resolve();assess=json.loads((root/'SCIENTIFIC_ASSESSMENT.json').read_text())
 statuses={};input_shas=[]
 for key,dir in [('cpp','native_cpp_fp64'),('intel','native_intel_dd32'),('cuda','native_cuda_fp64')]:
  f=root/dir/'BACKEND_RECEIPT.json'
  if not f.is_file():
   statuses[key]={'status':'NOT_EXECUTED','reason':'NO_NATIVE_RECEIPT'};continue
  j=json.loads(f.read_text());assert j['backend']==key
  if j['status']=='PASS':
   output=root/dir/'GL4_NATIVE_INTERACTIONS.bin';exe=list((root/dir).glob('a075_gl4_*'))
   if not output.is_file() or j['output_sha256']!=sh(output):raise RuntimeError('NATIVE_HASH_MISMATCH '+key)
   if not exe or not any(sh(p)==j['executable_sha256'] for p in exe):raise RuntimeError('NATIVE_EXECUTABLE_MISMATCH '+key)
  statuses[key]=j
  input_shas.append(j['input_sha256'])
 if len(set(input_shas))>1:raise RuntimeError('BACKENDS_NOT_SAME_INPUT')
 cpu=statuses['cpp'];gpu=statuses['intel'] if statuses['intel']['status']=='PASS' else statuses['cuda']
 assess['gates']['G9_CPP_FP64']={'status':cpu['status'],
  'reason':'C++17 FP64 rectangular GL4 pair sum on same frozen candidate; not full independent Newton solver' if cpu['status']=='PASS' else cpu.get('reason','Unverified')}
 assess['gates']['G10_GPU_INTEL_DD32_OR_CUDA_FP64']={'status':gpu['status'],
  'reason':f"Intel:{statuses['intel'].get('status')} ({statuses['intel'].get('reason','')}); CUDA:{statuses['cuda'].get('status')} ({statuses['cuda'].get('reason','')}) - independent GPU pair kernel only"}
 assess['backend_lanes']={'lane_1':{'python_full_NK':'PASS_FINITE_N_ONLY','cpp_gl4_interaction_kernel':cpu['status']},
  'lane_2':{'intel_arc_dd32_gl4_kernel':statuses['intel']['status'],
            'nvidia_cuda_fp64_gl4_kernel':statuses['cuda']['status']},
  'two_scientific_validation_lanes_certified':False,
  'both_lanes_full_solver_executed':False}
 assess['platform_certification']='BLOCKED_GPU_NOT_EXECUTED' if gpu['status']!='PASS' else 'BLOCKED_GPU_FIELD_ONLY_NOT_FULL_SOLVER'
 write(root/'SCIENTIFIC_ASSESSMENT.json',assess)
 write(root/'NATIVE_BACKEND_MATRIX.json',{'schema':'A075-NATIVE-BACKEND-MATRIX-1',
     'same_binary_input_sha256':input_shas[0] if input_shas else None,
     'native_backend_receipts':statuses,'scientific_scope':'GL4_BIOT_SAVART_PAIRWISE_KERNEL_ONLY',
     'two_full_scientific_implementations':'NOT_QUALIFIED',
     'gpu_fallback':'PROHIBITED'})
 return assess

def main():
 p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True);a=p.parse_args()
 r=consolidate(a.run_dir);print(r['platform_certification']);return 0
if __name__=='__main__':raise SystemExit(main())
