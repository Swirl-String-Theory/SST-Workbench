#!/usr/bin/env python3
"""A086 v0.1.2: directional Euler interactions, source-locked, fail-closed.

CPU: independent FP64 Euler reference with optional EXACT Euler v0.4.0 shared RK4.
GPU: A080-derived native Intel Arc SYCL DD32 Euler, not FP32 tracer-only.
Neither lane is permitted to self-certify a physical passive fluid diode.
"""
from __future__ import annotations
import argparse,datetime,hashlib,importlib,importlib.util,json,math,os,subprocess,sys,types,zipfile
from pathlib import Path
import numpy as np
from src.spectral import Euler,local_rk4,seed_fields,reflection,mirror_points

ROOT=Path(__file__).resolve().parent
FAMILIES={'unknot_n0':('unknot',0),'unknot_n+1':('unknot',1),'unknot_n-1':('unknot',-1),
          'trefoil_n-3':('trefoil',-3),'trefoil_n0':('trefoil',0),'trefoil_n+3':('trefoil',3)}
RUN_VERSION='A086-v0.1.2';GEN_SHA='3ce0ecbb539c0c0b975963aeb62f580d2531480a81c651b829ad4a355e61190b'

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def save_json(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False,default=str)+'\n',encoding='utf8')
def finite_dict(d):return all(np.isfinite(float(v)) for v in d.values() if isinstance(v,(float,int)))

# The canonical v1.1.2 freeze is an EXTERNAL attestation of unchanged RC2 bytes.
# In a flat distribution, PACKAGE_MANIFEST.json and sst_falsifier/ live at root.
# Bundled attestation is SHA-pinned to the source-vetted freeze; the user's
# framework tree is NEVER modified or silently promoted to production CERTIFY.
FRAMEWORK_FREEZE_SHA='3590501654fade17fd185f9fce6f07a3e567429077cd978d6095b24ed3f3bb5f'
FRAMEWORK_MANIFEST_SHA='c2ee1592abca53e7095930245cb875a5b131b79521224de1afb83065537914ed'

def verify_framework_tree(folder, attestation=None, *, require_pin=True):
    """Verify all 163 original RC2 files, accepting flat and embedded layouts.

    Canonical v1.1.2 attestation is an immutable external hash receipt, not
    the historic RC2 RELEASE_INFO.json or PARENT_CANONICAL_FREEZE.json.
    """
    folder=Path(folder)
    attestation=Path(attestation) if attestation is not None else ROOT/'contracts/FRAMEWORK_CANONICAL_FREEZE.json'
    if not attestation.is_file():
        return {'status':'BLOCKED_CANONICAL_FREEZE_RECEIPT_MISSING', 'path':str(folder),
                'required_attestation':str(attestation)}
    attestation_sha=sha(attestation)
    if require_pin and attestation_sha!=FRAMEWORK_FREEZE_SHA:
        return {'status':'FAILED_CANONICAL_FREEZE_RECEIPT_HASH', 'path':str(folder),
                'actual_attestation_sha256':attestation_sha, 'expected_sha256':FRAMEWORK_FREEZE_SHA}
    try:freeze=json.loads(attestation.read_text(encoding='utf8'))
    except (ValueError,OSError) as exc:
        return {'status':'FAILED_FREEZE_RECEIPT_PARSE','path':str(folder),'error':str(exc)}
    if (freeze.get('schema')!='SST-FRAMEWORK-CANONICAL-FREEZE-2' or
        freeze.get('status')!='CANONICAL_FROZEN' or
        freeze.get('version')!='1.1.2' or
        freeze.get('source_files_verified')!=163):
        return {'status':'FAILED_FREEZE_RECEIPT_CONTRACT','path':str(folder)}
    expected_manifest=freeze.get('package_manifest_sha256')
    if require_pin and expected_manifest!=FRAMEWORK_MANIFEST_SHA:
        return {'status':'FAILED_FREEZE_MANIFEST_PIN','path':str(folder)}
    # Search only EXACT requested source root or its embedded runtime child.
    candidates=[folder] if folder.name=='_sst_runtime' else [folder,folder/'_sst_runtime']
    found=[]
    for runtime in candidates:
        manifest=runtime/'PACKAGE_MANIFEST.json'
        if manifest.is_file():found.append((runtime,manifest))
    if not found:
        return {'status':'BLOCKED_PACKAGE_MANIFEST_NOT_FOUND', 'path':str(folder),
                'inspected':[str(x/'PACKAGE_MANIFEST.json') for x in candidates]}
    if len(found)>1:
        return {'status':'BLOCKED_MULTIPLE_PACKAGE_MANIFESTS', 'path':str(folder),
                'inspected':[str(m) for _,m in found]}
    runtime,manifest=found[0]
    observed_manifest=sha(manifest)
    if observed_manifest!=expected_manifest:
        return {'status':'FAILED_PACKAGE_MANIFEST_HASH', 'path':str(runtime),
                'expected_sha256':expected_manifest,'actual_sha256':observed_manifest}
    try:source=json.loads(manifest.read_text(encoding='utf8'))
    except (ValueError,OSError) as exc:
        return {'status':'FAILED_PACKAGE_MANIFEST_PARSE','path':str(runtime),'error':str(exc)}
    items=source.get('files',[])
    if (source.get('version')!='1.1.2' or not isinstance(items,list) or
        len(items)!=163 or source.get('file_count')!=163):
        return {'status':'FAILED_PACKAGE_MANIFEST_CONTRACT','path':str(runtime),
                'checked':len(items) if isinstance(items,list) else None}
    failed=[]
    for item in items:
        try:
            rel=Path(item['path'])
            f=runtime/rel
            if rel.is_absolute() or '..' in rel.parts or not f.is_file() or \
                f.stat().st_size!=item['size'] or sha(f)!=item['sha256']:
                failed.append(rel.as_posix())
        except (KeyError,OSError,TypeError):
            failed.append('INVALID_ENTRY')
    return {'status':'VERIFIED_SOURCE' if not failed else 'FAILED_SOURCE_HASH',
        'path':str(folder.resolve()),'runtime_path':str(runtime.resolve()),
        'layout':'FLAT_RC2_SOURCE' if runtime==folder else 'EMBEDDED__SST_RUNTIME',
        'attestation_origin':'BUNDLED_PINNED_EXTERNAL_CANONICAL_FREEZE_V112',
        'freeze_sha256':attestation_sha,'package_manifest_sha256':observed_manifest,
        'checked':len(items),'failed':failed[:30],
        'framework_CERTIFY':'NOT_EXECUTED',
        'science_certification':'NOT_EVALUATED'}

def source_gate(args):
    root=Path(args.generator or os.getenv('SST_EULER_GENERATOR','')) if (args.generator or os.getenv('SST_EULER_GENERATOR')) else None
    fw=Path(args.framework or os.getenv('SST_FRAMEWORK_ROOT','')) if (args.framework or os.getenv('SST_FRAMEWORK_ROOT')) else None
    out={'generator':{'status':'BLOCKED_NOT_FOUND'},'framework':{'status':'BLOCKED_NOT_FOUND'}}
    if root and root.is_dir():
        manifest=root/'SOURCE_FILE_MANIFEST.json';run=root/'resolver/run.py'
        if manifest.is_file() and run.is_file():
            m=json.loads(manifest.read_text('utf8'))
            checks={k:(root/k).is_file() and sha(root/k)==v for k,v in m.get('entries',{}).items()}
            ok=(m.get('version')=='v0.4.0' and m.get('schema')=='SOURCE-HASH-2'
                and len(checks)>=200 and all(checks.values()) and sha(run)==GEN_SHA)
            out['generator']={'status':'VERIFIED_SOURCE' if ok else 'FAILED_SOURCE_HASH',
                              'path':str(root.resolve()),'checked':len(checks),
                              'failed':[k for k,v in checks.items() if not v][:30],
                              'shared_rk4_sha256':sha(run),'manifest_sha256':sha(manifest)}
        else:out['generator']={'status':'BLOCKED_MANIFEST_OR_API_MISSING','path':str(root)}
    if fw and fw.is_dir():
        out['framework']=verify_framework_tree(fw)
    return out

class GeneratorRK4Adapter:
    """Read-only interface bridge to genuine v0.4.0 resolver.run.rk4_shared.

    Generator's RK4 interface is rhs(), proj(), interp(). A086's independent
    FP64 Euler exposes project(), rather than proj(). This wrapper keeps both
    original physics implementations unmodified, explicitly mapping the names.
    """
    __slots__=('solver',)
    def __init__(self, solver):
        self.solver=solver
    def rhs(self,uh):
        return self.solver.rhs(uh)
    def proj(self,uh):
        return self.solver.project(uh)
    def interp(self,uh,x):
        return self.solver.interp(uh,x)


def generator_step(args,source):
    if source['generator']['status']!='VERIFIED_SOURCE':return local_rk4,'LOCAL_RK4_ONLY_NOT_GENERATOR_0.4.0'
    # Local import of source-locked generator, WITHOUT editing original providers.
    root=Path(source['generator']['path']);name='_a086_verified_generator_v040';pkg=types.ModuleType(name)
    pkg.__path__=[str(root/'resolver')];sys.modules[name]=pkg
    mod_name=name+'.run';spec=importlib.util.spec_from_file_location(mod_name,root/'resolver/run.py')
    mod=importlib.util.module_from_spec(spec);sys.modules[mod_name]=mod;spec.loader.exec_module(mod)
    def step(e,uh,x,dt):return mod.rk4_shared(GeneratorRK4Adapter(e),uh,x,dt)
    return step,'VERIFIED_GENERATOR_0.4.0_RK4_SHARED_USED'

def options(a):
    if a.grid<16 or a.grid%2:raise ValueError('even --grid >=16')
    if a.grid>256:raise ValueError('grid 256 max for native DD32 route')
    if min(a.box,a.core,a.time,a.dt,a.cfl)<=0:raise ValueError('box/core/time/dt/cfl must be positive')
    if a.core>=a.box/4:raise ValueError('core unreasonably large relative to box')
    if not (0<=a.epsilon<=1.e-2):raise ValueError('epsilon should be <=1e-2')
    if a.seed_xyz and not Path(a.seed_xyz).is_file():raise FileNotFoundError(a.seed_xyz)

def sample_tracers(X,n=48):return np.asarray(X)[np.linspace(0,len(X)-1,n,dtype=int)].copy()

def schedule_dt(e,uh,t,a):
    remaining=a.time-t;maxu=e.diag(uh)['u_max']
    dt=min(a.dt,a.cfl*e.dx/max(maxu,1e-10),remaining)
    for frac in (.3,.4,.5,.6,.7,.8):
        target=frac*a.time
        if target>t+1.e-12*a.time:
            dt=min(dt,target-t);break
    if dt<=1.e-12:raise RuntimeError('step underflow')
    return dt

def cpu_case(e,field,marks,a,step,tag,case):
    initial=field.copy();initdiag=e.diag(field);flux0=e.flux(field)
    x=marks.copy();x0=x.copy();t=0.;stepcount=0;track=[];drift=[];fluxes=[]
    maxsteps=5000
    while t<a.time-1e-13:
        if stepcount>=maxsteps:raise RuntimeError('STEPS_CAP_EXCEEDED')
        dt=schedule_dt(e,field,t,a)
        field,x=step(e,field,x,dt)
        t+=dt;stepcount+=1
        if not np.all(np.isfinite(field)):raise FloatingPointError('Euler field nonfinite')
        if not np.all(np.isfinite(x)):raise FloatingPointError('Euler marker nonfinite')
        di=e.diag(field);flux=e.flux(field)
        drift.append(abs(di['energy']-initdiag['energy'])/max(initdiag['energy'],1.e-20))
        fluxes.append(flux)
        track.append({'t':t,'mean_probe_z':float(x[:,2].mean()),'flux_pos':flux['positive'],
                      'flux_neg':flux['negative'],'energy':di['energy'],'div_l2':di['div_l2']})
    direction={'A':1,'B':-1,'C':-1,'D':0}[case]
    crossed=None if direction==0 else float(np.mean((x0[:,2]*direction<0)&(x[:,2]*direction>=0)))
    disp=None if direction==0 else float(np.mean((x[:,2]-x0[:,2])*direction))
    diag=e.diag(field)
    result={'configuration':case,'t_final':t,'steps':stepcount,'time_unit':'R0^2/Gamma0',
            'initial':initdiag,'final':diag,'initial_flux':flux0,'final_flux':e.flux(field),
            'max_energy_drift':max(drift,default=0.),'max_div_l2':max((r['div_l2'] for r in track),default=0.),
            'probe_crossing_fraction':crossed,'probe_directional_displacement':disp,
            'probe_initial_mean_z':float(x0[:,2].mean()),'probe_final_mean_z':float(x[:,2].mean()),
            'data':track,'integrator':tag}
    return field,x,result

def initial_pair(e,family,twist,case,a):
    raw,points,meta=seed_fields(e,family,case,a.core,twist,a.seed_xyz if family=='trefoil' else None)
    return raw,sample_tracers(points),meta

def run_cpu_family(key,a,out,step,tag):
    geom,n=FAMILIES[key];e=Euler(a.grid,a.box)
    A,XA,mA=initial_pair(e,geom,n,'A',a)
    B,XB,mB=initial_pair(e,geom,n,'B',a)
    C=e.project(e.fft(reflection(e.ifft(A))))
    XC=mirror_points(XA)
    assert np.max(np.abs(e.ifft(C)-reflection(e.ifft(A))))<.02*max(1.,np.abs(e.ifft(A)).max()) # projection may break at Nyquist
    results={};finals={}
    for label,uh,markers in [('A',A,XA),('B',B,XB),('C',C,XC)]:
        fin,pts,r=cpu_case(e,uh,markers,a,step,tag,label)
        results[label]=r;finals[label]=(fin,pts)
    # Exact Euler velocity reversal at *final state* of A. Not a reversed initial source case.
    D0=-finals['A'][0]
    fD,xD,rD=cpu_case(e,D0,finals['A'][1],a,step,tag,'D')
    results['D']=rD;finals['D']=(fD,xD)
    err_final=float(np.linalg.norm(e.ifft(fD)+e.ifft(A))/max(np.linalg.norm(e.ifft(A)),1e-20))
    err_marks=float(np.linalg.norm(xD-XA)/max(np.sqrt(len(XA)),1e-20))
    err_mirror=float(np.linalg.norm(e.ifft(finals['C'][0])-reflection(e.ifft(finals['A'][0])))/max(np.linalg.norm(e.ifft(finals['A'][0])),1e-20))
    tp=results['A']['probe_crossing_fraction'];tm=results['B']['probe_crossing_fraction']
    diode=None if (tp+tm)<1.e-8 else float((tp-tm)/(tp+tm))
    e1=results['A']['initial']['energy'];e2=results['B']['initial']['energy']
    energy_mismatch=float(abs(e1-e2)/max(e1,e2,1e-30))
    gates={
      'G2_EULER_NUMERICS':{'status':'PASS' if max(r['max_energy_drift'] for r in results.values())<.005 and max(r['max_div_l2'] for r in results.values())<1e-6 else 'FAIL',
                          'max_energy_drift':max(r['max_energy_drift'] for r in results.values())},
      'G3_MIRROR_PARITY':{'status':'PASS' if err_mirror<.01 else 'FAIL','field_relative_error':err_mirror},
      'G4_TIME_REVERSAL':{'status':'PASS' if err_final<.01 and err_marks<.01 else 'FAIL','velocity_relative_error':err_final,'tracer_absolute_R0_error':err_marks},
      'G5_DIRECTIONAL_MATERIAL_TRANSMISSION':{'status':'UNRESOLVED_NO_TRANSMISSION' if diode is None else 'MEASURED_DIAGNOSTIC',
                                              'T_positive':tp,'T_negative':tm,'contrast':diode},
      'G6_PASSIVE_DIODE_IDENTIFIABILITY':{'status':'UNRESOLVED_ACTIVE_CIRCULATION_REVERSAL',
                                          'initial_energy_relative_mismatch':energy_mismatch,
                                          'comment':'B flips probe circulation while background stays fixed: not a passive two-port valve'},
      'G9_MULTI_RESOLUTION':{'status':'NOT_EXECUTED_IN_SINGLE_RUN'},
      'G10_CORE_TOPOLOGY':{'status':'UNRESOLVED_NO_FIELDLINE_TOPOLOGY'}}
    ret={'family':key,'twist_n':n,'geometry':geom,'source_metadata':{'A':mA,'B':mB},
         'cases':results,'gates':gates,'initial_A_sha256':hashlib.sha256(np.ascontiguousarray(e.ifft(A)).tobytes()).hexdigest(),
         'physical_authority':'RESEARCH_SCREENING_ONLY'}
    save_json(out/'CPU_RESULTS.json',ret)
    return ret, {'A':A,'B':B,'C':C,'D':D0}, finals, e

def write_native_input(path,base,e,a):
    # Input contract of A080-derived native: [base (comp first), twist, kick], float64 LE.
    field=e.ifft(base).transpose(3,0,1,2).astype('<f8',copy=False)
    x=e.mesh
    kick=np.zeros_like(e.mesh);kick[...,1]=a.epsilon*np.sin(2*np.pi*x[...,0]/e.box)
    # Native initializes/project fields; de-aliased divergence-free perturbation.
    kick=e.ifft(e.project(e.fft(kick))).transpose(3,0,1,2).astype('<f8')
    with open(path,'wb') as f:
        field.tofile(f)
        np.zeros_like(field).tofile(f)
        kick.tofile(f)

def read_native_field(path,e):
    vec=np.fromfile(path,dtype='<f8')
    if vec.size!=3*e.N**3:raise RuntimeError('NATIVE_BAD_FINAL_REAL_LENGTH')
    return vec.reshape((3,e.N,e.N,e.N)).transpose(1,2,3,0).copy()

def gpu_case(label,init,e,a,subdir):
    subdir.mkdir(parents=True,exist_ok=True)
    inp=subdir/'three_fields.fp64le';final=subdir/'final.fp64le';j=subdir/'native.json'
    write_native_input(inp,init,e,a)
    worker=Path(a.native_exe) if a.native_exe else ROOT/'native/a086_dd32_euler.exe'
    if not worker.is_file():raise RuntimeError('NATIVE_WORKER_NOT_BUILT: run build_dd32.cmd')
    command=[str(worker),'--N',str(e.N),'--box',str(e.box),'--core',str(a.core),
             '--t-end',str(a.time),'--dt-max',str(a.dt),'--cfl',str(a.cfl),
             '--epsilon',str(a.epsilon),'--steps-cap','5000',
             '--input',str(inp),'--output',str(j),'--output-final-real',str(final),'--n-values','0']
    p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=a.timeout)
    (subdir/'worker.log').write_text('COMMAND: '+subprocess.list2cmdline(command)+'\nSTDOUT:\n'+p.stdout+'\nSTDERR:\n'+p.stderr,encoding='utf8')
    if p.returncode:raise RuntimeError('NATIVE_DD32_FAILED (see worker.log): '+str(p.returncode))
    d=json.loads(j.read_text('utf8'))
    if d.get('precision')!='dd32-fp32x2' or d.get('native_full_euler') is not True:
        raise RuntimeError('NATIVE_WORKER_PRECISION_OR_AUTHORITY_MISMATCH')
    field=read_native_field(final,e)
    sha_output=sha(final)
    if not a.keep_fields:
        inp.unlink(missing_ok=True);final.unlink(missing_ok=True)
    return field,{'config':label,'native':d,'raw_final_sha256':sha_output,
                  'precision':'SYCL_DD32_FP32X2_FULL_EULER','gpu_executed':True}

def run_gpu_family(key,a,out,fields,cpu,e):
    if a.grid&(a.grid-1):raise RuntimeError('native DD32 requires N power-of-two')
    results={};finals={}
    for label in ('A','B','C'):
        finals[label],results[label]=gpu_case(label,fields[label],e,a,out/'native'/label)
    finalD0=e.project(e.fft(-finals['A']))
    finals['D'],results['D']=gpu_case('D',finalD0,e,a,out/'native'/'D')
    A0=e.ifft(fields['A'])
    mirror_err=float(np.linalg.norm(finals['C']-reflection(finals['A']))/max(np.linalg.norm(finals['A']),1e-20))
    reversal_err=float(np.linalg.norm(finals['D']+A0)/max(np.linalg.norm(A0),1e-20))
    gates={'G7_NATIVE_INTEL_DD32_EULER':{'status':'PASS','precision':'double-single FP32x2 (NOT IEEE FP64)',
                                         'device_name':results['A']['native'].get('device_name')},
           'G3_GPU_MIRROR_PARITY':{'status':'PASS' if mirror_err<.02 else 'FAIL','relative_error':mirror_err},
           'G4_GPU_EULER_REVERSAL':{'status':'PASS' if reversal_err<.02 else 'FAIL','relative_error':reversal_err},
           'G5_GPU_MATERIAL_MARKERS':{'status':'NOT_IMPLEMENTED_NATIVE_WORKER_HAS_NO_TRACER_ADVECTION'},
           'G8_CPU_GPU_PARITY':{'status':'PENDING_MATCHED_FIELD_COMPARISON'}}
    ret={'family':key,'gates':gates,'cases':results,'physical_authority':'GPU_DD32_SCREENING_ONLY',
         'initial_A_sha256':hashlib.sha256(np.ascontiguousarray(A0).tobytes()).hexdigest()}
    save_json(out/'GPU_RESULTS.json',ret)
    return ret,finals

def archive(out):
    manifest={}
    for p in sorted(out.rglob('*')):
        if p.is_file() and p.name not in ('OUTPUT_MANIFEST.json',):manifest[str(p.relative_to(out))]=sha(p)
    save_json(out/'OUTPUT_MANIFEST.json',{'schema':'SST-OUTPUT-HASHES-1','files':manifest})
    fn=out.parent/(out.name+'.zip')
    with zipfile.ZipFile(fn,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(out))
    (Path(str(fn)+'.sha256')).write_text(sha(fn)+'  '+fn.name+'\n',encoding='utf8')
    return fn

def main():
    p=argparse.ArgumentParser(description='A086: Euler leapfrogging and directional transport falsifier')
    p.add_argument('--family',choices=['all',*FAMILIES],default='all')
    p.add_argument('--lane',choices=['cpu','gpu','both'],default='cpu')
    p.add_argument('--grid',type=int,default=32);p.add_argument('--box',type=float,default=7.)
    p.add_argument('--core',type=float,default=.22);p.add_argument('--time',type=float,default=.035)
    p.add_argument('--dt',type=float,default=.0035);p.add_argument('--cfl',type=float,default=.12)
    p.add_argument('--epsilon',type=float,default=1.e-5)
    p.add_argument('--seed-xyz',help='actual Ruban trefoil centerline XYZ/CSV, not STL surface')
    p.add_argument('--generator',help='FULL source root of EulerTrajectoryResolutionGenerator_v0.4.0')
    p.add_argument('--framework',help='FULL canonical-frozen Framework 1.1.2 source root')
    p.add_argument('--native-exe',help='built native Intel SYCL DD32 executable')
    p.add_argument('--pilot',action='store_true',help='allow explicit unqualified LOCAL RK4 demonstration')
    p.add_argument('--preflight-only',action='store_true',help='source/backend checks; do not execute Euler science')
    p.add_argument('--execute',action='store_true',help='authorizes GPU execution (otherwise no device run)')
    p.add_argument('--timeout',type=int,default=7200);p.add_argument('--keep-fields',action='store_true')
    p.add_argument('--output-base',default=str(ROOT.parent/(RUN_VERSION+'_outputs')))
    a=p.parse_args();a.seed_xyz=a.seed_xyz or os.getenv('SST_RUBAN_TREFOIL_XYZ')
    options(a)
    sources=source_gate(a)
    if a.preflight_only:
        gpu={'status':'NOT_REQUESTED'}
        if a.lane in ('both','gpu'):
            exe=Path(a.native_exe) if a.native_exe else ROOT/'native/a086_dd32_euler.exe'
            if not exe.is_file():gpu={'status':'BLOCKED_BINARY_MISSING','required':str(exe)}
            else:
                q=subprocess.run([str(exe),'--probe'],capture_output=True,text=True,timeout=min(a.timeout,60))
                gpu={'status':'DEVICE_PROBED' if q.returncode==0 else 'DEVICE_PROBE_FAILED',
                     'returncode':q.returncode,'stdout':q.stdout,'stderr':q.stderr,'executable_sha256':sha(exe)}
        print(json.dumps({'schema':'A086-PREFLIGHT-1','sources':sources,'native_gpu':gpu,
              'physics_executed':False,'framework_CERTIFY':'NOT_EXECUTED'},indent=2))
        ok=sources['generator']['status']=='VERIFIED_SOURCE' and sources['framework']['status']=='VERIFIED_SOURCE'
        if a.lane in ('both','gpu'):ok=ok and gpu['status']=='DEVICE_PROBED'
        return 0 if ok else 4
    tags=[]
    genok=sources['generator']['status']=='VERIFIED_SOURCE'
    fwok=sources['framework']['status']=='VERIFIED_SOURCE'
    if not a.pilot and any(k.startswith('trefoil') for k in (list(FAMILIES) if a.family=='all' else [a.family])) and not a.seed_xyz:
        print(json.dumps({'status':'BLOCKED_RUBAN_SEED_REQUIRED',
            'reason':'The bundled analytic trefoil is not an original Ruban XYZ centerline',
            'hint':'Use --seed-xyz PATH or set SST_RUBAN_TREFOIL_XYZ'}));return 4
    if not a.pilot and not (genok and fwok):
        print(json.dumps({'status':'BLOCKED_SOURCE_PREFLIGHT','sources':sources,
             'hint':'Supply both --generator and --framework. --pilot is local diagnostic ONLY.'},indent=2))
        return 4
    if a.lane in ('gpu','both') and not a.execute:
        print(json.dumps({'status':'BLOCKED_GPU_NOT_AUTHORIZED','reason':'use --execute to perform actual DD32 native run'}));return 4
    if a.lane=='gpu' and not genok and not a.pilot:raise RuntimeError('generator required')
    step,integrator=generator_step(a,sources)
    import datetime
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=Path(a.output_base)/(RUN_VERSION+'-'+stamp)
    out.mkdir(parents=True,exist_ok=False)
    save_json(out/'SOURCES.json',sources)
    save_json(out/'RUN_CONFIG.json',vars(a))
    allsummary={}
    for key in (list(FAMILIES) if a.family=='all' else [a.family]):
        dest=out/key;dest.mkdir()
        e=Euler(a.grid,a.box);geom,n=FAMILIES[key]
        seedcheck={'seed_sha256':sha(a.seed_xyz) if a.seed_xyz and geom=='trefoil' else None,
                   'seed_authority':'EXTERNAL_RUBAN_XYZ_NO_TOPOLOGY_VERIFIED' if a.seed_xyz and geom=='trefoil' else 'ANALYTIC_TEMPLATE_ONLY',
                   'core_cells':a.core/e.dx,'grid_bandlimit':'two_thirds',
                   'spatial_resolution_gate':'PASS' if a.core/e.dx>=4 else 'BLOCKED_UNDERRESOLVED'}
        cpu=None;gpu=None
        if a.lane in ('cpu','both'):
            cpu,fields,finals,e=run_cpu_family(key,a,dest,step,integrator)
        else:
            A,_,_=initial_pair(e,geom,n,'A',a);B,_,_=initial_pair(e,geom,n,'B',a)
            fields={'A':A,'B':B,'C':e.project(e.fft(reflection(e.ifft(A))))}
        if a.lane in ('gpu','both'):
            gpu,results=run_gpu_family(key,a,dest,fields,cpu,e)
            if cpu is not None:
                # Matched full-field CPU FP64 / native Intel DD32 parity, *not merely scalar energy*.
                field_diffs={}
                for lab in ('A','B','C','D'):
                    uref=e.ifft(finals[lab][0])
                    field_diffs[lab]=float(np.linalg.norm(results[lab]-uref)/max(np.linalg.norm(uref),1.e-20))
                gpu['gates']['G8_CPU_GPU_FULL_FIELD_PARITY']={'status':'PASS' if max(field_diffs.values())<.01 else 'FAIL',
                    'relative_l2_errors':field_diffs,'units':'dimensionless'}
                energy_diffs={}
                for lab in ('A','B','C'):
                    ec=cpu['cases'][lab]['final']['energy'];eg=gpu['cases'][lab]['native']['results'][0]['invariants_final']['kinetic_energy']
                    energy_diffs[lab]=abs(eg-ec)/max(abs(ec),1e-20)
                gpu['gates']['G8_CPU_GPU_ENERGY_PARITY']={'status':'PASS' if max(energy_diffs.values())<.02 else 'FAIL',
                                                           'energy_relative_errors':energy_diffs,
                                                           'not_full_field_parity':True}
                save_json(dest/'GPU_RESULTS.json',gpu)
        save_json(dest/'GEOMETRY_QUALITY.json',seedcheck)
        allsummary[key]={'cpu_gates':cpu['gates'] if cpu else 'NOT_EXECUTED',
                         'gpu_gates':gpu['gates'] if gpu else 'NOT_EXECUTED',
                         'seed_quality':seedcheck,
                         'scientific_certification':'NOT_CERTIFIED'}
        print('FAMILY',key,'CPU',bool(cpu),'GPU',bool(gpu),'core_cells',round(seedcheck['core_cells'],2),flush=True)
    save_json(out/'GATE_LEDGER.json',{'schema':'A086-LEAPFROG-DIRECTIONALITY-GATES-1',
       'version':RUN_VERSION,'research_status':'EXPLORATORY_NOT_CERTIFIED',
       'external_framework_source_verified':fwok,'external_generator_source_verified':genok,
       'generator_execution':integrator,'falsifier_question':'Does finite-core Euler mutual induction create robust oriented material transport asymmetry without walls or viscosity?',
       'families':allsummary,'global_gates':{'G11_PHYSICAL_DIODE_CLAIM':'UNRESOLVED',
       'G12_BLIND_INDEPENDENT_SEEDS':'NOT_EXECUTED',
       'G13_MULTI_GRID_DT_CORE_BOX':'NOT_EXECUTED',
       'G14_NATIVE_GPU_MATERIAL_TRANSPORT':'NOT_IMPLEMENTED'}})
    try:
        from make_report import create as make_report
        make_report(out)
    except Exception as exc:
        save_json(out/'REPORT_BLOCKED.json',{'status':'REPORT_BLOCKED','reason':str(exc)})
    z=archive(out)
    print('OUTPUT',out,'ZIP',z,'SHA256',sha(z))
    return 0
if __name__=='__main__':raise SystemExit(main())
