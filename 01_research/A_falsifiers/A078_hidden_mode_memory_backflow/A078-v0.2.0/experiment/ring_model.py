"""A078 v0.2 finite-core coaxial ring *reduced* model, NOT 3D Euler certification.
All coordinates in R_ref, circulation in Gamma_ref, time in R_ref^2/Gamma_ref,
energy in rho_ref * Gamma_ref^2 * R_ref.  Regularized segment Biot-Savart.
Each ring remains exactly circular by axisymmetry in the reduced ansatz.
No viscosity, reconnecting, forcing, remeshing, or stochastic force is assumed.
"""
from __future__ import annotations
import hashlib
import json
import numpy as np

PI = np.pi


def ring_state():
    # First two rings are observable; the other seven are hidden circulations.
    return np.array([
        [1.0, -0.36], [0.87, 0.36],
        [0.58, 1.15], [0.76, -1.20], [1.17, 1.43],
        [1.39, -1.48], [1.66, 0.90], [1.98, -0.98], [2.27, 1.82],
    ], dtype=np.float64)


def base_circulations():
    return np.array([1.0, .90] + [.20]*7, dtype=np.float64)


def segment_geometry(state, nseg):
    state=np.asarray(state,dtype=np.float64)
    if state.ndim!=2 or state.shape[1]!=2 or not np.isfinite(state).all() or np.any(state[:,0]<=0):
        raise ValueError('R,z state must be finite and radii positive')
    if nseg<12: raise ValueError('need >=12 segments per ring')
    theta=2*np.pi*np.arange(nseg,dtype=float)/nseg
    theta1=theta+2*np.pi/nseg
    c0=np.stack((state[:,0,None]*np.cos(theta),state[:,0,None]*np.sin(theta),np.broadcast_to(state[:,1,None],(len(state),nseg))),axis=-1)
    c1=np.stack((state[:,0,None]*np.cos(theta1),state[:,0,None]*np.sin(theta1),np.broadcast_to(state[:,1,None],(len(state),nseg))),axis=-1)
    return .5*(c0+c1), c1-c0


def influence_matrix(state,nseg=32,core=.16):
    """B[i,axis,j] is (dR_i/dt, dz_i/dt) induced by Gamma_j=1.
    Shape = (number_of_rings, 2, number_of_rings).
    """
    if not (np.isfinite(core) and core>0):raise ValueError('positive finite core required')
    state=np.asarray(state,dtype=np.float64)
    m, dl = segment_geometry(state,nseg)
    query=np.stack((state[:,0],np.zeros(len(state)),state[:,1]),axis=1)
    r=query[:,None,None,:]-m[None,:,:,:]
    d=np.einsum('ijkl,ijkl->ijk',r,r)+core**2
    cross=np.cross(dl[None,:,:,:],r)
    v=np.sum(cross/d[:,:,:,None]**1.5,axis=2)/(4*PI)
    return np.stack((v[:,:,0],v[:,:,2]),axis=1)


def velocity(state,circulation, nseg=32,core=.16):
    return np.einsum('iaj,j->ia',influence_matrix(state,nseg,core),np.asarray(circulation,float))


def rk4_step(state, circulations,dt,nseg=32,core=.16, velocity_fn=velocity):
    f=lambda x: velocity_fn(x,circulations,nseg,core)
    k1=f(state);k2=f(state+.5*dt*k1);k3=f(state+.5*dt*k2);k4=f(state+dt*k3)
    return state+(dt/6)*(k1+2*k2+2*k3+k4)


def evolve(state,circulations,T,dt,nseg=32,core=.16,velocity_fn=velocity):
    steps=int(round(abs(T)/dt))
    if steps<1 or not np.isclose(steps*dt,abs(T),rtol=0,atol=1e-12):
        raise ValueError('T must be integer multiple of dt, |T|>0')
    h=float(T)/steps
    x=np.array(state,dtype=float,copy=True)
    for _ in range(steps):
        x=rk4_step(x,circulations,h,nseg,core,velocity_fn=velocity_fn)
        if not np.isfinite(x).all() or np.any(x[:,0]<=0):
            raise FloatingPointError('invalid dynamic radius or coordinates')
    return x


def matched_nullspace(state=None,nseg=32,core=.16):
    """Construct hidden circulation directions that have EXACTLY zero
    pointwise initial velocity influence on both circular observable rings
    by rotational symmetry (up to roundoff). Rank is checked, not presumed.
    """
    x=ring_state() if state is None else np.asarray(state,float)
    a=influence_matrix(x,nseg,core)[:2,:,2:].reshape(4,-1)
    _,s,vt=np.linalg.svd(a,full_matrices=True)
    rank=int(np.sum(s>s[0]*1e-11))
    null=vt[rank:].T
    if rank!=4 or null.shape[1]<2:
        raise ValueError(f'background response operator rank/space insufficient: rank={rank}, null={null.shape}')
    # Choose by a fixed *a priori* projection, never optimize against future outcomes.
    candidate=np.zeros(null.shape[0]);candidate[0]=1
    h=null@(null.T@candidate)
    if np.linalg.norm(h)<1e-10: h=null[:,0]
    h=h/np.linalg.norm(h)
    second=null[:,1] if abs(np.dot(null[:,1],h))<.95 else null[:,0]
    second=second-h*np.dot(second,h)
    second/=np.linalg.norm(second)
    return a,h,second,rank


def exact_match_pair(amplitude=.16,jitter=0.,nseg=32,core=.16,state=None):
    x=ring_state() if state is None else np.asarray(state,float)
    a,h,second,rank=matched_nullspace(x,nseg,core)
    b=base_circulations()
    if len(b)!=len(x):raise ValueError('unexpected control ring count')
    bg=np.zeros_like(b)
    bg[2:]=amplitude*h+jitter*second
    gm=b-bg;gp=b+bg
    if np.min(gm[2:])<=0 or np.min(gp[2:])<=0:
        raise ValueError('background circulation perturbation too large')
    um=velocity(x,gm,nseg,core)[:2]
    up=velocity(x,gp,nseg,core)[:2]
    mismatch=float(np.max(np.abs(um-up)))
    return x,gm,gp,{'rank':rank,'null_dimension':len(h)-rank,
          'matching_error_max_abs':mismatch,
          'relative_matching_error':mismatch/max(np.max(np.abs(um)),1e-15),
          'null_residual_inf':float(np.max(abs(a@h))),
          'circulation_delta_L2':float(np.linalg.norm(gp-gm)),
          'observable_state_dof':8,'n_hidden_circulation':len(h)}


def energy_components(state, g, core=.16,nseg=32,rho=1.0):
    """Symmetric *surrogate* regularized line energy; exact decomposition
    into ring self+mutual, environment, cross interaction. No Hamiltonian
    conservation theorem is asserted for this discretization.
    """
    mids,dls=segment_geometry(state,nseg)
    diff=mids[:,None,:,None,:]-mids[None,:,None,:,:]
    inv=1/np.sqrt(np.einsum('ijklm,ijklm->ijkl',diff,diff)+core*core)
    prod=np.einsum('ikc,jlc->ijkl',dls,dls)
    gij=np.outer(g,g)
    mat=(rho/(8*np.pi))*gij*np.sum(inv*prod,axis=(2,3))
    ring=float(np.sum(mat[:2,:2]));bg=float(np.sum(mat[2:,2:]));interaction=float(2*np.sum(mat[:2,2:]))
    total=float(np.sum(mat))
    return {'E_ring':ring,'E_background':bg,'E_interaction':interaction,'E_total':total,
            'closure_residual':float(abs(total-ring-bg-interaction))}


def input_hash(state,g,nseg,core,T,dt):
    h=hashlib.sha256()
    for a in (state,g):h.update(np.asarray(a,dtype='<f8').tobytes())
    h.update(np.asarray([nseg,core,T,dt],dtype='<f8').tobytes())
    return h.hexdigest()
