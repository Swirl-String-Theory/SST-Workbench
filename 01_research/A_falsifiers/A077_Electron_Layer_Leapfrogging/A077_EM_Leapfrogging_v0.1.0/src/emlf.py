"""Exploratory finite-filament Rosenhead--Moore vortex solver (not a full Euler code).

Two periodic helices with the same circulation, image-truncated periodic Biot--Savart,
fixed-parameter material points, RK4. Designed as a reproducible geometric
benchmark only. EM claims tested separately by exact algebraic counterexamples.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, platform, sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence
import numpy as np

VERSION = '0.1.0'

@dataclass(frozen=True)
class Config:
    L: float = math.pi
    R: float = 1.0
    a: float = 0.1
    gamma: float = 1.0
    n_per_helix: int = 32
    image_layers: int = 2
    dt: float = 0.015
    steps: int = 100
    shift_fraction: float = 0.025  # L/40; experiment compares zero vs this
    output_every: int = 5
    
    def validate(self):
        assert self.L > 0 and self.R > 0 and self.a > 0
        assert self.gamma != 0 and self.n_per_helix >= 8
        assert self.image_layers >= 0 and self.dt > 0 and self.steps >= 1
        assert self.output_every >= 1


def init_pair(cfg: Config, shift_fraction: float) -> np.ndarray:
    z = cfg.L * np.arange(cfg.n_per_helix, dtype=float) / cfg.n_per_helix
    theta = 2 * np.pi * z / cfg.L
    phases = [0.0, np.pi - 2*np.pi*shift_fraction]
    return np.stack([np.column_stack([cfg.R*np.cos(theta+p),cfg.R*np.sin(theta+p),z])
                     for p in phases])


def _segment_geometry(curves: np.ndarray, L: float):
    # Finite differences close each strand only under z -> z+L (not in R^3).
    next_nodes = np.roll(curves, -1, axis=1).copy()
    next_nodes[:,-1,2] += L
    dl = next_nodes - curves
    midpoint = (next_nodes + curves)/2.
    return dl.reshape(-1,3), midpoint.reshape(-1,3)


def biot_savart_periodic(curves: np.ndarray, cfg: Config) -> np.ndarray:
    """Truncated periodic-image Rosenhead--Moore integral, regularized core a.
    Velocity: (gamma/4pi) sum dl x (x-x_mid) / (|x-x_mid|^2+a^2)^(3/2).
    Finite image cutoff is NOT converged by default and self dynamics is modeled.
    """
    target = curves.reshape(-1,3)
    dl, mid = _segment_geometry(curves, cfg.L)
    velocity = np.zeros_like(target)
    for k in range(-cfg.image_layers, cfg.image_layers+1):
        imid = mid.copy()
        imid[:,2] += k*cfg.L
        dr = target[:,None,:] - imid[None,:,:]
        d2 = np.sum(dr*dr,axis=-1) + cfg.a**2
        contrib = np.cross(dl[None,:,:],dr) / (d2[:,:,None] ** 1.5)
        velocity += cfg.gamma/(4*np.pi) * np.sum(contrib,axis=1)
    return velocity.reshape(curves.shape)


def rk4_step(curves: np.ndarray, cfg: Config) -> np.ndarray:
    d = cfg.dt
    k1 = biot_savart_periodic(curves,cfg)
    k2 = biot_savart_periodic(curves + .5*d*k1,cfg)
    k3 = biot_savart_periodic(curves + .5*d*k2,cfg)
    k4 = biot_savart_periodic(curves + d*k3,cfg)
    return curves + (d/6.)*(k1+2*k2+2*k3+k4)


def diagnostics(curves: np.ndarray, cfg: Config, t: float):
    k = 2*np.pi / cfg.L
    h = np.mean((curves[:,:,0]+1j*curves[:,:,1])*np.exp(-1j*k*curves[:,:,2]),axis=1)
    radii = np.hypot(curves[:,:,0],curves[:,:,1])
    # Phase difference across helical modes, in [-pi,pi]
    relative_phase = np.angle(h[1]*np.conj(h[0]))
    return {'t':float(t), 'amplitude_1':float(abs(h[0])), 'amplitude_2':float(abs(h[1])),
            'phase_diff':float(relative_phase),
            'radius_mean_1':float(np.mean(radii[0])),
            'radius_mean_2':float(np.mean(radii[1])),
            'radius_std_1':float(np.std(radii[0])),
            'radius_std_2':float(np.std(radii[1])),
            'z_mean_1':float(np.mean(curves[0,:,2])),
            'z_mean_2':float(np.mean(curves[1,:,2]))}


def run_pair(cfg: Config, shift_fraction: float):
    x = init_pair(cfg, shift_fraction)
    trace = [diagnostics(x,cfg,0.)]
    for step in range(1,cfg.steps+1):
        x = rk4_step(x,cfg)
        if (step % cfg.output_every == 0) or (step == cfg.steps):
            trace.append(diagnostics(x,cfg,step*cfg.dt))
        if not np.all(np.isfinite(x)):
            raise FloatingPointError(f'non-finite filament state at step {step}')
    return x,trace


def em_local_field_tests():
    """Algebraic tests of a proposed field mapping, NOT of electromagnetic physics.
    Velocity from an exact steady 2D Taylor-Green Euler solution on [0,2pi]^2.
    rho_f, epsilon0 and kappa are arbitrary here and do not set wave physics.
    """
    n=128
    x=2*np.pi*np.arange(n)/n
    X,Y=np.meshgrid(x,x,indexing='ij')
    ux=np.sin(X)*np.cos(Y)
    uy=-np.cos(X)*np.sin(Y)
    omega=2*np.sin(X)*np.sin(Y)
    # Set kappa=1 in nondimensional demonstration. E = -(v x omega) 
    ex=-uy*omega
    ey=ux*omega
    # B = (0,0,omega), hence E dot B == 0 identically
    electric=np.stack([ex,ey,np.zeros_like(ex)],axis=-1)
    magnetic=np.stack([np.zeros_like(omega),np.zeros_like(omega),omega],axis=-1)
    orthogonality=float(np.max(np.abs(np.sum(electric*magnetic,axis=-1))))
    # Spectral derivatives of E in periodic box; integral div(E) == 0.
    freq=np.fft.fftfreq(n, d=(2*np.pi/n))*2*np.pi
    fx,fy=np.meshgrid(freq,freq,indexing='ij')
    dx=np.fft.ifft2(1j*fx*np.fft.fft2(ex)).real
    dy=np.fft.ifft2(1j*fy*np.fft.fft2(ey)).real
    rho=dx+dy
    net_charge=float(np.sum(rho)*(2*np.pi/n)**2)
    charge_l2=float(np.sqrt(np.mean(rho*rho)))
    # For Taylor-Green flow, omega is steady; curl(E) = 0 analytically.
    curl_e=np.fft.ifft2(1j*fx*np.fft.fft2(ey)-1j*fy*np.fft.fft2(ex)).real
    faraday_residual=float(np.max(np.abs(curl_e)))
    return {
        'E_dot_B_max':orthogonality,
        'net_charge_periodic':net_charge,
        'local_charge_L2':charge_l2,
        'steady_faraday_curlE_max':faraday_residual,
        'linearized_Euler_at_rest': 'omega_frequency=0 for all k (unforced homogeneous rest)',
        'linearized_Maxwell_vacuum': 'omega_frequency=+/-c*|k| (two transverse modes)',
        'limitation':'No Maxwell Ampere closure, no net isolated charge, no vacuum wave branch.'
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):
            h.update(b)
    return h.hexdigest()


def save_csv(path: Path, rows: Sequence[dict]):
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config',default='config.json')
    ap.add_argument('--out',default='outputs')
    args=ap.parse_args()
    config_path=Path(args.config)
    cfg=Config(**json.loads(config_path.read_text(encoding='utf8')))
    cfg.validate()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    traces={}
    for label,shift in [('symmetric',0.),('shifted',cfg.shift_fraction)]:
        curves,trace=run_pair(cfg,shift)
        save_csv(out/f'{label}_trace.csv',trace)
        np.save(out/f'{label}_end.npy',curves)
        traces[label]=trace
    em=em_local_field_tests()
    data={
       'version':VERSION,'status':'EXPLORATORY_NOT_CERTIFIED',
       'reference_backend':{'name':'Python NumPy regularized periodic filament approximation',
            'executed':True,'result':'EXPLORATORY_NOT_EULER_VALIDATED'},
       'gpu_backend':{'name':'Intel Arc / NVIDIA CUDA','executed':False,'result':'NOT_RUN'},
       'Euler_Trajectory_Generator_v0_4_0':{'executed':False,'result':'NOT_CONNECTED'},
       'Canonical_Framework_v1_1_2':{'executed':False,'result':'NOT_CONNECTED'},
       'Ruban_Trefoil_seed':{'executed':False,'result':'NOT_CONNECTED'},
       'em_identity_test':em,
       'candidate_mapping': 'B=kappa*curl(v), E=-v cross B',
       'candidate_mapping_result':'FAIL_AS_GENERAL_MAXWELL_MODEL',
       'notes':['Faraday plus divB are algebraic identities of the candidate mapping.',
          'No electromagnetic waves or charge have been derived from Euler.',
          'A truncated periodic-image filament solver is not a verified finite-core Euler solution.',
          'Finite output time cannot demonstrate recurrence or long-time stability.'],
       'input_config':asdict(cfg),'sha256_config':sha256_file(config_path),
       'environment':{'python':platform.python_version(), 'numpy':np.__version__,
                      'platform':platform.platform()},
       'summary':{label:{'first':trace[0],'last':trace[-1]} for label,trace in traces.items()}}
    (out/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps({'status':data['status'], 'em':em,
                      'shifted_last':traces['shifted'][-1], 'results_file':str(out/'results.json')},indent=2))

if __name__=='__main__': main()
