"""Capture real 3D Euler fields from exact ETRG v0.4.0 A075 kernels.

Never labels full Euler GPU as DD32: XPU FFT Euler is FP32/complex64;
DD32 applies only to compensated tracer positions in upstream v0.4.0.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from .bridge import paths_from_env, verify_euler_sources,verify_framework,verify_a075,verify_seeds,digest

def run(args):
    if args.backend not in ('reference','arc'):raise ValueError('ONLY_reference_or_arc_SUPPORTED_BY_v0.4.0')
    if args.grid<16 or args.grid%2:raise ValueError('GRID_MUST_BE_EVEN_AND_AT_LEAST_16')
    if args.grid>128 and not args.allow_large:raise ValueError('GRID_GT_128_REQUIRES_EXPLICIT_APPROVAL')
    if args.dt<=0 or args.time<=0 or args.box<=0 or args.core<=0 or args.cutoff_k<=0:raise ValueError('INVALID_PHYSICAL_PARAMETERS')
    if not (3<=args.snapshots<=20):raise ValueError('SNAPSHOTS_MUST_BE_3_TO_20')
    roots=paths_from_env()
    for fn in [lambda:verify_seeds(),lambda:verify_euler_sources(roots['euler']),lambda:verify_framework(roots['euler']),lambda:verify_a075(roots['euler'],roots['a075'])]:fn()
    euler=roots['euler'].resolve();src=roots['a075'].resolve();sys.path.insert(0,str(euler))
    from resolver.adapters import Adapter,hash_file
    from resolver.run import rk4_shared
    N=args.grid
    est=args.snapshots*N**3*3*(8 if args.backend=='reference' else 4)/2**30
    if est>args.snapshot_ram_budget_gib:raise MemoryError(f'SNAPSHOT_RAM_PREFLIGHT {est:.2f} GiB > {args.snapshot_ram_budget_gib:.2f} GiB')
    steps=math.ceil(args.time/args.dt);dt=args.time/steps
    if steps>args.max_steps:raise ValueError('TOO_MANY_STEPS_BEFORE_HARDWARE_APPROVAL')
    sample_indices=np.unique(np.rint(np.linspace(0,steps,args.snapshots)).astype(int))
    if len(sample_indices)!=args.snapshots:raise ValueError('NOT_ENOUGH_TIME_STEPS_FOR_SNAPSHOT_COUNT')
    root=Path(args.output_parent).resolve()
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=root/f'KELVIN_EULER_{args.backend}_{N}_{stamp}'
    out.mkdir(parents=True,exist_ok=False)
    cpu=Adapter('a075',src,N,a075_core=args.core,a075_geometry='ruban',box_length=args.box)
    if cpu.dx*args.grid!=args.box:raise ValueError('GRID_CONFIGURATION_MISMATCH')
    actual_seed=cpu.seed_sha
    if actual_seed not in {s['sha256'] for s in json.loads((Path(__file__).resolve().parents[1]/'seeds/SEED_MANIFEST.json').read_text())['files']}:
        raise ValueError('UNAPPROVED_RUBAN_SEED')
    marks=np.asarray(cpu.marker_curve[np.linspace(0,len(cpu.marker_curve)-1,args.markers,dtype=np.int64)],dtype=np.float64)
    fields=[];times=[];diagnostics=[]
    def capture(i,velocity,stats):
        v=np.asarray(velocity)
        if v.shape!=(N,N,N,3) or not np.isfinite(v).all():raise FloatingPointError('INVALID_EULER_FIELD')
        fields.append(np.asarray(v,dtype=np.float64 if args.backend=='reference' else np.float32))
        times.append(float(dt*i));diagnostics.append({'step':i,'time':float(dt*i),**stats})
    if args.backend=='reference':
        state=cpu.initial_hat.copy();x=marks.copy()
        for i in range(steps+1):
            if i in sample_indices:capture(i,cpu.physical_velocity(state),cpu.diagnostics(state))
            if i<steps:state,x=rk4_shared(cpu,state,x,dt)
        precision={'velocity':'numpy_float64','euler_fft':'cpu_float64','tracers':'float64','dd32_used':False}
        actual_backend='CPU_REFERENCE_NUMPY_FP64'
    else:
        from resolver.gpu_core import TorchField,device_preflight
        device,pre=device_preflight('xpu',args.vram_limit_gib,N,cpu_test=False)
        f=TorchField(cpu,device);state=f.uh;t=f.t
        xhi=t.as_tensor(marks.astype(np.float32),device=device)
        xlo=t.as_tensor((marks-marks.astype(np.float32)).astype(np.float32),device=device)
        for i in range(steps+1):
            if i in sample_indices:
                t.xpu.synchronize()
                capture(i,f.physical(state).detach().cpu().numpy(),f.diagnostics(state))
            if i<steps:state,xhi,xlo=f.step(state,xhi,xlo,dt,True)
        t.xpu.synchronize()
        precision={'velocity':'torch_float32','euler_fft':'complex64','tracers':'dd32_compensated_position_only','dd32_used':True,'full_euler_dd32':False}
        actual_backend='INTEL_ARC_XPU_EULER_FP32_TRACER_DD32'
    v=np.stack(fields,axis=0)
    dataset=out/'SNAPSHOTS.npz'
    # Actual isolated Ruban run: no binary collisions. Do not manufacture encounters.
    np.savez_compressed(dataset,velocity=v,time=np.asarray(times),encounter_count=np.zeros(len(times),dtype=np.int64),
         box_length=np.array(args.box),cutoff_k=np.array(args.cutoff_k),density=np.array(args.density))
    max_energy=float(max(abs(d['energy']-diagnostics[0]['energy']) for d in diagnostics)/max(abs(diagnostics[0]['energy']),1e-30))
    metadata={'schema':'KELVIN_EULER_REAL_SNAPSHOTS_v2','version':'v0.2.0', 'actual_backend':actual_backend,
      'executed':True,'provider':'a075','geometry':'ruban','seed_sha256':actual_seed,'solver':'EulerTrajectoryResolutionGenerator_v0.4.0',
      'framework':'1.1.2_CANONICAL_SOURCE_VERIFIED', 'precision':precision,'n':N,'box_length':args.box,
      'a075_gaussian_core_width':args.core,'ruban_torus_minor_radius':0.154,'core_width_cells':args.core*N/args.box,
      'ruban_minor_radius_cells':0.154*N/args.box,'t_final':args.time,'dt':dt,'steps':steps,
      'time_samples':times,'internal_encounters_observed':0,'K01_repeated_encounter_gate':'BLOCKED',
      'K02_profile_matching':'DIAGNOSTIC_ONLY_PENDING_CORE_RECONSTRUCTION',
      'K03_far_field_physical_force':'NOT_MEASURED',
      'max_energy_relative_drift':max_energy,'sample_diagnostics':diagnostics,
      'source_sha256':{'euler_gpu_core':digest(euler/'resolver/gpu_core.py'),'euler_cpu_run':digest(euler/'resolver/run.py'),
          'framework_freeze':digest(euler/'FRAMEWORK_CANONICAL_FREEZE.json')},
      'dataset_sha256':digest(dataset),'scientific_status':'UNRESOLVED','source_attestation_not_physics_certification':True}
    (out/'RUN_METADATA.json').write_text(json.dumps(metadata,indent=2,allow_nan=False,default=str)+'\n')
    print(json.dumps({'status':'EXPLORATORY_FIELDS_EXECUTED','output':str(out),'precision':precision,
      'energy_drift':max_energy,'ruban_minor_radius_cells':metadata['ruban_minor_radius_cells']},indent=2))
    return out

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',required=True,choices=['reference','arc'])
    p.add_argument('--grid',type=int,default=32);p.add_argument('--time',type=float,default=.004)
    p.add_argument('--dt',type=float,default=.001);p.add_argument('--box',type=float,default=10.)
    p.add_argument('--core',type=float,default=.42,help='A075 Gaussian smoothing width, NOT Ruban minor radius 0.154')
    p.add_argument('--cutoff-k',type=float,default=4.)
    p.add_argument('--density',type=float,default=1.);p.add_argument('--snapshots',type=int,default=3)
    p.add_argument('--markers',type=int,default=32);p.add_argument('--output-parent',default='outputs')
    p.add_argument('--max-steps',type=int,default=100);p.add_argument('--vram-limit-gib',type=float,default=12.)
    p.add_argument('--snapshot-ram-budget-gib',type=float,default=8.);p.add_argument('--allow-large',action='store_true')
    a=p.parse_args(argv)
    try:run(a)
    except Exception as exc:
        print(f'BLOCKED: {type(exc).__name__}: {exc}',file=sys.stderr);return 3
    return 0
if __name__=='__main__':raise SystemExit(main())
