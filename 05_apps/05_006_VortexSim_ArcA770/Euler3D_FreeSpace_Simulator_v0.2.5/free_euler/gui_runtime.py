"""GUI model for the EXISTING v0.2.1 free-space Euler kernels (no legacy force terms).

Thread workers never invoke GUI APIs. Geometric tubes are reference curves and are
NOT identified with transported material vortex lines or topology of an Euler field.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable
from threading import Event, Thread
import time
import datetime as dt
import csv
import hashlib
import json
import queue
import traceback
import numpy as np

from .geometry import ring, load_xyz, resample_closed, bending_star, length
from .free_space import gaussian_vorticity, FreeSpaceNumPy

ROOT = Path(__file__).resolve().parent.parent
SEEDS = ROOT / 'seeds'
LEGACY = ROOT / 'legacy_geometry'
VERSION = 'v0.2.5'
PROJECT = 'Euler3D_FreeSpace_Simulator'
OUTPUTS = ROOT / f'{PROJECT}_{VERSION}-outputs'

PRESETS = ('Ring (unknot)', 'Ruban T(2,3) B0=77/500',
           'Ruban T(2,3) legacy B0=0.2', 'Ruban T(3,6) 3-component',
           'Borromean flat (visual)', 'Borromean balanced (visual)',
           'Custom XYZ')

@dataclass(frozen=True)
class RunConfig:
    preset: str = PRESETS[1]
    backend: str = 'numpy'  # numpy, xpu, cuda
    grid: int = 24
    box: float = 6.0
    sigma: float = 0.40
    circulation: float = 1.0
    density: float = 1.0
    dt_cap: float = 0.003
    final_time: float = 0.006
    cfl: float = 0.15
    snapshot_stride: int = 1
    max_steps: int = 10000
    max_curve_samples: int = 192
    custom_files: tuple[str, ...] = ()
    repair_record: dict | None = None  # historical, never used to modify solver physics

    def validate(self):
        if self.preset not in PRESETS: raise ValueError('Unknown geometry preset')
        if self.backend not in ('numpy','xpu','cuda'): raise ValueError('Backend must be numpy/xpu/cuda')
        if self.grid < 16 or self.grid % 2: raise ValueError('Grid N must be even and >=16')
        if self.grid > 256: raise ValueError('Interactive GUI grid limit is 256; verify VRAM/RAM and disk before running')
        for k in ('box','sigma','circulation','density','dt_cap','final_time','cfl'):
            val=getattr(self,k)
            if not np.isfinite(val) or val <= 0: raise ValueError(f'{k} must be finite and positive')
        if self.snapshot_stride < 1 or self.max_steps < 1: raise ValueError('stride/steps must be positive')
        if not 16 <= self.max_curve_samples <= 4096: raise ValueError('sample count out of range')
        if self.preset == 'Custom XYZ' and not self.custom_files: raise ValueError('Select XYZ file(s) first')
        return self


def _read_borromean(name: str):
    # The old source archives contain 38+34+33 points stored WITHOUT separators.
    path=LEGACY / name
    pts=load_xyz(path)
    if len(pts)!=105: raise ValueError(f'Expected 105 legacy Borromean vertices, found {len(pts)}')
    return [pts[:38],pts[38:72],pts[72:]]


def load_preset(name: str, custom_files=()):
    if name==PRESETS[0]: return [ring(radius=1.0,n=512)]
    if name==PRESETS[1]: return [load_xyz(SEEDS/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz')]
    if name==PRESETS[2]: return [load_xyz(SEEDS/'RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz')]
    if name==PRESETS[3]: return [load_xyz(SEEDS/f'RUBAN_v036_T_3_6_B0200_N1024_nominal{i}.xyz') for i in (1,2,3)]
    if name==PRESETS[4]: return _read_borromean('BORROMEAN_3_UNKNOTS_FLAT_ORIGINAL_N38_34_33.xyz')
    if name==PRESETS[5]: return _read_borromean('BORROMEAN_3_UNKNOTS_BALANCED_ORIGINAL_N38_34_33.xyz')
    if name==PRESETS[6]: return [load_xyz(Path(x)) for x in custom_files]
    raise ValueError('Unknown preset')


def geometry_meta(components):
    lengths=[length(a) for a in components]
    return {'component_count':len(components),'nodes':sum(len(a) for a in components),
            'length':float(sum(lengths)),
            'bending_star':float(sum(lengths)*sum(bending_star(a)/length(a) for a in components)),
            'note':'Polygonal geometric diagnostic; not Euler enstrophy and not topology invariant.'}


def _sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def geometry_hashes(cfg):
    paths=[]
    if cfg.preset==PRESETS[1]: paths=[SEEDS/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz']
    elif cfg.preset==PRESETS[2]: paths=[SEEDS/'RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz']
    elif cfg.preset==PRESETS[3]: paths=[SEEDS/f'RUBAN_v036_T_3_6_B0200_N1024_nominal{i}.xyz' for i in (1,2,3)]
    elif cfg.preset==PRESETS[4]: paths=[LEGACY/'BORROMEAN_3_UNKNOTS_FLAT_ORIGINAL_N38_34_33.xyz']
    elif cfg.preset==PRESETS[5]: paths=[LEGACY/'BORROMEAN_3_UNKNOTS_BALANCED_ORIGINAL_N38_34_33.xyz']
    elif cfg.preset==PRESETS[6]: paths=[Path(x) for x in cfg.custom_files]
    return {str(p.name):_sha(p) for p in paths}


def grid_geometry_guard(components,cfg):
    """Fail before simulation if finite-box initialization would clip the reference tube."""
    allp=np.vstack(components)
    # 4 sigma buffer for approximately negligible Gaussian vorticity at box edge.
    clearance=float(np.min(cfg.box/2-np.abs(allp)))
    if clearance < 4*cfg.sigma:
        raise ValueError(f'BOUNDARY_INITIALIZATION_RISK: margin {clearance:.3g} < 4*sigma={4*cfg.sigma:.3g}. Increase box or reduce sigma.')
    if cfg.sigma/(cfg.box/cfg.grid) < 1.5:
        raise ValueError(f'CORE_UNDERRESOLVED: sigma/h={cfg.sigma/(cfg.box/cfg.grid):.3g} < 1.5. Increase N or sigma; no silent override.')
    return {'margin':clearance,'sigma_over_h':cfg.sigma/(cfg.box/cfg.grid)}


def field_cloud(w,box,threshold=0.22,max_points=3000):
    """Return actual grid vorticity locations. No filament-topology inference."""
    w=np.asarray(w)
    if w.ndim!=4 or w.shape[0]!=3 or len(set(w.shape[1:]))!=1:raise ValueError('expected omega (3,N,N,N)')
    n=w.shape[1];amp=np.sqrt(np.sum(w.astype(np.float64)**2,axis=0));mx=float(amp.max())
    if mx<=0:return np.empty((0,3),np.float32),np.empty(0,np.float32)
    cand=np.flatnonzero(amp.ravel()>=mx*threshold)
    if len(cand)>max_points:
        vals=amp.ravel()[cand]
        cand=cand[np.argpartition(vals,-max_points)[-max_points:]]
    ii=np.column_stack(np.unravel_index(cand,amp.shape))
    xyz=(ii+0.5)*(float(box)/n)-float(box)/2
    val=(amp.ravel()[cand]/mx).astype(np.float32)
    return xyz.astype(np.float32),val


def _make_run_dir():
    stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    dst=OUTPUTS/f'{stamp}_GUI_EULER'
    dst.mkdir(parents=True,exist_ok=False)
    return dst


class EulerWorker:
    """Background Euler worker. Emits events on queue: status, snapshot, completed, error."""
    def __init__(self):
        self.events=queue.Queue(maxsize=48)
        self.pause=Event();self.stop=Event();self.thread=None
        self.output_dir=None
        self._config=None

    def running(self): return self.thread is not None and self.thread.is_alive()

    def start(self,config:RunConfig):
        if self.running():raise RuntimeError('Run already active')
        self._config=config.validate()
        self.pause.clear();self.stop.clear();self.events=queue.Queue(maxsize=48)
        self.thread=Thread(target=self._run,name='EulerGUIWorker',daemon=True)
        self.thread.start()

    def toggle_pause(self):
        if self.pause.is_set():self.pause.clear()
        else:self.pause.set()

    def request_stop(self): self.stop.set();self.pause.clear()

    def _emit(self,kind,data):
        if kind=='snapshot' and self.events.full():
            return # Skip display frames, never skip physical integration or saved snapshots.
        self.events.put((kind,data))

    def _run(self):
        try:
            cfg=self._config
            comps=load_preset(cfg.preset,cfg.custom_files)
            guard=grid_geometry_guard(comps,cfg)
            dst=_make_run_dir();self.output_dir=dst
            (dst/'config.json').write_text(json.dumps(asdict(cfg),indent=2),encoding='utf-8')
            prov={'version':VERSION,'geometry_sha256':geometry_hashes(cfg),
                  'backend':cfg.backend,'provider_role':'BUILTIN_FREE_SPACE_EXPERIMENTAL',
                  'generator_v0.4.0':'NOT_INVOKED_BY_GUI','framework_v1.1.2':'NOT_INVOKED_BY_GUI',
                  'geometry_guard':guard,'gui_input_repair':cfg.repair_record}
            (dst/'provenance.json').write_text(json.dumps(prov,indent=2),encoding='utf-8')
            self._emit('status','Constructing Gaussian vorticity field...')
            init=gaussian_vorticity(comps,n=cfg.grid,box=cfg.box,sigma=cfg.sigma,
                                    gamma=cfg.circulation,max_samples=min(cfg.max_curve_samples,256))
            ref=FreeSpaceNumPy(n=cfg.grid,box=cfg.box,rho=cfg.density)
            ref.set_omega(init,enforce_solenoidal=True)
            projection_change=ref.initial_projection_relative_change
            if cfg.backend=='numpy':
                solver=ref
            else:
                from .torch_space import FreeSpaceTorch
                solver=FreeSpaceTorch(n=cfg.grid,box=cfg.box,rho=cfg.density,
                                      backend=cfg.backend,precision='float32')
                solver.set_omega(ref.omega)
            ledger={'scientific_status':'UNRESOLVED_NOT_CERTIFIED',
                    'space_convergence':'NOT_EXECUTED','time_convergence':'NOT_EXECUTED',
                    'full_field_cpu_gpu_parity':'NOT_EXECUTED',
                    'preflight':'GUI_EXPLORATORY_NOT_FRAMEWORK_CERTIFY',
                    'initial_projection_relative_change':projection_change,
                    'backend_actual':cfg.backend,'snapshot_vector_fields':'u_and_omega',
                    'gui_input_repair':cfg.repair_record}
            (dst/'result_ledger.json').write_text(json.dumps(ledger,indent=2),encoding='utf-8')
            logs=[]
            self._emit('status',f'Running {cfg.backend}, initial reconstruction change {projection_change:.3%}')
            def save(take_snapshot):
                d=solver.diagnostics()
                d['initial_solenoidal_reconstruction_change']=projection_change
                logs.append(d)
                if take_snapshot:
                    _,u=solver.fields()
                    if cfg.backend=='numpy':
                        w=solver.omega.copy();uu=u.copy()
                    else:
                        w=solver.get_omega_numpy();uu=u.detach().cpu().numpy()
                    fname=f'field_step_{solver.steps:05d}.npz'
                    np.savez_compressed(dst/fname,omega=w,
                                        velocity=uu,
                                        t=np.float64(solver.t),box=np.float64(cfg.box),
                                        backend=np.array(cfg.backend))
                    self._emit('snapshot',{'diag':d,'omega':w,'box':cfg.box,'file':fname,
                                           'output':str(dst)})
            save(True)
            while solver.t < cfg.final_time-1e-13 and solver.steps < cfg.max_steps and not self.stop.is_set():
                if self.pause.is_set():
                    time.sleep(.06)
                    continue
                dt1=min(cfg.final_time-solver.t,solver.stable_dt(cfl=cfg.cfl,dt_cap=cfg.dt_cap))
                solver.step(dt1)
                save(solver.steps%cfg.snapshot_stride==0 or solver.t>=cfg.final_time-1e-13)
            if solver.steps>=cfg.max_steps and solver.t<cfg.final_time-1e-13:
                ledger['run_status']='MAX_STEPS_REACHED'
            elif self.stop.is_set():ledger['run_status']='USER_STOPPED'
            else:ledger['run_status']='COMPLETED_EXPLORATORY'
            if logs:
                e0=logs[0]['energy_omega_dot_A']; e1=logs[-1]['energy_omega_dot_A']
                ledger['energy_drift_relative']=float((e1-e0)/max(abs(e0),1e-30))
                ledger['max_boundary_omega_frac']=float(max(x['boundary_omega_frac'] for x in logs))
            ledger['steps']=solver.steps;ledger['actual_time']=solver.t
            (dst/'diagnostics.json').write_text(json.dumps(logs,indent=2),encoding='utf-8')
            if logs:
                keys=sorted(set().union(*(r.keys() for r in logs)))
                with (dst/'diagnostics.csv').open('w',newline='',encoding='utf-8') as f:
                    wr=csv.DictWriter(f,fieldnames=keys)
                    wr.writeheader()
                    wr.writerows(logs)
            (dst/'result_ledger.json').write_text(json.dumps(ledger,indent=2),encoding='utf-8')
            report=f'''# Euler 3D GUI run — {VERSION}

- Geometry: {cfg.preset}
- Backend: {cfg.backend}
- Grid: {cfg.grid}^3; box: {cfg.box}; sigma: {cfg.sigma}
- GUI input repair: {json.dumps(cfg.repair_record,sort_keys=True) if cfg.repair_record else 'NONE'}
- dt cap: {cfg.dt_cap}; requested t_final: {cfg.final_time}; actual t_final: {solver.t}
- Initial reconstructed vorticity relative change: {projection_change:.8g}
- Energy drift (omega·A): {ledger.get('energy_drift_relative',float('nan')):.8g}
- Maximum boundary vorticity ratio: {ledger.get('max_boundary_omega_frac',float('nan')):.8g}
- Run status: {ledger['run_status']}
- Physics status: UNRESOLVED / NOT_CERTIFIED

Equations: omega_t = curl(u cross omega), u = curl(A), -Delta(A) = omega;
velocity evaluated by the existing grid-mollified, zero-padded free-space potential.
The two reported kinetic energies (omega·A over grid and u² in finite box)
are NOT presumed identical under finite-box and numerical smoothing.

Actual 3D omega and velocity are stored in field_step_*.npz; plotted tube meshes
are reference geometry only. Space/time/core/box convergence and material vortex
transport have NOT been certified. Framework Generator 0.4.0 / Framework 1.1.2
are NOT invoked by the GUI Euler worker (only by separate P1C commands).

Reference: P. G. Saffman (1992), Vortex Dynamics, Cambridge University Press,
doi:10.1017/CBO9780511624063.
'''
            (dst/'RUN_REPORT.md').write_text(report,encoding='utf-8')
            self._emit('completed',{'output':str(dst),'ledger':ledger})
        except Exception as e:
            self._emit('error',{'message':str(e),'traceback':traceback.format_exc()})
