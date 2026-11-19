"""Development-only regularized closed-filament Biot--Savart dynamics.

This is a reduced filament model, not a converged solution of 3D Euler.
All coordinates and parameters are dimensionless, with length R0 and time
R0**2/Gamma0. Closed hairpin curves provide local, finite background legs.
No viscosity, thermal noise, driving, remeshing or reconnection is introduced.
"""
from __future__ import annotations
import numpy as np

PI = np.pi

def ring(n: int, radius: float = 1.0, z: float = 0.0) -> np.ndarray:
    theta=np.arange(n,dtype=np.float64)*(2*PI/n)
    return np.column_stack([radius*np.cos(theta),radius*np.sin(theta),np.full(n,z)])

def hairpin(n: int, d: float=2.2, y: float=0.0, width: float=2.5,
            half_height: float=5.0, deformation: float=0.0) -> np.ndarray:
    """Smooth closed ellipse, with a near-vertical active leg and distant return."""
    u=np.arange(n,dtype=np.float64)*(2*PI/n)
    x=d+width*(1-np.cos(u))
    z=half_height*np.sin(u)
    x=x+deformation*np.exp(-(z/1.5)**2)*np.sin(2*u)
    return np.column_stack([x,np.full(n,y),z])

def flatten(curves: list[np.ndarray], circulation: list[float]):
    if len(curves)!=len(circulation):raise ValueError('curve/circulation mismatch')
    segments=[]; mids=[]; strengths=[]
    for curve,g in zip(curves,circulation):
        if not np.isfinite(curve).all() or curve.ndim!=2 or curve.shape[1]!=3 or len(curve)<8:
            raise ValueError('invalid closed curve')
        end=np.roll(curve,-1,axis=0)
        segments.append(end-curve)
        mids.append(.5*(curve+end))
        strengths.append(np.full(len(curve),float(g)))
    return np.concatenate(mids),np.concatenate(segments),np.concatenate(strengths)

def velocity_numpy(curves: list[np.ndarray], circulation: list[float], core: float,
                   query: np.ndarray | None = None, chunk: int=128) -> np.ndarray:
    if core<=0:raise ValueError('core must be positive')
    mid,dl,g=flatten(curves,circulation)
    X=np.concatenate(curves) if query is None else np.asarray(query,dtype=float)
    out=np.empty_like(X,dtype=float)
    for k in range(0,len(X),chunk):
        r=X[k:k+chunk,None,:]-mid[None,:,:]
        denom=(np.einsum('ijk,ijk->ij',r,r)+core**2)**1.5
        out[k:k+chunk]=(np.cross(dl[None,:,:],r)*(g[None,:,None]/denom[:,:,None])).sum(axis=1)/(4*PI)
    return out

def step_midpoint(curves, circulation, core:float,dt:float,velocity=velocity_numpy):
    lengths=[len(c) for c in curves]
    vel=velocity(curves,circulation,core)
    blocks=np.split(vel,np.cumsum(lengths)[:-1])
    half=[c+.5*dt*v for c,v in zip(curves,blocks)]
    mid=velocity(half,circulation,core)
    out=np.split(mid,np.cumsum(lengths)[:-1])
    return [c+dt*v for c,v in zip(curves,out)]

def regularized_energy(curves,circulation,core:float,rho:float=1.0):
    """Symmetric regularized closed-line energy surrogate, incl. interaction.
    E_ij = rho Gamma_i Gamma_j/(8 pi) sum_(s,t) dl_s dot dl_t / sqrt(r^2+a^2).
    Matrix Eij sums to total E; off-diagonal appears twice in total.
    """
    mids=[]; dls=[]
    for c in curves:
        end=np.roll(c,-1,axis=0);mids.append((c+end)/2);dls.append(end-c)
    C=len(curves); parts=np.zeros((C,C))
    for i in range(C):
        for j in range(i,C):
            d=mids[i][:,None,:]-mids[j][None,:,:]
            sep=np.sqrt(np.einsum('ijk,ijk->ij',d,d)+core*core)
            terms=dls[i]@dls[j].T
            val=rho*circulation[i]*circulation[j]*np.sum(terms/sep)/(8*PI)
            parts[i,j]=val;parts[j,i]=val
    return parts

def diagnostics(curves,circulations,core):
    energy=regularized_energy(curves,circulations,core)
    ring_energy=float(energy[:2,:2].sum())
    bg_energy=float(energy[2:,2:].sum())
    interaction=float(2*energy[:2,2:].sum())
    total=float(energy.sum())
    length=np.array([np.linalg.norm(np.roll(c,-1,axis=0)-c,axis=1).sum() for c in curves])
    return {'E_total':total,'E_ring':ring_energy,'E_background':bg_energy,
            'E_interaction':interaction,'lengths':length.tolist(),
            'energy_closure_error':float(abs(total-ring_energy-bg_energy-interaction))}

def initial_conditions(n=48, background=1, deformation=0.0):
    curves=[ring(n,1,-.34),ring(n,.88,.34)]
    gammas=[1.,1.]
    for k in range(background):
        curves.append(hairpin(n,2.1,k*1.4,2.5,5.0,deformation*((-1)**k)))
        gammas.append(0.5)
    return curves,gammas

def run_pair(*,n=48,background=1,deformation=0.0,core=.14,dt=.004,steps=15,
             record_full=False):
    curves,g=initial_conditions(n,background,deformation)
    d0=diagnostics(curves,g,core)
    ts=[0.]; traces=[np.mean(curves[0],axis=0).tolist()+np.mean(curves[1],axis=0).tolist()]
    ledger=[d0]
    for s in range(steps):
        curves=step_midpoint(curves,g,core,dt)
        ts.append((s+1)*dt)
        traces.append(np.mean(curves[0],axis=0).tolist()+np.mean(curves[1],axis=0).tolist())
        ledger.append(diagnostics(curves,g,core))
    return {'time':np.array(ts),'trace':np.array(traces),
            'energy':np.array([v['E_total'] for v in ledger]),
            'E_ring':np.array([v['E_ring'] for v in ledger]),
            'E_background':np.array([v['E_background'] for v in ledger]),
            'E_interaction':np.array([v['E_interaction'] for v in ledger]),
            'lengths':np.array([v['lengths'] for v in ledger]),
            'closure_error':max(v['energy_closure_error'] for v in ledger),
            'curves_final':curves if record_full else None}
