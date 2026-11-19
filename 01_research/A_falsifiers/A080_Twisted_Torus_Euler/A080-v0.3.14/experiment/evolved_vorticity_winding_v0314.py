"""A080-v0.3.14: verify native Intel Euler velocity snapshots and trace evolved curl.

Evolved snapshots are NOT material-vortex tracking. Euler time integration is only
executed by the native SYCL worker; this module is host-side postprocessing.
"""
from __future__ import annotations
import hashlib, json, math
from pathlib import Path
import numpy as np
from experiment.euler_twist import EulerFFT, centerline
from experiment.vorticity_winding_gate import (CenterlineCoordinates, PeriodicGridVorticity,
    actual_projected_vorticity, trace_line, digest)

SCHEMA='A080-EVOLVED-VORTICITY-SNAPSHOT-1'
DTYPE='<f8'

def sha256_file(path, chunk=4*1024*1024):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        while True:
            b=f.read(chunk)
            if not b: break
            h.update(b)
    return h.hexdigest()

def parse_snapshot_times(value, t_end):
    if not value:return []
    try: ts=[float(v.strip()) for v in value.split(',')]
    except (ValueError,AttributeError) as exc:raise ValueError('INVALID_SNAPSHOT_TIMES') from exc
    if len(ts)>16 or not ts or any(not math.isfinite(t) or t<0 or t>t_end for t in ts):
        raise ValueError('SNAPSHOT_TIME_RANGE_OR_COUNT_INVALID')
    if any(b<=a for a,b in zip(ts,ts[1:])):raise ValueError('SNAPSHOT_TIMES_NOT_STRICTLY_INCREASING')
    return ts

def load_velocity(path, N):
    path=Path(path)
    count=3*N**3
    if path.stat().st_size!=count*8:raise ValueError('SNAPSHOT_BYTE_LENGTH_MISMATCH')
    raw=np.fromfile(path,dtype=DTYPE)
    if raw.size!=count or not np.isfinite(raw).all():raise ValueError('SNAPSHOT_NONFINITE_OR_WRONG_SIZE')
    # Native SYCL writes [component][x][y][z] in grid ordering N,N,N.
    return np.moveaxis(raw.reshape((3,N,N,N)),0,-1).copy()

def validate_receipts(native, snapshot_dir, cfg, requested, *, initial_input=None, t0_tolerance=5e-7):
    path=Path(snapshot_dir)
    N=cfg['N']; expected_bytes=3*N**3*8
    if not native.get('native_full_euler'):raise ValueError('NO_EXECUTED_EULER_RECEIPT')
    if [x.get('n') for x in native['results']]!=cfg['n_values']:
        raise ValueError('SNAPSHOT_CASE_ORDER_MISMATCH')
    entries=[]
    for case in native['results']:
        n=case['n']; snaps=case.get('snapshots')
        if not isinstance(snaps,list) or len(snaps)!=len(requested):
            raise ValueError('SNAPSHOT_COUNT_MISMATCH n='+str(n))
        for i,(receipt,target) in enumerate(zip(snaps,requested)):
            if abs(receipt['time']-target)>2e-12*max(1.,cfg['t_end']):
                raise ValueError('SNAPSHOT_CLOCK_MISMATCH')
            if receipt['step']<0 or receipt['step']>case['steps']:
                raise ValueError('SNAPSHOT_STEP_COUNT_INVALID')
            filename=f'n_{n:+d}_snapshot_{i}.bin'
            if receipt['file']!=filename:raise ValueError('SNAPSHOT_FILENAME_NOT_CANONICAL')
            p=path/filename
            if not p.is_file() or p.is_symlink() or p.stat().st_size!=expected_bytes:
                raise ValueError('SNAPSHOT_FILE_MISSING_OR_WRONG_BYTES '+filename)
            if not math.isfinite(receipt.get('max_inverse_fft_imaginary',float('nan'))):
                raise ValueError('SNAPSHOT_NONFINITE_FFT_IMAGINARY')
            digest=sha256_file(p)
            entry={'n':n,'time':target,'step':receipt['step'],'file':filename,
                   'sha256':digest,'bytes':expected_bytes,
                   'max_inverse_fft_imaginary':receipt['max_inverse_fft_imaginary']}
            if abs(target)<1e-15 and initial_input is not None:
                f=EulerFFT(N,cfg['box']); raw=np.asarray(initial_input,dtype='<f8')
                V=3*N**3
                expected_raw=raw[:V].reshape(3,N,N,N)+n*raw[V:2*V].reshape(3,N,N,N)
                expected_velocity=np.moveaxis(expected_raw,0,-1)
                expected_projected=f.ifft(f.project_hat(f.fft(expected_velocity)))
                actual=load_velocity(p,N)
                error=float(np.linalg.norm((actual-expected_projected).ravel())/
                            max(np.linalg.norm(expected_projected.ravel()),1e-30))
                entry['relative_t0_velocity_error_vs_cpu_projected_seed']=error
                if error>t0_tolerance:raise ValueError('SNAPSHOT_T0_NOT_THE_EXPECTED_PROJECTED_EULER_SEED')
            entries.append(entry)
    expected={e['file'] for e in entries}
    present={p.name for p in path.glob('*.bin')}
    if present!=expected:raise ValueError('UNEXPECTED_OR_MISSING_SNAPSHOT_FILES')
    return {'schema':SCHEMA,'version':'v0.3.14','status':'EXECUTED_NATIVE_GPU_SNAPSHOTS_HASH_VERIFIED',
       'numerical_format':'little-endian IEEE754 binary64 storage, host-cast from device-resident DD32 real inverse FFT',
       'layout':'component-major [3][N][N][N], x/y/z vectors, z fastest; periodic box centred at origin',
       'native_integrator':'Intel Arc SYCL double-single FFT+RK4; unperturbed reference field only',
       'host_processing':'none of the Euler time evolution; only data export, hashes and optional curl+fieldline tracing',
       'framework_native_worker_attested':False,'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
       'snapshot_directory_name':path.name,'grid_N':N,'box':cfg['box'],
       'times':requested,'cases':cfg['n_values'],'entries':entries}

def trace_evolved_snapshots(manifest, snapshot_dir, cfg, *, passes=2,seed_angles=4,
                             seed_radius_fractions=(0.45,0.65),interp_order=3,step_fraction=0.25,
                             max_steps=18000):
    """All times measured from actual evolved GPU velocity snapshots.

    IMPORTANT: uses the FIXED analytic initial trefoil as reference tube/frame,
    NOT an advected/reconstructed material filament; topology never certified.
    """
    N=cfg['N'];f=EulerFFT(N,cfg['box'])
    X,T,_=centerline(cfg['p'],cfg['q'],cfg['b'],cfg['samples'],chirality=cfg['chirality'])
    coords=CenterlineCoordinates(X,T)
    tangent=coords.T[0]
    er=np.array([X[0,0],X[0,1],0.],dtype=float);er/=np.linalg.norm(er)
    e1=er-np.dot(er,tangent)*tangent;e1/=np.linalg.norm(e1)
    e2=np.cross(tangent,e1)
    step=min(f.dx,cfg['core'])*step_fraction
    entries={(x['n'],x['time']):x for x in manifest['entries']}
    records=[]
    for t in manifest['times']:
        rows=[]
        for n in cfg['n_values']:
            row=entries[n,t]
            p=Path(snapshot_dir)/row['file']
            if sha256_file(p)!=row['sha256']:
                raise ValueError('SNAPSHOT_SHA256_CHANGED '+row['file'])
            vel=load_velocity(p,N)
            omega=actual_projected_vorticity(f,vel)
            field=PeriodicGridVorticity(omega,cfg['box'],order=interp_order)
            seeds=[]
            for radius in seed_radius_fractions:
                for j in range(seed_angles):
                    phase=2*math.pi*j/seed_angles
                    pt=X[0]+cfg['core']*radius*(math.cos(phase)*e1+math.sin(phase)*e2)
                    s=trace_line(field,coords,pt,passes=passes,step=step,core=cfg['core'],max_steps=max_steps)
                    s.update({'seed_radius_fraction':radius,'seed_phase_rad':phase})
                    seeds.append(s)
            vals=[s['rotation_per_centerline_circuit'] for s in seeds if s['status']=='FINITE_PASS_MEASURED']
            rows.append({'n':n,'time':t,'source_velocity_snapshot_sha256':row['sha256'],
              'reference_frame':'FIXED_ANALYTIC_INITIAL_CENTRELINE; NOT ADVECTED OR RECONSTRUCTED',
              'trace_status':'FINITE_PASS_MEASURED' if len(vals)==len(seeds) else 'UNRESOLVED_INCOMPLETE_TRACERS',
              'rotation_median':float(np.median(vals)) if vals else None,
              'rotation_range':float(max(vals)-min(vals)) if vals else None,
              'successful_seeds':len(vals),'total_seeds':len(seeds),
              'closed_orbit_seed_count_5pct_core':sum(bool(s['closed_one_pass_at_5pct_core']) for s in seeds),
              'seeds':seeds})
        base=rows[0]['rotation_median']
        for row in rows:
            val=row['rotation_median']
            row['relative_to_n0']=None if base is None or val is None else val-base
            row['integer_topological_invariant_certified']=False
            row['vortex_core_centerline_tracked']=False
        records.append({'time':t,'fields':rows})
    result={'schema':'A080-EVOLVED-VORTICITY-WINDING-1','version':'v0.3.14',
      'status':'EVOLVED_EULER_FIELDLINES_DIAGNOSTIC_ONLY' if all(
       s['trace_status']=='FINITE_PASS_MEASURED' for r in records for s in r['fields']) else 'UNRESOLVED_FIELDLINE_TRACERS',
      'scientific_status':'UNRESOLVED','model_time_source':'REAL_NATIVE_GPU_EVOLVED_VELOCITY_SNAPSHOTS',
      'fixed_reference_centerline':True,'material_tube_or_closed_knot_certified':False,
      'velocity_source_manifest_sha256':digest(manifest),'passes':passes,
      'seed_angles':seed_angles,'seed_radii':list(seed_radius_fractions),
      'interpolant_order':interp_order,'tracer_step_fraction':step_fraction,
      'time_slices':records}
    result['evidence_sha256']=digest(result)
    return result
