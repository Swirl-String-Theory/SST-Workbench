"""Independent diagnostic kernels. No source here claims physical Euler certification."""
from __future__ import annotations
import math
import numpy as np

CANON = {
    "swirl_speed_m_s": 1.09384563e6,
    "r_c_m": 1.40897017e-15,
    "rho_f_kg_m3": 7.0e-7,
    "rho_core_kg_m3": 3.8934358266918687e18,
    "F_swirl_max_N": 29.053507,
    "F_gr_max_N": 3.02563e43,
}
CANON["gamma0_m2_s"] = 2 * math.pi * CANON["r_c_m"] * CANON["swirl_speed_m_s"]


def rankine_vtheta(r: np.ndarray, a: float, gamma: float) -> np.ndarray:
    """Axisymmetric, piecewise-uniform-vorticity vortex control (not a trefoil)."""
    r = np.asarray(r, dtype=np.float64)
    if a <= 0: raise ValueError('a must be positive')
    return gamma / (2 * math.pi) * np.where(r <= a, r / a**2, 1 / np.maximum(r, 1e-300))


def gaussian_vtheta(r: np.ndarray, a: float, gamma: float) -> np.ndarray:
    """Smooth Gaussian-vorticity control; a is NOT a discontinuous core boundary."""
    r = np.asarray(r, dtype=np.float64)
    if a <= 0: raise ValueError('a must be positive')
    z = r / a
    return gamma / (2 * math.pi * a) * np.where(np.abs(z) < 1e-12, z, -np.expm1(-(z**2)) / np.maximum(z, 1e-300))


def gaussian_gamma_enclosed(r: np.ndarray, a: float, gamma: float) -> np.ndarray:
    r = np.asarray(r, dtype=np.float64)
    return gamma * (-np.expm1(-(r / a)**2))


def _extrapolate_to_a(r, v, a):
    x = np.asarray(r, dtype=float) - a
    y = np.asarray(v, dtype=float)
    if len(x) < 3 or len(np.unique(x)) != len(x):
        raise ValueError('Need >=3 distinct samples per side')
    # Independently fit inside/outside data near the nominal interface.
    p = np.polynomial.polynomial.polyfit(x, y, deg=2)
    return float(p[0])


def core_match(r, vtheta, a, n_near=5):
    """One-sided extrapolation through a pre-registered nominal radius."""
    r, vtheta = np.asarray(r, float), np.asarray(vtheta, float)
    if a <= 0 or len(r) != len(vtheta) or not np.all(np.isfinite(vtheta)):
        raise ValueError('Invalid profile/radius')
    if np.any(r <= 0) or np.any(np.diff(r) <= 0):
        raise ValueError('r must be strictly increasing and positive')
    il = np.flatnonzero(r < a)
    ir = np.flatnonzero(r > a)
    if len(il) < n_near or len(ir) < n_near or n_near < 3:
        raise ValueError('Too few samples on one or both sides')
    v_l = _extrapolate_to_a(r[il[-n_near:]], vtheta[il[-n_near:]], a)
    v_r = _extrapolate_to_a(r[ir[:n_near]], vtheta[ir[:n_near]], a)
    err = abs(v_l - v_r) / max(abs(v_l), abs(v_r), 1e-300)
    return {'inside_extrapolated':v_l, 'outside_extrapolated':v_r,
            'epsilon_match':float(err), 'nominal_radius':float(a),
            'interpretation':'continuity diagnostic; not stability proof'}


def cascade_metrics(velocity, box_length, cutoff_k, density=1.0):
    """3D Parseval-consistent energy fractions for actual uniform periodic-grid snapshots.
    Expected velocity [T,N,N,N,3]. The k=0 mean flow is excluded from
    internal-mode numerator and denominator to avoid Galilean contamination.
    """
    v = np.asarray(velocity)
    if v.ndim != 5 or v.shape[-1] != 3 or not (v.shape[1] == v.shape[2] == v.shape[3]):
        raise ValueError('Expected velocity [time,N,N,N,3]')
    if not np.isfinite(v).all() or box_length <= 0 or cutoff_k <= 0 or density <= 0:
        raise ValueError('Invalid data/scales')
    n = v.shape[1]
    if n < 8: raise ValueError('N<8')
    k = np.fft.fftfreq(n, d=box_length/n) * 2 * math.pi
    kx,ky,kz = np.meshgrid(k,k,k,indexing='ij')
    km = np.sqrt(kx*kx+ky*ky+kz*kz)
    if cutoff_k >= np.max(km): raise ValueError('physical k cutoff above resolved band')
    uv_mask=(km > cutoff_k); inner_mask=(km > 0)
    eta=[]; total=[]; mean_flow=[]; divergence=[]
    volume = box_length**3
    for field in v:
        # FFT normalization: sum_x |u|^2 = N^-3 sum_k |uhat|^2
        uh = np.fft.fftn(field.astype(np.float64),axes=(0,1,2))
        ph = np.sum(abs(uh)**2,axis=-1)
        e_nonzero = float(np.sum(ph[inner_mask]))
        if e_nonzero <= 0: raise ValueError('No nonzero spatial modes')
        eta.append(float(np.sum(ph[uv_mask])/e_nonzero))
        total.append(float(0.5*density*volume*np.mean(np.sum(field**2,axis=-1))))
        mean_flow.append(float(np.sqrt(np.sum(np.mean(field,axis=(0,1,2))**2))))
        divhat = kx*uh[...,0]+ky*uh[...,1]+kz*uh[...,2]
        # Dimensionless diagnostic: rms(div u)/(kmax * rms(u))
        div = math.sqrt(float(np.sum(abs(divhat)**2))) / max(math.sqrt(float(np.sum(ph)))*np.max(km),1e-300)
        divergence.append(float(div))
    e0=total[0]
    return {'eta_uv':eta, 'kinetic_energy':total,
            'max_relative_energy_drift':float(max(abs(np.array(total)-e0))/max(abs(e0),1e-300)),
            'max_relative_divergence':float(max(divergence)),
            'mean_flow_speed':mean_flow,
            'cutoff_k_inverse_length':cutoff_k,
            'n_grid':n,
            'note':'Spatial Fourier content is not uniquely internal knot-mode energy; require localized modal decomposition before strong claim.'}


def rotation_matrix(q):
    q=np.asarray(q,float); q=q/np.linalg.norm(q)
    w,x,y,z=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def uniform_rotations(n, seed=1729):
    rng=np.random.default_rng(seed)
    q=rng.normal(size=(n,4))
    q=q/np.linalg.norm(q,axis=1)[:,None]
    return np.stack([rotation_matrix(qi) for qi in q])


def ring_midpoints(n, radius=1.0):
    if n < 8 or radius <= 0: raise ValueError('bad geometry')
    t=2*math.pi*(np.arange(n)+0.5)/n
    dt=2*math.pi/n
    xyz=np.stack([radius*np.cos(t),radius*np.sin(t),np.zeros(n)],axis=1)
    dl=np.stack([-radius*np.sin(t)*dt,radius*np.cos(t)*dt,np.zeros(n)],axis=1)
    return xyz,dl


def filament_energy_gradient_proxy(x1, dl1, x2, dl2, distance, core_a, rho=1.0, gamma1=1.0, gamma2=1.0):
    """Minus separation derivative of regularized *cross-energy*, not a physical force law.
    x2 is shifted by +distance*z. Distinct curve elements required.
    """
    if core_a <= 0 or rho <= 0 or distance <= 0: raise ValueError('invalid physical arguments')
    r = x2[None,:,:] + np.array([0.,0.,distance])[None,None,:] - x1[:,None,:]
    r2=np.sum(r*r,axis=-1)+core_a**2
    dot=dl1@dl2.T
    prefactor=rho*gamma1*gamma2/(4*math.pi)
    # U' = - const * sum dot*Rz/r^3 ; thus -dU/dd below.
    return float(prefactor*np.sum(dot*r[...,2]/r2**1.5))


def ring_orientation_control(n_segments=64, rotations=24, distances=(4.,6.,8.,12.), core_a=0.1, seed=1729):
    x,dl=ring_midpoints(n_segments)
    rots=uniform_rotations(rotations,seed)
    out=[]
    for d in distances:
        vals=[]
        for i,R in enumerate(rots):
            # fixed ring 1 and randomly oriented ring 2
            vals.append(filament_energy_gradient_proxy(x,dl,x@R.T,dl@R.T,d,core_a))
        vals=np.array(vals)
        avg=float(np.mean(vals)); std=float(np.std(vals,ddof=1))
        sem=std/math.sqrt(len(vals))
        out.append({'distance':float(d),'sample_size':len(vals),'mean_proxy':avg,'rms_proxy':float(np.sqrt(np.mean(vals**2))),
                    'std_proxy':std,'sem_proxy':sem,
                    'epsilon_orient':(std/abs(avg) if abs(avg)>3*sem else None),
                    'mean_resolved': bool(abs(avg)>3*sem),
                    'values':vals.tolist()})
    return {'kind':'regularized_filament_cross_energy_gradient_proxy','data':out,
            'note':'Never identify proxy with measured hydrodynamic force or gravitational monopole.'}


def force_orientation_metrics(rows):
    """Analyze independent force measurements: iterable dict with distance, orientation_id, force_radial.
    Expects repeatable physical force measurements, not a filament energy proxy.
    """
    out=[]
    distances=sorted(set(float(x['distance']) for x in rows))
    for d in distances:
        data=[x for x in rows if float(x['distance']) == d]
        ids=[str(x['orientation_id']) for x in data]
        if len(data)<4 or len(set(ids)) != len(ids):
            raise ValueError('Need >=4 distinct orientation_id at each distance')
        forces=np.array([float(x['force_radial']) for x in data],float)
        if not np.isfinite(forces).all(): raise ValueError('nonfinite forces')
        mean=float(forces.mean()); sd=float(forces.std(ddof=1)); sem=sd/math.sqrt(len(forces))
        out.append({'distance':d,'n':len(forces),'mean_force':mean,'std_force':sd,'sem_force':sem,
                    'epsilon_orient': sd/abs(mean) if abs(mean)>3*sem and sd>0 else (0. if abs(mean)>3*sem else None),
                    'mean_resolved':abs(mean)>3*sem,'rms_force':float(np.sqrt(np.mean(forces**2)))})
    fitting=[r for r in out if r['mean_resolved'] and abs(r['mean_force'])>0]
    slope = None
    if len(fitting)>=3 and len(set(np.sign(r['mean_force']) for r in fitting))==1:
        slope = float(-np.polyfit(np.log([r['distance'] for r in fitting]),
                                      np.log([abs(r['mean_force']) for r in fitting]),1)[0])
    return {'points':out,'fitted_force_exponent':slope,
            'note':'Finite-distance fit and orientation sampling alone cannot prove asymptotic universality.'}
