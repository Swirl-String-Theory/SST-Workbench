"""Gauge-slice linearization of Ruban filament shape dynamics (A075-v0.2.13).

Geometry is a normal graph in the *fixed* reference frame. A 2x2 local
kinematic mass matrix converts the CURRENT-normal velocity into coordinate
rates. Axial rigid drift velocities are chosen to preserve TWO imposed phase
constraints at every shape, not frozen from the base shape. The linearized
matrix is restricted to the orthogonal complement of the axial group slice.

No Euler-3D, free-boundary, or continuum spectral certification is claimed.
Execute eigensolver ONLY after the independent model/mesh/shape gates PASS.
"""
from __future__ import annotations
import numpy as np
from scipy.linalg import null_space
from scipy.sparse.linalg import LinearOperator, eigs
from .core import derivative, DELTA
from .free_gauge_nk import GaugeSlice, axial_spin
from .independent_quadrature import field_periodic, field_gauss


def gauge_flow(gauge:GaugeSlice, z, velocity_function=None, *, delta=DELTA):
    n=gauge.n
    z=np.asarray(z,dtype=float).reshape(2*n)
    state=np.r_[z,0.,0.]
    x=gauge.coordinates(state)
    d=derivative(x)
    speed=np.linalg.norm(d,axis=1)
    if np.min(speed)<1e-7:raise ValueError('Degenerate curve')
    t=d/speed[:,None]
    e=np.stack((gauge.normal1,gauge.normal2),axis=2) # (N,3,2)
    # P_cur = I - t t^T; E_ref.T P_cur E_ref must be invertible
    et=np.einsum('ni,nia->na',t,e)
    M=np.eye(2)[None,:,:]-et[:,:,None]*et[:,None,:]
    if np.min(np.linalg.eigvalsh(M))<.15:raise ValueError('Normal graph chart singular')
    if velocity_function is None:
        v=field_periodic(x,delta=delta)
    else:
        v=velocity_function(x)
    if not np.isfinite(v).all():raise ValueError('Invalid field')
    vectors=np.stack((v,np.broadcast_to([0.,0.,1.],x.shape),axial_spin(x)),axis=2)
    target=np.einsum('nia,nij->naj',e,vectors)
    pt=np.einsum('ni,nij->nj',t,vectors)
    b=target-et[:,:,None]*pt[:,None,:]
    rates=np.linalg.solve(M,b).transpose(0,2,1) if False else np.linalg.solve(M,b)
    raw=rates[:,:,0].reshape(-1)
    C=np.column_stack((rates[:,:,1].reshape(-1),rates[:,:,2].reshape(-1)))
    Q=gauge.phase_orthobasis
    gram=Q.T@C
    if np.linalg.cond(gram)>1e8:raise ValueError('Symmetry velocity gauge singular')
    speeds=np.linalg.solve(gram,Q.T@raw)
    flow=raw-C@speeds
    return flow, {'U':float(speeds[0]),'Omega':float(speeds[1]),
                  'phase_flow_norm':float(np.linalg.norm(Q.T@flow)),
                  'field_shape_norm':float(np.linalg.norm(flow)/np.sqrt(n)),
                  'local_chart_min_eigen':float(np.min(np.linalg.eigvalsh(M)))}


def linearize(gauge:GaugeSlice, z, *, field='trapezoid', delta=DELTA, h=1e-5,
              full_dense_max_n=96, leading_k=12, allow_partial=True, velocity_function=None):
    """Build gauge-correct Jacobian in 2N-2 axial symmetry-reduced coordinates.

    All eigendata is still conditional on a numerical qualified equilibrium.
    Returns full dense spectrum only if N <= limit; otherwise a few ARPACK
    modes (never mislabeled 'complete spectrum').
    """
    n=gauge.n
    if not 1e-8<h<1e-2:raise ValueError('Invalid linearization step')
    if velocity_function is not None:
        f=velocity_function  # Test-injected synthetic velocity ONLY (not exposed by run CLI)
    elif field=='trapezoid': f=lambda x:field_periodic(x,delta=delta)
    elif field=='gauss4': f=lambda x:field_gauss(x,delta=delta,order=4)
    else:raise ValueError('Unknown linearization field')
    z=np.asarray(z).reshape(2*n)
    Qnull=null_space(gauge.phase_orthobasis.T)
    flow0,meta=gauge_flow(gauge,z,f,delta=delta)
    if np.linalg.norm(flow0)/np.sqrt(n)>1e-7:
        raise RuntimeError('Spectrum prohibited: gauge-correct relative equilibrium residual too large')
    m=Qnull.shape[1]
    def mv(v):
        direc=Qnull@v
        hloc=h*(1+np.linalg.norm(z)/np.sqrt(n))/max(np.linalg.norm(direc),1e-15)
        fp,_=gauge_flow(gauge,z+hloc*direc,f,delta=delta)
        fm,_=gauge_flow(gauge,z-hloc*direc,f,delta=delta)
        return Qnull.T@((fp-fm)/(2*hloc))
    if n<=full_dense_max_n:
        mat=np.column_stack([mv(np.eye(m)[:,j]) for j in range(m)])
        ev=np.linalg.eigvals(mat)
        return {'spectrum_kind':'FULL_GAUGE_REDUCED_FINITE_N','matrix':mat,'eigenvalues':ev,
                'dof':m,'max_real':float(max(ev.real)),'base_flow':meta,'step':h,'gauge_reduced_dof':m}
    if not allow_partial:raise RuntimeError('Full dense spectrum above resource cap refused')
    k=min(leading_k,m-2)
    op=LinearOperator((m,m),matvec=mv,dtype=float)
    ev=eigs(op,k=k,which='LR',return_eigenvectors=False,tol=1e-6,maxiter=600)
    return {'spectrum_kind':'PARTIAL_GAUGE_REDUCED_FINITE_N','matrix':None,'eigenvalues':ev,
            'dof':m,'n_eigenvalues':len(ev),'max_real':float(max(ev.real)),'base_flow':meta,'step':h,'gauge_reduced_dof':m}
