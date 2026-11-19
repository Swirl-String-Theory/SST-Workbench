"""A084 v0.1.2 independent CPU-FP64 and user-owned A080 native SYCL-DD32 *paired nonlinear Euler* lanes.

The native worker is an unchanged source copy of the A080-v0.3.11 research worker.
A084-v0.1.5 adds an opt-in runtime-allocation memory policy for N256; no change
to DD32 precision, source pins or scientific qualification.
It evolves TWO nonlinear Euler trajectories per case.  It does NOT implement the
exact tangent-linear equation, Floquet spectrum, or same-mode M/K/G decomposition.
No external framework Biot-Savart A999 success is treated as proof of Euler parity.
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, math, os, subprocess, tempfile, time, sys
from pathlib import Path
import numpy as np
from .cpu import EulerCPU
from .geometry import centerline_vorticity, background_velocity
from .provenance import inspect_upstream,sha
from .progress import Heartbeat

ROOT=Path(__file__).resolve().parents[2]
VENDOR=ROOT/'vendor'/'a080_native_sycl'
SOURCE_PINS={
 'a080_native_dd32_euler.cpp':'9d03fc7a8d41ed77bd7553642bb339dddb1e88bce05291777d8716191b5bbfd4',
 'dd32_math.hpp':'f7dcc99cd289e3d396e8a50510f9dad370a4bab5479e554d53a74e191e7cc2bf'}
SCHEMA='A084-PAIR-EULER-1'

def check_pins():
 for filename,digest in SOURCE_PINS.items():
  f=VENDOR/filename
  if not f.is_file():raise RuntimeError('VENDOR_SOURCE_MISSING: '+str(f))
  if sha(f)!=digest:raise RuntimeError('VENDOR_SOURCE_DRIFT: '+str(f))
 return dict(SOURCE_PINS)

def validate(cfg):
 N=int(cfg['N']);L=float(cfg['L']);core=float(cfg['core_radius']);dt=float(cfg['dt_max']);T=float(cfg['final_time'])
 if N<16 or N>256 or (N & (N-1)):
  raise ValueError('A080 native FFT requires power-of-two N in 16..256 (N=208 is NOT supported)')
 if not all(math.isfinite(z) and z>0 for z in (L,core,dt,T)):
  raise ValueError('invalid box, core, dt_max or final_time')
 if not 0 < cfg.get('cfl_limit',.12) <= .5:raise ValueError('CFL limit out of range')
 if int(cfg.get('steps_cap',3000)) < 1:raise ValueError('steps_cap < 1')
 ns=cfg.get('background_multipliers',[0,1,-1])
 if not isinstance(ns,list) or not ns or ns[0]!=0 or len(ns)>7 or len(set(ns))!=len(ns) or any(type(x) is not int or x < -3 or x>3 for x in ns):
  raise ValueError('multipliers must begin with 0, unique integral values [-3,3]')
 eff_core=2/3*core*N/L;eff_B=2/3*float(cfg.get('B0',.154))*N/L
 # Unmodified A080 native worker has roughly 25 complex DD32 full-field buffers +
 # several local/FFT workspaces; the estimate is a PLANNING figure, not measured.
 # Per field: 3*N**3*16 bytes (complex DS); 25 buffers + 35% transient margin.
 # This is stricter than A084-v0.1.0's FP32 heuristic.
 estimate_gib=25*3*N**3*16*1.35/2**30
 limit_gib=float(cfg.get('gpu_memory_cap_gib',10))
 policy=cfg.get('gpu_memory_policy','estimated_preflight')
 if policy not in ('estimated_preflight','runtime_allocation'):
  raise ValueError('gpu_memory_policy must be estimated_preflight or runtime_allocation')
 reported_screen = ('DEFER_TO_ACTUAL_ALLOCATION' if policy=='runtime_allocation'
   else 'PASS_ESTIMATE_ONLY' if estimate_gib<=limit_gib else 'BLOCKED_ESTIMATED_VRAM')
 return {'N':N,'L':L,'core_effective_cells':eff_core,'B0_effective_cells':eff_B,
  'qualification_resolution_screen':bool(eff_core>=4 and eff_B>=4 and core<float(cfg.get('B0',.154))),
  'dd32_memory_estimate_gib':estimate_gib,'user_declared_memory_cap_gib':limit_gib,
  'gpu_memory_policy':policy,
  'estimated_cap_exceeded':bool(estimate_gib>limit_gib),
  'memory_screen':reported_screen,
  'memory_gate_semantics':'RUNTIME ONLY: never reject on estimated GiB; let Intel SYCL malloc_device or real host allocations decide.' if policy=='runtime_allocation' else 'LEGACY estimated preflight cap',
  'boundary_warning':'Periodic image sensitivity NOT qualified; a narrow box can invalidate the physical interpretation',
  'native_pair_limitation':'Two nonlinear Euler flows, NOT tangent-linear eigenmode or same-mode M/K/G'}

def host_initial_fields(cfg):
 N=int(cfg['N']);L=float(cfg['L']);a=float(cfg['core_radius']);B=float(cfg.get('B0',.154));R=float(cfg.get('R0',1))
 Gamma=float(cfg.get('Gamma',2*math.pi));eps=float(cfg.get('epsilon',.015));mode=int(cfg.get('mode_number',2))
 e=EulerCPU(N,L)
 w0=centerline_vorticity(N,L,a,Gamma,B,R)
 wp=centerline_vorticity(N,L,a,Gamma,B,R,+eps,mode)
 wm=centerline_vorticity(N,L,a,Gamma,B,R,-eps,mode)
 base=e.project(e.from_vorticity(w0))
 # n=+1/-1 adds a freely-evolving background; none is prescribed/frozen.
 bg=cfg.get('background',{})
 twist=e.project(background_velocity(N,L,bg.get('shear_amplitude',.05),int(bg.get('turns',1)),(0.,0.,0.)))
 tangent=e.project((e.from_vorticity(wp)-e.from_vorticity(wm))/(2*eps))
 kick=e.project(eps*tangent)
 # match the A080 binary contract: nine float64 component-wise C-contiguous 3D arrays
 arr=np.concatenate([z.reshape(-1) for field in (base,twist,kick) for z in field]).astype('<f8',copy=False)
 if arr.size!=9*N**3 or not np.isfinite(arr).all():raise RuntimeError('INVALID_A084_NATIVE_INPUT')
 return arr, (base,twist,kick),e

def hash_config(cfg):return hashlib.sha256(json.dumps(cfg,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def _cpu_step(s,u,dt):
 a=s.rhs(u);b=s.rhs(u+dt*a/2);c=s.rhs(u+dt*b/2);d=s.rhs(u+dt*c)
 return s.project(u+dt*(a+2*b+2*c+d)/6)

def _cpu_pairs(cfg,fields,e,heartbeat=None):
 base,twist,kick=fields;L=float(cfg['L']);N=int(cfg['N']);T=float(cfg['final_time']);maxdt=float(cfg['dt_max'])
 cfl=float(cfg.get('cfl_limit',.12));cap=int(cfg.get('steps_cap',3000));out=[]
 cases=cfg.get('background_multipliers',[0,1,-1])
 for case_index,n in enumerate(cases):
  if heartbeat:heartbeat.emit(phase=f'cpu_case_{n}',fraction=case_index/len(cases),step=0,steps=None,force=True)
  ref=e.project(base+n*twist);per=e.project(ref+kick)
  E0=e.energy(ref);H0=e.helicity(ref);t=0.;steps=0;times=[];distances=[]
  while True:
   times.append(t);distances.append(float(np.sqrt(np.mean(np.sum((ref-per)**2,axis=0)))))
   if t>=T-1e-13:break
   if steps>=cap:raise RuntimeError(f'STEPS_CAP_EXCEEDED case={n}')
   maxvel=max(float(np.sqrt(np.sum(x*x,axis=0)).max()) for x in (ref,per))
   dt=min(maxdt,cfl*e.h/max(maxvel,1e-10),T-t)
   for frac in (.30,.40,.50,.60,.70,.80):
    target=frac*T
    if target>t+1e-12*T:
     dt=min(dt,target-t);break
   if not (dt>1e-12 and np.isfinite(dt)):raise RuntimeError('CFL_DT_UNDERFLOW')
   ref=_cpu_step(e,ref,dt);per=_cpu_step(e,per,dt)
   t+=dt;steps+=1
   if heartbeat:heartbeat.emit(phase=f'cpu_case_{n}',fraction=(case_index+min(1.0,t/T))/len(cases),step=steps,steps=cap,cfl=maxvel*dt/e.h)
   for frac in (.30,.40,.50,.60,.70,.80):
    if abs(t-frac*T)<2e-13*max(T,1.):t=frac*T
  E1=e.energy(ref);H1=e.helicity(ref)
  if heartbeat:heartbeat.emit(phase=f'cpu_case_{n}',fraction=(case_index+1)/len(cases),step=steps,steps=cap,force=True)
  out.append({'n':n,'t_end':t,'steps':steps,'times':times,'distance':distances,
   'separation_initial':distances[0],'separation_final':distances[-1],
   'energy_drift_relative':(E1-E0)/max(E0,1e-30),'helicity_drift_relative':(H1-H0)/max(abs(H0),1e-10),
   'invariants_initial':{'kinetic_energy':E0,'helicity':H0,'divergence_l2':e.div_rms(e.project(base+n*twist))},
   'invariants_final':{'kinetic_energy':E1,'helicity':H1,'divergence_l2':e.div_rms(ref)}})
 return {'schema':'A080-NATIVE-SYCL-DD32-1','results':out,'native_full_euler':False,'framework_native_worker_attested':False,
  'precision':'fp64','device_name':'NumPy CPU FP64'}

def _sycl(cfg, binary,raw_input,tmp,heartbeat=None):
 if not binary.is_file():raise RuntimeError('NATIVE_BINARY_NOT_BUILT: run build_dd32_native.cmd')
 # Prevent an arbitrary existing .exe from being accepted as the pinned A080 DD32
 # solver.  The adapted build tool emits a receipt only AFTER source build and
 # Intel device probe. A missing receipt is a hard error, not a runtime warning.
 receipt_path=binary.parent/'BUILD_RECEIPT.json'
 if not receipt_path.is_file():raise RuntimeError('NATIVE_BUILD_RECEIPT_MISSING: rebuild using build_dd32_native.cmd')
 build=json.loads(receipt_path.read_text(encoding='utf-8'))
 if (build.get('status')!='BUILD_WITH_DEVICE_PROBE_PASS'
     or build.get('source_sha256')!=SOURCE_PINS['a080_native_dd32_euler.cpp']
     or build.get('dd32_arithmetic_sha256')!=SOURCE_PINS['dd32_math.hpp']
     or build.get('binary_sha256')!=sha(binary)):
  raise RuntimeError('NATIVE_BINARY_SOURCE_RECEIPT_MISMATCH')
 proc=subprocess.run([str(binary),'--probe'],capture_output=True,text=True,timeout=60)
 if proc.returncode!=0:raise RuntimeError('NATIVE_GPU_PROBE_FAILED '+proc.stderr[-1000:])
 try: probe=json.loads(proc.stdout.strip())
 except Exception as exc:raise RuntimeError('NATIVE_PROBE_INVALID_JSON') from exc
 if not probe.get('native_sycl') or probe.get('provider')!='intel' or 'Intel' not in probe.get('device',''):
  raise RuntimeError('NOT_A_REAL_INTEL_NATIVE_DEVICE')
 args=[str(binary),'--input',str(raw_input),'--output',str(tmp/'native.json'),
    '--N',str(cfg['N']),'--box',str(cfg['L']),'--core',str(cfg['core_radius']),
    '--t-end',str(cfg['final_time']),'--dt-max',str(cfg['dt_max']),
    '--cfl',str(cfg.get('cfl_limit',.12)),'--epsilon',str(cfg.get('epsilon',.015)),
    '--steps-cap',str(cfg.get('steps_cap',3000)),
    '--n-values',','.join(map(str,cfg.get('background_multipliers',[0,1,-1])))]
 # Stream the EXISTING native SYCL worker's stderr heartbeat directly to the user.
 # No edit to pinned DD32 C++ sources, and no artificial progress timers.
 import re
 native_re=re.compile(r'\[A080\]\[NATIVE-SYCL-DD32\] n=([+-]?\d+) step=(\d+) t=([0-9.eE+-]+)/([0-9.eE+-]+)')
 cases=list(cfg.get('background_multipliers',[0,1,-1]))
 proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,
                       errors='replace',bufsize=1,cwd=str(VENDOR))
 tail=[]
 assert proc.stdout is not None
 for line in proc.stdout:
  line=line.rstrip('\r\n')
  print('[A084 SYCL] '+line,flush=True)
  tail.append(line);tail=tail[-80:]
  m=native_re.search(line)
  if m and heartbeat is not None:
   case=int(m.group(1));step=int(m.group(2));t=float(m.group(3));T=float(m.group(4))
   j=cases.index(case) if case in cases else 0
   heartbeat.emit(phase=f'intel_dd32_case_{case}',fraction=(j+min(t/T,1.0))/len(cases),step=step,
                  steps=int(cfg.get('steps_cap',3000)),detail='GPU emitted native numerical progress')
 rc=proc.wait()
 if rc:raise RuntimeError('NATIVE_SYCL_FAILED code='+str(rc)+' '+ '\n'.join(tail[-12:]))
 out_file=tmp/'native.json'
 if not out_file.is_file():raise RuntimeError('NATIVE_OUTPUT_MISSING')
 data=json.loads(out_file.read_text(encoding='utf-8'))
 if data.get('schema')!='A080-NATIVE-SYCL-DD32-1' or data.get('precision')!='dd32-fp32x2' or not data.get('native_full_euler'):
  raise RuntimeError('NATIVE_RECEIPT_INVALID')
 if [i.get('n') for i in data.get('results',[])]!=cfg.get('background_multipliers',[0,1,-1]):
  raise RuntimeError('NATIVE_CASES_INCOMPLETE')
 if not all(len(i['times'])==len(i['distance']) and len(i['times'])>=2 for i in data['results']):
  raise RuntimeError('NATIVE_TIME_SERIES_INVALID')
 return data,{'probe':probe,'binary_sha256':sha(binary),'build_receipt_sha256':sha(receipt_path),'cmd':args,'stdout_tail':'\n'.join(tail[-35:]),
   'stderr_tail':'combined with stdout; streamed live'}

def run(cfg,backend='cpu',output=None,binary=None,upstream_root=None,a075_root=None,require_upstream=False,preflight_only=False,framework_preflight=False):
 pins=check_pins();screen=validate(cfg)
 manifest=ROOT/'upstream'/'EulerTrajectoryResolutionGenerator_v0.4.0_SOURCE_FILE_MANIFEST.json'
 provenance=inspect_upstream(manifest,upstream_root,a075_root,required=require_upstream)
 fw_receipt=None
 if framework_preflight:
  if provenance['status']!='VERIFIED':raise RuntimeError('FRAMEWORK_PREFLIGHT_REQUIRES_VERIFIED_UPSTREAM')
  from .framework_gate import run_framework_preflight
  fw_receipt=run_framework_preflight(upstream_root)
 preflight={'schema':'A084-DD32-PREFLIGHT-1','version':'v0.1.5','backend':backend,'source_pins':pins,
  'source_identity':provenance,'framework_preflight':fw_receipt,'config_sha256':hash_config(cfg),'screen':screen,'science_executed':False}
 if backend=='intel-dd32' and screen['memory_screen']=='BLOCKED_ESTIMATED_VRAM':
  if preflight_only:return preflight
  raise RuntimeError('DD32_VRAM_PREFLIGHT_FAIL estimated %.2f GiB > declared cap %.2f GiB; no override or FP32 fallback' %
   (screen['dd32_memory_estimate_gib'],screen['user_declared_memory_cap_gib']))
 if preflight_only:return preflight
 if output is None:raise ValueError('output required for execution')
 if backend=='intel-dd32':
  native_bin=Path(binary) if binary else VENDOR/'a080_native_dd32_euler.exe'
  if not native_bin.is_file():raise RuntimeError('NATIVE_BINARY_NOT_BUILT: run build_dd32_native.cmd')
 dest=Path(output)
 if dest.exists():raise FileExistsError('CREATE_ONLY_OUTPUT_EXISTS: '+str(dest))
 # The output directory and heartbeat exist before high-cost work begins.
 dest.mkdir(parents=True,exist_ok=False)
 heartbeat=Heartbeat(dest,backend,every_seconds=float(cfg.get('heartbeat_seconds',5)))
 heartbeat.emit(phase='initialization',fraction=0,force=True)
 heartbeat.start_watchdog(interval_seconds=float(cfg.get('watchdog_seconds',8)))
 # Heavy N^3 initial fields constructed only after all cheap preflight checks.
 arr,fields,e=host_initial_fields(cfg)
 started=time.perf_counter()
 with tempfile.TemporaryDirectory(prefix='a084_native_dd32_') as temp:
  tmp=Path(temp);inp=tmp/'initial.bin';arr.tofile(inp);input_sha=sha(inp)
  if backend=='cpu':
   data=_cpu_pairs(cfg,fields,e,heartbeat);receipt={'backend':'numpy_fp64_independent','input_sha256':input_sha,
      'actual_gpu':False,'precision':'fp64','scientific_status':'DIAGNOSTIC_ONLY'}
  elif backend=='intel-dd32':
   binary=Path(binary) if binary else VENDOR/'a080_native_dd32_euler.exe'
   data,receipt=_sycl(cfg,binary,inp,tmp,heartbeat)
   receipt.update({'backend':'intel_native_sycl_dd32','input_sha256':input_sha,
        'actual_gpu':True,'precision':'dd32-fp32x2','scientific_status':'DIAGNOSTIC_ONLY'})
  else:raise ValueError('backend must be cpu or intel-dd32')
 result={'schema':SCHEMA,'version':'v0.1.5','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'config':cfg,'backend':backend,'provenance':provenance,'vendor_source_sha256':pins,
    'input_sha256':input_sha,'preflight':preflight,'receipt':receipt,
    'numerical_result':data,'run_seconds':time.perf_counter()-started,
    'scientific_status':'NO_EIGENMODE_NO_FLOQUET_NO_SAME_MODE_MKG',
    'gates':{'G0_SOURCE':'PASS' if provenance['status']=='VERIFIED' else 'BLOCKED',
      'G1_CORE_RESOLUTION':'SCREEN_ONLY' if screen['qualification_resolution_screen'] else 'BLOCKED',
      'G2_CONSERVATION':'DIAGNOSTIC_ONLY','G3_PERIODIC_BASE':'UNRESOLVED',
      'G4_INTRINSIC_EIGENMODE':'BLOCKED','G5_COUPLED_EULER':'EXECUTED_NONLINEAR_PAIR',
      'G6_SAME_MODE_MKG':'BLOCKED','G7_CPU_GPU_PARITY':'BLOCKED','G8_CONVERGENCE':'BLOCKED',
      'G9_UNIVERSAL_CLOCK':'NOT_EVALUATED'},
    'critical_scope':'A080 legacy kernel evolves TWO nonlinear Euler fields; separation != tangent eigenmode'}
 heartbeat.stop_watchdog()
 heartbeat.emit(phase='completed',fraction=1,state='COMPLETED_EXPLORATORY',force=True)
 (dest/'run.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
 (dest/'INPUT_HASH.sha256').write_text(input_sha+'  native initial array (temporary)\n',encoding='utf-8')
 (dest/'source_hashes.json').write_text(json.dumps(pins,indent=2)+'\n',encoding='utf-8')
 from .provenance import sha as sha_file
 files={x.name:sha_file(x) for x in sorted(dest.iterdir()) if x.is_file()}
 (dest/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':files,'status':'DIAGNOSTIC_ONLY'},indent=2)+'\n',encoding='utf-8')
 return result

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--config',required=True);p.add_argument('--backend',choices=['cpu','intel-dd32'],default='cpu')
 p.add_argument('--output');p.add_argument('--binary');p.add_argument('--preflight-only',action='store_true')
 p.add_argument('--upstream-root');p.add_argument('--a075-root');p.add_argument('--require-upstream',action='store_true')
 p.add_argument('--framework-preflight',action='store_true')
 a=p.parse_args(argv);cfg=json.loads(Path(a.config).read_text(encoding='utf-8'))
 try:
  x=run(cfg,a.backend,a.output,a.binary,a.upstream_root,a.a075_root,a.require_upstream,a.preflight_only,a.framework_preflight)
  if not a.preflight_only:
   proc=subprocess.run([sys.executable,str(ROOT/'scripts'/'report_single_run.py'),
     '--run',str(Path(a.output)/'run.json')])
   if proc.returncode:raise RuntimeError('AUTO_REPORT_FAILED: run preserved, rerun report_single_run.py')
 except Exception as err:
  if a.output:
   hb=Path(a.output)/'HEARTBEAT.json'
   if hb.is_file():
    status=json.loads(hb.read_text(encoding='utf-8'))
    status.update({'state':'FAILED','phase':'exception','detail':type(err).__name__+': '+str(err),'is_scientific_certification':False})
    hb.write_text(json.dumps(status,indent=2)+'\n',encoding='utf-8')
    with (Path(a.output)/'PROGRESS.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(status)+'\n')
  raise
 print(json.dumps(x if a.preflight_only else {'output':a.output,'backend':a.backend,
   'scientific_status':x['scientific_status'],'gates':x['gates'],'receipt':x['receipt']},indent=2,allow_nan=False))
 return 0
if __name__=='__main__':raise SystemExit(main())
