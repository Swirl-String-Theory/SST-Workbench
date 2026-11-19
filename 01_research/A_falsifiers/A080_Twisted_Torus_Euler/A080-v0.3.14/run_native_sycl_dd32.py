#!/usr/bin/env python3
"""Optional full-Euler C++/SYCL DD32 Intel Arc research lane. No CPU fallback.
The compiled native program integrates two 3D spectral states on Intel GPU;
Python prepares geometry, computes primary growth fit, archives/reports only.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,math,os,subprocess,sys,tempfile,traceback,zipfile
from pathlib import Path
import time
import numpy as np
from experiment.growth_fit_v037 import fit_growth, CONTRACT_SHA256
from experiment.euler_twist import EulerFFT,base_components,perturbation
from experiment.gpu_precision_lanes import config_hash
from experiment.evolved_vorticity_winding_v0314 import parse_snapshot_times,validate_receipts,trace_evolved_snapshots,sha256_file
ROOT=Path(__file__).resolve().parent
BIN=ROOT/'native'/'sycl'/('a080_native_dd32_euler.exe' if os.name=='nt' else 'a080_native_dd32_euler')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
def parse(argv=None):
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--N',type=int,default=16)
 ap.add_argument('--n-values',default='0,+2')
 ap.add_argument('--t-end',type=float,default=0.035)
 ap.add_argument('--dt-max',type=float,default=0.0035)
 ap.add_argument('--steps-cap',type=int,default=3000)
 ap.add_argument('--box',type=float,default=5.0)
 ap.add_argument('--core',type=float,default=0.25)
 ap.add_argument('--epsilon',type=float,default=1e-4)
 ap.add_argument('--samples',type=int,default=256)
 ap.add_argument('--cfl',type=float,default=0.12)
 ap.add_argument('--chirality',choices=('original','mirror'),default='original',
                 help='original: old mirrored-handed trefoil; mirror: reflected trefoil with reversed path orientation.')
 ap.add_argument('--perturbation-mode',choices=('k1','k2'),default='k1',
                 help='Divergence-free perturbation mode; matches the existing A080 default k1.')
 ap.add_argument('--check-input-only',action='store_true',
                 help='Validate actual CPU seed inputs before launching the SYCL worker; no GPU Euler execution.')
 ap.add_argument('--preflight-only',action='store_true')
 ap.add_argument('--allow-expensive',action='store_true')
 ap.add_argument('--with-winding-gate',action='store_true',
                 help='Opt-in CPU tracing of projected initial vorticity. Expensive; not a GPU science attestation.')
 ap.add_argument('--winding-passes',type=int,default=2)
 ap.add_argument('--winding-seed-angles',type=int,default=4)
 ap.add_argument('--winding-step-fraction',type=float,default=.25)
 ap.add_argument('--snapshot-times',default='',help='Optional GPU Euler real-velocity snapshots, e.g. 0,0.035,0.14; no interpolation.')
 ap.add_argument('--with-evolved-winding',action='store_true',help='Trace curl of actual evolved GPU velocity snapshots on host CPU; not a GPU tracer or topology PASS.')
 ap.add_argument('--bundle-snapshots',action='store_true',help='Create an additional checksummed potentially huge SNAPSHOTS.zip; absent by default to conserve disk.')
 return ap.parse_args(argv)
def check(a):
 if a.N<16 or (a.N&(a.N-1)) or a.N>256:raise ValueError('N must be power-of-two 16..256')
 for k in ('t_end','dt_max','box','core','epsilon','cfl'):
  x=getattr(a,k)
  if not (math.isfinite(x) and x>0):raise ValueError('invalid '+k)
 if a.steps_cap<1 or a.samples<24:raise ValueError('invalid steps-cap/samples')
 if a.winding_passes<1 or a.winding_seed_angles<2 or not (0<a.winding_step_fraction<=.5):raise ValueError('invalid winding trace controls')
 if a.perturbation_mode not in ('k1','k2'):raise ValueError('perturbation-mode must be k1 or k2')
 times=parse_snapshot_times(a.snapshot_times,a.t_end)
 if a.with_evolved_winding and not times:raise ValueError('EVOLVED_WINDING_REQUIRES_SNAPSHOT_TIMES')
 if a.bundle_snapshots and not times:raise ValueError('BUNDLING_REQUIRES_SNAPSHOT_TIMES')
 if a.N>64 and not a.allow_expensive:raise ValueError('N>64 requires --allow-expensive')
 ns=[int(x.strip()) for x in a.n_values.split(',')]
 if not ns or ns[0]!=0 or len(set(ns))!=len(ns) or any(abs(x)>3 for x in ns):raise ValueError('n-values require 0 first, distinct integers [-3,3]')
 return ns

def initial(cfg):
 N=cfg['N']; ef=EulerFFT(N,cfg['box'])
 chirality=cfg.get('chirality','original')
 a,b,g=base_components(ef,cfg['p'],cfg['q'],cfg['b'],cfg['core'],cfg['samples'],chirality=chirality)
 k=perturbation(ef,cfg.get('perturbation_mode','k1'),chirality=chirality)*cfg['epsilon']
 # Interleaved input components: base x,y,z; twist x,y,z; kick x,y,z, all 3D contiguous.
 values=np.concatenate([a[...,j].ravel() for j in range(3)]+[b[...,j].ravel() for j in range(3)]+[k[...,j].ravel() for j in range(3)]).astype('<f8',copy=False)
 return values,g

def run(cfg,binary,output,raw_input,*,snapshot_dir=None):
 cmd=[str(binary),'--input',str(raw_input),'--output',str(output),
    '--N',str(cfg['N']),'--box',str(cfg['box']),'--core',str(cfg['core']),
    '--t-end',str(cfg['t_end']),'--dt-max',str(cfg['dt_max']),'--cfl',str(cfg['cfl']),
    '--epsilon',str(cfg['epsilon']),'--steps-cap',str(cfg['steps_cap']),
    '--n-values',','.join(map(str,cfg['n_values']))]
 if cfg.get('snapshot_times'):
  if snapshot_dir is None:raise ValueError('SNAPSHOT_DIR_REQUIRED')
  cmd.extend(['--snapshot-dir',str(snapshot_dir),'--snapshot-times',','.join(map(str,cfg['snapshot_times']))])
 # The worker must have a nonzero exit code on any failure. No CPU fallback.
 outcome=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,errors='replace',timeout=None)
 if outcome.returncode:
  raise RuntimeError(f'NATIVE_SYCL_WORKER_FAILED exit={outcome.returncode}\n'+outcome.stderr[-5000:])
 if not output.is_file():raise RuntimeError('NATIVE_SYCL_OUTPUT_MISSING')
 data=json.loads(output.read_text(encoding='utf-8'))
 if data.get('schema')!='A080-NATIVE-SYCL-DD32-1' or not data.get('native_full_euler') or data.get('framework_native_worker_attested'):
  raise RuntimeError('INVALID_NATIVE_SYCL_SCIENCE_RECEIPT')
 if len(data['results'])!=len(cfg['n_values']) or [v['n'] for v in data['results']]!=cfg['n_values']:
  raise RuntimeError('NATIVE_CASES_NOT_COMPLETE')
 return data,{'argv':cmd,'returncode':outcome.returncode,'stderr_tail':outcome.stderr[-5000:],'stdout_tail':outcome.stdout[-2000:]}

def main(argv=None):
 args=parse(argv);ns=check(args)
 cfg=json.loads((ROOT/'configs/full_protocol.json').read_text(encoding='utf-8'))
 cfg.update(N=args.N,n_values=ns,t_end=args.t_end,dt_max=args.dt_max,
      box=args.box,core=args.core,epsilon=args.epsilon,samples=args.samples,cfl=args.cfl,
      steps_cap=args.steps_cap,perturbation_mode=args.perturbation_mode,chirality=args.chirality,
      snapshot_times=parse_snapshot_times(args.snapshot_times,args.t_end),
      with_evolved_winding=bool(args.with_evolved_winding),bundle_snapshots=bool(args.bundle_snapshots))
 if args.check_input_only:
  # This runs CPU initial-condition preparation only: never claims a GPU science PASS.
  values,geometry=initial(cfg)
  print(json.dumps({'status':'INPUT_CONTRACT_PASS_NO_GPU_SCIENCE',
      'perturbation_mode':cfg['perturbation_mode'],'chirality':cfg['chirality'],'N':cfg['N'],
      'input_fields':9,'input_dtype':str(values.dtype),
      'input_sha256':hashlib.sha256(values.tobytes()).hexdigest(),
      'geometry':geometry,'science_executed':False},indent=2,allow_nan=False))
  return 0
 if not BIN.is_file():
  print('BLOCKED: no native SYCL executable. Run build_native_dd32.cmd in Intel oneAPI command prompt.',file=sys.stderr);return 3
 probe=subprocess.run([str(BIN),'--probe'],capture_output=True,text=True,timeout=45)
 if probe.returncode!=0:
  print('BLOCKED: real Intel SYCL GPU probe failed:\n'+probe.stderr+probe.stdout,file=sys.stderr);return 4
 if args.preflight_only:
  print(json.dumps({'status':'NATIVE_DEVICE_READY','device_probe':probe.stdout.strip(),
    'source_sha256':sha(ROOT/'native/sycl/a080_native_dd32_euler.cpp'),
    'dd32_arithmetic_sha256':sha(ROOT/'native/sycl/dd32_math.hpp'),
    'binary_sha256':sha(BIN),'science_executed':False,'framework_native_worker_attested':False},indent=2));return 0
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
 name=f'A080_Twisted_Torus_Euler_Growth_v0.3.14_intel_native_sycl_dd32_{stamp}'
 folder=ROOT.parent/(name+'-outputs');folder.mkdir(exist_ok=False)
 dump(folder/'CAMPAIGN_CONFIG.json',cfg)
 provenance={'schema':'A080-NATIVE-SYCL-DD32-PROVENANCE-1','version':'v0.3.14',
    'provider':'intel','precision':'dd32','actual_backend':'native_cpp_sycl_dd32_research',
    'sycl_source_sha256':sha(ROOT/'native/sycl/a080_native_dd32_euler.cpp'),
    'sycl_arithmetic_header_sha256':sha(ROOT/'native/sycl/dd32_math.hpp'),'sycl_executable_sha256':sha(BIN),'driver_sha256':sha(Path(__file__)),
    'growth_fit_source_sha256':sha(ROOT/'experiment/growth_fit_v037.py'),
    'chirality_sign_gate_source_sha256':sha(ROOT/'experiment/chirality_sign_gate.py'),
    'framework_version':'1.1.2','framework_runtime_modified':False,'framework_native_worker_attested':False,
    'growth_fit_contract_sha256':CONTRACT_SHA256,'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY'}
 dump(folder/'PROVENANCE.json',provenance)
 error=None
 try:
  # Fail-closed host sign check before executing the expensive native GPU worker.
  from experiment.chirality_sign_gate import check_chirality_sign
  sign_gate=check_chirality_sign(N=16,box=cfg['box'],core=cfg['core'],
     samples=min(cfg['samples'],256),b=cfg['b'],perturbation_mode=cfg['perturbation_mode'])
  sign_gate['gate_source_sha256']=sha(ROOT/'experiment/chirality_sign_gate.py')
  dump(folder/'CHIRALITY_SIGN_GATE.json',sign_gate)
  if sign_gate['status']!='PASS_SIGN_CONSISTENCY_ONLY':
   raise RuntimeError('CHIRALITY_SIGN_GATE_FAILED_NO_GPU_SCIENCE')
  with tempfile.TemporaryDirectory(prefix='a080_dd32_sycl_') as scratch:
   inp=Path(scratch)/'inputs.bin';out=Path(scratch)/'native_result.json'
   values,geometry=initial(cfg);values.tofile(inp)
   # Snapshot files live as immutable sibling evidence, outside the small report ZIP.
   snapshot_dir=ROOT.parent/(name+'-snapshots') if cfg['snapshot_times'] else None
   if snapshot_dir is not None:snapshot_dir.mkdir(exist_ok=False)
   t0=time.perf_counter();data,record=run(cfg,BIN,out,inp,snapshot_dir=snapshot_dir);native_elapsed=time.perf_counter()-t0
   if snapshot_dir is not None:
    snapshot_manifest=validate_receipts(data,snapshot_dir,cfg,cfg['snapshot_times'],initial_input=values)
    dump(folder/'SNAPSHOT_MANIFEST.json',snapshot_manifest)
    if args.with_evolved_winding:
     winding=trace_evolved_snapshots(snapshot_manifest,snapshot_dir,cfg,
       passes=args.winding_passes,seed_angles=args.winding_seed_angles,
       step_fraction=args.winding_step_fraction)
     dump(folder/'EVOLVED_VORTICITY_WINDING.json',winding)
    if args.bundle_snapshots:
     bigzip=ROOT.parent/(name+'-SNAPSHOTS.zip')
     with zipfile.ZipFile(bigzip,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=4,allowZip64=True) as z:
      for p in sorted(snapshot_dir.glob('*.bin')):z.write(p,p.name)
      z.write(folder/'SNAPSHOT_MANIFEST.json','SNAPSHOT_MANIFEST.json')
     (bigzip.with_suffix(bigzip.suffix+'.sha256')).write_text(sha(bigzip)+'  '+bigzip.name+'\n','ascii')
     dump(folder/'SNAPSHOT_BUNDLE.json',{'file':bigzip.name,'sha256':sha(bigzip),'bytes':bigzip.stat().st_size,
       'type':'OPTIONAL_SEPARATE_RAW_EVIDENCE_ARCHIVE','scientific_status':'DIAGNOSTIC_ONLY'})
  res=data['results']
  for row in res:
   row['fit']=fit_growth(row['times'],row['distance'],t_end=cfg['t_end'])
   if row['fit']['status']!='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID':
    raise RuntimeError('NATIVE_OBSERVATION_CONTRACT_UNQUALIFIED n='+str(row['n'])+': '+str(row['fit']['reason']))
  sigma0=res[0]['fit']['sigma']
  for row in res:row['delta_sigma']=row['fit']['sigma']-sigma0
  data.update({'schema':'A080-PRECISION-LANE-1','executed':True,'provider':'intel',
   'actual_backend':'native_cpp_sycl_dd32_research','device_type':'sycl:gpu',
   'precision':'dd32-fp32x2','gpu_role':'full_Euler_FFT_projection_RK4',
   'host_role':'initial_geometry_and_optional_snapshot_CURL_AND_FIELDLINE_postprocessing; NOT Euler time evolution',
   'snapshot_status':'EXECUTED_NATIVE_GPU_VELOCITY_EXPORT' if cfg['snapshot_times'] else 'NOT_REQUESTED',
   'snapshot_times':cfg['snapshot_times'],
   'evolved_winding_status':winding['status'] if (args.with_evolved_winding and cfg['snapshot_times']) else 'NOT_EXECUTED',
   'growth_fit_contract_sha256':CONTRACT_SHA256,
   'authoritative_framework_native_worker':False,
   'framework_execution_contract':'SEPARATE_SCIENCE_LANE_NOT_NATIVE_WORKER_ATTESTED',
   'geometry':geometry,'config_sha256':config_hash(cfg),
   'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
   'best_n_diagnostic':min(res[1:],key=lambda x:x['delta_sigma'])['n'] if len(res)>1 else None,
   'native_worker_receipt':record,'elapsed_seconds':native_elapsed})
  if args.with_winding_gate:
   # This traces the *actual post-projection t=0 curl*, but is a host-side
   # diagnostic; the GPU's evolved fields are not exported or measured here.
   from experiment.vorticity_winding_gate import trace_configuration
   winding=trace_configuration(N=cfg['N'],box=cfg['box'],core=cfg['core'],samples=cfg['samples'],
      chirality=cfg['chirality'],n_values=cfg['n_values'],seed_angles=args.winding_seed_angles,
      seed_radius_fractions=(.45,.65),passes=args.winding_passes,
      step_fraction=args.winding_step_fraction,interp_order=3)
   dump(folder/'VORTICITY_WINDING_GATE.json',winding)
   data['fieldline_winding_measurement']='HOST_POST_PROJECTION_T0_ONLY'
   data['fieldline_winding_gate_status']=winding['status']
   data['fieldline_integer_certified']=False
  else:
   data['fieldline_winding_gate_status']='NOT_EXECUTED'
  dump(folder/'GPU_EXECUTION.json',data)
  for row in res:
   cases=folder/'cases';cases.mkdir(exist_ok=True)
   dump(cases/f'n_{row["n"]:+d}.json',{'schema':'A080-GPU-PRECISION-CASE-1','case':row,
     'provider':'intel','precision':'native_sycl_dd32','scientific_status':'DIAGNOSTIC_ONLY'})
  print('NATIVE_SYCL_DD32_EULER_EXECUTED',len(res),'cases',flush=True)
 except Exception as exc:
  error={'status':'FAILED_NO_GPU_SCIENCE_PASS','type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc()}
  dump(folder/'FAILURE.json',error);print(traceback.format_exc(),file=sys.stderr)
 # Publish the official protocol source with explicitly unqualified backend provenance.
 try:
  from precision_report import publish_precision_report
  report=publish_precision_report(ROOT,folder)
  print('PDF:',ROOT.parent/report['external_sidecar_pdf'],flush=True)
 except Exception as exc:
  dump(folder/'REPORT_PUBLISH_FAILURE.json',{'error':str(exc),'status':'REPORT_PUBLISH_FAILED'})
  error=error or {'status':'REPORT_PUBLISH_FAILED','error':str(exc)}
 entries=[{'path':f.relative_to(folder).as_posix(),'size':f.stat().st_size,'sha256':sha(f)}
          for f in sorted(folder.rglob('*')) if f.is_file()]
 dump(folder/'OUTPUT_MANIFEST.json',{'schema':'A080-PRECISION-OUTPUT-MANIFEST-1','files':entries,'scientific_status':'UNRESOLVED'})
 archive=ROOT.parent/(name+'-outputs_DIAGNOSTIC.zip')
 with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in sorted(folder.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(folder).as_posix())
 (archive.with_suffix(archive.suffix+'.sha256')).write_text(sha(archive)+'  '+archive.name+'\n')
 print('OUTDIR:',folder,'\nZIP:',archive,flush=True)
 return 3 if error else 0
if __name__=='__main__':raise SystemExit(main())
