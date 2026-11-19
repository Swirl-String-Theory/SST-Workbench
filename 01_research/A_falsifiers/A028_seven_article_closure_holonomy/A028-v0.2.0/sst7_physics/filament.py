"""Independent float64 regularized filament screen. NOT full 3D finite-core Euler.

For Ruban curves, includes the documented local induction coefficient. For
ring/control interactions this is a new hybrid research model, not Ruban's
original tested system. No remeshing, damping, or artificial stabilization.
"""
from __future__ import annotations
import numpy as np
from dataclasses import dataclass

@dataclass
class State:
    parts:list[np.ndarray]
    gamma:np.ndarray
    core:np.ndarray
    lia:np.ndarray
    def copy(self):return State([x.copy() for x in self.parts],self.gamma.copy(),self.core.copy(),self.lia.copy())


def from_npz(data):
    off=data['offsets']; pts=data['points']
    if off[0]!=0 or off[-1]!=len(pts) or not np.all(np.diff(off)>2):raise ValueError('bad offsets')
    return State([np.asarray(pts[a:b],dtype=np.float64).copy() for a,b in zip(off[:-1],off[1:])],
                 np.asarray(data['gamma'],float),np.asarray(data['core'],float),np.asarray(data['lia'],float))


def biot_savart(state:State, probes:np.ndarray):
    """V_i = sum_j Gamma_j/(4*pi) int dX_j x (x_i-X_j) / (distance^2+delta_j^2)^(3/2)."""
    probes=np.asarray(probes,dtype=np.float64)
    out=np.zeros_like(probes)
    for pts,g,a in zip(state.parts,state.gamma,state.core):
        dl=np.roll(pts,-1,axis=0)-pts
        mid=pts+.5*dl
        d=probes[:,None,:]-mid[None,:,:]
        q=np.einsum('ijk,ijk->ij',d,d)+a*a
        contribution=np.cross(dl[None,:,:],d)/q[...,None]**1.5
        out+=float(g/(4*np.pi))*np.sum(contribution,axis=1)
    return out


def velocity(state:State):
    n=[len(p) for p in state.parts]
    x=np.concatenate(state.parts)
    v=biot_savart(state,x)
    o=0
    for p,coeff in zip(state.parts,state.lia):
        m=len(p)
        if coeff:
            # Centered derivatives in periodic index j (parameter step cancels).
            d1=(np.roll(p,-1,axis=0)-np.roll(p,1,axis=0))*.5
            d2=np.roll(p,-1,axis=0)-2*p+np.roll(p,1,axis=0)
            v[o:o+m]+=coeff*np.cross(d1,d2)/np.maximum(np.linalg.norm(d1,axis=1)**3,1e-30)[:,None]
        o+=m
    return [p.copy() for p in np.split(v,np.cumsum(n)[:-1])]


def stage(s:State, vel, scale):
    return State([x+scale*v for x,v in zip(s.parts,vel)],s.gamma,s.core,s.lia)


def step_rk4(s:State,dt:float):
    k1=velocity(s);k2=velocity(stage(s,k1,dt/2));k3=velocity(stage(s,k2,dt/2));k4=velocity(stage(s,k3,dt))
    return State([x+dt*(a+2*b+2*c+d)/6 for x,a,b,c,d in zip(s.parts,k1,k2,k3,k4)],s.gamma,s.core,s.lia)


def impulse(s:State):
    """I/rho = (1/2) sum Gamma_j int X_j cross dX_j [m^4/s or scale-dependent]."""
    total=np.zeros(3)
    for x,g in zip(s.parts,s.gamma):
        total+=g*.5*np.sum(np.cross(x,np.roll(x,-1,axis=0)-x),axis=0)
    return total


def length(s:State):
    return np.asarray([np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1).sum() for x in s.parts])


def tube_spacing_ratio(s:State):
    vals=[]
    for x in s.parts:
        seg=np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1)
        vals.append(float(np.max(seg)/max(np.min(seg),1e-30)))
    return max(vals)


def ring_stats(s:State):
    res=[]
    for x in s.parts:
        r=np.linalg.norm(x[:,:2],axis=1)
        res.append({'z_center':float(np.mean(x[:,2])),'radius_mean':float(np.mean(r)),
                    'radius_std':float(np.std(r)),'center_xy':np.mean(x[:,:2],axis=0).tolist()})
    return res


def shape_rms_aligned(x,y):
    """Rigid translation + SO(3) rotation removed; no nonphysical scale fit."""
    if len(x)!=len(y):raise ValueError('unmatched discretizations')
    a=x-x.mean(axis=0);b=y-y.mean(axis=0)
    u,s,vt=np.linalg.svd(a.T@b)
    flip=np.diag([1.,1.,np.sign(np.linalg.det(u@vt))])
    aligned=a@(u@flip@vt)
    scale=max(np.sqrt(np.mean(np.sum(b*b,axis=1))),1e-30)
    return float(np.sqrt(np.mean(np.sum((aligned-b)**2,axis=1)))/scale)


def perturb(s:State,seed:int=20261107,amplitude:float=1e-4):
    t=s.copy();rng=np.random.default_rng(seed)
    # Fixed smooth Fourier modes. All geometry cases have same nominal excitation.
    x=t.parts[0];j=np.arange(len(x));theta=2*np.pi*j/len(x)
    d=np.zeros_like(x)
    for m in (2,3,5):
        a=rng.normal(size=3);b=rng.normal(size=3)
        d+=(np.sin(m*theta)[:,None]*a+np.cos(m*theta)[:,None]*b)/m
    norm=max(float(np.sqrt(np.mean(np.sum(d*d,axis=1)))),1e-30)
    radius=float(np.sqrt(np.mean(np.sum((x-x.mean(axis=0))**2,axis=1))))
    t.parts[0]=x+amplitude*radius*d/norm
    return t


def signed_switches(x,eps):
    # Discard near-degenerate steps, require actual sign changes outside tolerance.
    z=np.asarray(x,float)
    signs=np.sign(z[np.abs(z)>eps]);return int(np.sum(signs[1:]*signs[:-1]<0)) if len(signs)>1 else 0


def leapfrog_screen(z_a,z_b,r_a,r_b,epsilon_z,epsilon_r):
    ax=signed_switches(np.asarray(z_a)-np.asarray(z_b),epsilon_z)
    rad=signed_switches(np.asarray(r_a)-np.asarray(r_b),epsilon_r)
    return {'axial_order_reversals':ax,'radial_order_reversals':rad,
            'preliminary_leapfrog_candidate':bool(ax>=4 and rad>=2),
            'statement':'SCREEN_ONLY: passive ordering or point-filament swaps do not certify full Euler material vorticity'}


def simulate(s:State,final_time:float,dt_max:float,max_steps:int=5000,amp:float=1e-4,seed:int=20261107):
    if final_time<=0 or dt_max<=0:raise ValueError('invalid time')
    steps=int(np.ceil(final_time/dt_max));
    if steps>max_steps:raise ValueError(f'time steps {steps}>max_steps {max_steps}')
    dt=final_time/steps
    original=s.copy(); perturbed=perturb(s,seed,amp)
    start_shape=shape_rms_aligned(original.parts[0],perturbed.parts[0])
    start_imp=impulse(s)
    series=[];archive=[]
    for k in range(steps+1):
        if k==0 or k==steps or k%max(1,steps//80)==0:
            st=ring_stats(s)
            sh=shape_rms_aligned(s.parts[0],perturbed.parts[0])
            record={'t':k*dt,'shape_diff':sh,'shape_growth':sh/max(start_shape,1e-30),
                    'length':length(s).tolist(),'impulse_div_rho':impulse(s).tolist(),
                    'segment_aspect':tube_spacing_ratio(s),'components':st}
            if not all(np.isfinite(p).all() for p in s.parts): raise FloatingPointError('NONFINITE_FILAMENT')
            if record['segment_aspect']>25:raise RuntimeError('MESH_DISTORTION_STOP (no silent remeshing)')
            series.append(record)
            archive.append([x.copy() for x in s.parts])
        if k<steps:
            s=step_rk4(s,dt)
            perturbed=step_rk4(perturbed,dt)
    # Normalize by sum of absolute component impulses: avoids cancellation nulls.
    denom=sum(float(np.linalg.norm(impulse(State([p],np.array([g]),np.array([c]),np.array([l])))))
              for p,g,c,l in zip(original.parts,original.gamma,original.core,original.lia))
    impulse_err=float(np.linalg.norm(impulse(s)-start_imp)/max(denom,1e-30))
    track=None
    rings_at_start=(len(original.parts)==2 and all(
        np.std(p[:,2])/max(np.mean(np.linalg.norm(p[:,:2],axis=1)),1e-30)<.02 and
        np.std(np.linalg.norm(p[:,:2],axis=1))/max(np.mean(np.linalg.norm(p[:,:2],axis=1)),1e-30)<.02
        for p in original.parts))
    if rings_at_start:
        track=leapfrog_screen([q['components'][0]['z_center'] for q in series],
                              [q['components'][1]['z_center'] for q in series],
                              [q['components'][0]['radius_mean'] for q in series],
                              [q['components'][1]['radius_mean'] for q in series],
                              epsilon_z=.5*min(s.core),epsilon_r=.5*min(s.core))
    return {'dt':dt,'steps':steps,'final_time':final_time,'series':series,
            'perturbation_amplitude':amp,'perturbation_seed':seed,'starting_shape_rms':start_shape,
            'final_shape_growth':series[-1]['shape_growth'],'impulse_relative_drift':impulse_err,
            'length_change_ratio':(length(s)/length(original)).tolist(),
            'leapfrog':track,'snapshots':archive,'dimensional_consistency':'source positions/gamma/core must have matching units',
            'scientific_status':'FILAMENT_MODEL_SCREEN_ONLY; NOT EULER-CERTIFIED'}
