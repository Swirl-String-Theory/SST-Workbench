"""A084 v0.1.3: matrix-free G3/G4 research diagnostics, NEVER physical certification.

G3: periodic grid-shift correlation and translation-relative Euler residual for a
single fully coupled nonlinear trajectory. Does NOT assert a material vortex-tube
or rotational relative equilibrium in a periodic cube.

G4: exact tangent-linear Euler Jacobian action, with optional COMOVING translation
term, sampled by matrix-free ARPACK. An instantaneous frozen-base Ritz pair is NOT
an Euler eigenmode unless G3 has independently established a valid steady base.
Use independent Floquet over a verified periodic orbit for time-dependent bases.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import numpy as np

SCHEMA='A084-G3G4-DIAGNOSTIC-1'

from .cpu import EulerCPU

class LeanEulerCPU(EulerCPU):
    """Same pseudo-spectral solver with 1D-broadcast wave vectors.

    Saves persistent k-array memory (~3*8*N**3 bytes at large N). Physics,
    pressure projection and FFT dealiasing are verified against EulerCPU.
    """
    def __init__(self,n,l):
        self.N=n;self.L=l;self.h=l/n
        kv=2*np.pi*np.fft.fftfreq(n,d=self.h)
        self.k=(kv[:,None,None],kv[None,:,None],kv[None,None,:])
        self.k2=sum(k*k for k in self.k)
        self.den=np.where(self.k2==0,1.,self.k2)
        mask1=(np.abs(np.fft.fftfreq(n)*n)<n/3)
        self.mask=mask1[:,None,None]&mask1[None,:,None]&mask1[None,None,:]

def memory_plan(n:int, storage_samples:int=100, arpack_vectors:int=12,
                cap_gib:float=8.0, gpu_cap_gib:float=10.0):
    """Conservative allocation estimates, NOT a measured peak or GPU qualification."""
    if n<8 or not isinstance(n,int) or cap_gib<=0 or gpu_cap_gib<=0:
        raise ValueError('Invalid memory planning parameters')
    vox=n**3; real_field=3*vox*8
    # Prior strategy stores full velocity snapshots at every sample. This implementation
    # stores only online scalar diagnostics, initial state and the evolving state.
    naive_archive=real_field*storage_samples
    # Upper-bound headroom for 2 full fields, 6 RK stages, 9 FFT/vector temporaries,
    # 3D k2, mask, and ARPACK basis; intentionally larger than minimum live bytes.
    euler_headroom=(22*real_field)+(arpack_vectors*real_field)+(9*vox)
    # Unmodified A080 worker estimate from v0.1.2, including transient margin.
    native_dd32=25*3*vox*16*1.35
    # Broadcast k stores 1d arrays instead of 3 full N^3 grids.
    k_saved=3*vox*8-3*n*8
    return {
        'N':n,'storage_samples':storage_samples,'arpack_vectors':arpack_vectors,
        'one_full_fp64_vector_bytes':real_field,
        'naive_full_snapshot_store_gib':naive_archive/2**30,
        'v013_snapshot_store_gib':0.0,
        'k_vector_persistent_saved_mib':k_saved/2**20,
        'cpu_peak_upper_estimate_gib':euler_headroom/2**30,
        'cpu_memory_screen':'PASS_ESTIMATE_ONLY' if euler_headroom<=cap_gib*2**30 else 'BLOCKED_ESTIMATED_RAM',
        'legacy_native_gpu_estimate_gib':native_dd32/2**30,
        'legacy_native_gpu_screen':'PASS_ESTIMATE_ONLY' if native_dd32<=gpu_cap_gib*2**30 else 'BLOCKED_ESTIMATED_VRAM',
        'gpu_kernel_changed':False,
        'qualifying_gpu_eigenmode_path':'NOT_IMPLEMENTED',
        'qualification_note':'No full-field GPU parity, finite-core convergence or eigenspectrum certified.'
    }

def translation_relative_residual(s,u):
    """Periodic-domain translation is an exact spatial symmetry of Euler."""
    z=s.fit_translation_residual(u)
    return {'velocity':z['translation_speed'], 'residual':z['relative_residual'],
            'frame':'continuous translation only',
            'note':'Box rotation is not a continuous symmetry of periodic cube.'}

class ReturnMonitor:
    """Periodicity screening from spatial correlations without 3D snapshot history.

    Exact up to a discrete-grid translation; does not interpolate sub-grid phases.
    Keeps the initial three-component spectral field and one scratch spectrum.
    A low return residual at short time is not evidence for a periodic orbit.
    """
    def __init__(self,s,u0):
        self.s=s;self.initial_hat=s.F(u0)
        self.norm0=float(np.sum(u0*u0));self.n=0
    def compare(self,u,t):
        uh=self.s.F(u)
        correlation=np.fft.ifftn(np.sum(np.conj(self.initial_hat)*uh,axis=0)).real
        peakidx=np.unravel_index(np.argmax(correlation),correlation.shape)
        maxdot=float(correlation[peakidx]);norm=float(np.sum(u*u))
        err2=max(self.norm0+norm-2*maxdot,0.0)
        # Symmetric normalization -> residual~0 for identical fields.
        residual=math.sqrt(err2/max(self.norm0+norm,1e-300))
        shifts=[(i if i<=self.s.N//2 else i-self.s.N)*self.s.h for i in peakidx]
        self.n+=1
        return {'time':float(t),'grid_shift_xyz':shifts,
                'grid_shift_relative_residual':float(residual),
                'corr_dot':maxdot,'spatial_grid_translation_only':True,
                'subgrid_alignment_error':'NOT_QUANTIFIED',
                'material_orbit_certified':False}

def action(s,base,v,frame_translation=(0.,0.,0.)):
    """Exact linearization for fixed base; translation is removed in comoving frame.
    This is a matrix-free Jacobian-vector product, not a finite-difference Jacobian.
    """
    v=s.project(v)
    jv=s.linear_rhs(base,v)
    for axis,c in enumerate(frame_translation):
        if c:jv=jv+c*s.gradient(v,axis)
    return s.project(jv)

def galilean_residual(s,u,velocity,seed):
    """Check the Galilean frame correction against a constant-velocity offset."""
    uniform=np.asarray(velocity,float)[:,None,None,None]
    j_with_uniform=s.linear_rhs(u+uniform,seed)
    j_without=s.linear_rhs(u,seed)
    predicted=-sum(velocity[i]*s.gradient(seed,i) for i in range(3))
    return float(np.linalg.norm(j_with_uniform-j_without-predicted)/max(np.linalg.norm(predicted),1e-30))

def tangent_consistency(s,base,mode,epsilon=1e-5):
    """Independent central finite-difference crosscheck of tangent Jacobian."""
    if not (epsilon>0 and np.isfinite(epsilon)):raise ValueError('epsilon')
    mode=s.project(mode)
    ref=s.linear_rhs(base,mode)
    fd=(s.rhs(base+epsilon*mode)-s.rhs(base-epsilon*mode))/(2*epsilon)
    return float(np.linalg.norm(ref-fd)/max(np.linalg.norm(ref),1e-30))

def ritz_diagnostic(s,base,frame_translation,nev=2,ncv=10,maxiter=60,
                    cpu_memory_cap_gib=4.0,seed=20261112):
    """Exploratory matrix-free Ritz spectrum of a FROZEN base (never G4=PASS).

    Internal pressure projection and dealiasing are inherited from EulerCPU.
    ARPACK uses only matrix-vector products; no dense (3*N^3)^2 matrix.
    Results must be regarded as nonphysical until G3 and convergence gates close.
    """
    from scipy.sparse.linalg import LinearOperator,eigs,ArpackNoConvergence
    if not (1<=nev<=6 and 2*nev+2<=ncv<=24):raise ValueError('Krylov dimension')
    plan=memory_plan(s.N,arpack_vectors=ncv+4,cap_gib=cpu_memory_cap_gib)
    if plan['cpu_memory_screen']!='PASS_ESTIMATE_ONLY':
        return {'status':'BLOCKED_ESTIMATED_RAM','plan':plan}
    dims=3*s.N**3
    def apply(x):return action(s,base,np.asarray(x).reshape(base.shape),frame_translation).ravel()
    op=LinearOperator((dims,dims),matvec=apply,dtype=np.float64)
    try:
        vals,vecs=eigs(op,k=nev,ncv=ncv,maxiter=maxiter,which='LI',tol=1e-7,
                       v0=np.random.default_rng(seed).standard_normal(dims))
        status='RITZ_DIAGNOSTIC_ONLY'
    except ArpackNoConvergence as err:
        vals=err.eigenvalues;vecs=err.eigenvectors
        status='ARPACK_NOT_CONVERGED'
    rows=[]
    if vals is not None and vecs is not None:
        for i,val in enumerate(vals):
            v=vecs[:,i]
            residual=np.linalg.norm(op.matvec(v.real)+1j*op.matvec(v.imag)-val*v)/max(np.linalg.norm(v),1e-30)
            rows.append({'real_growth_rate':float(val.real),'angular_frequency_rad_per_solver_time':float(val.imag),
                         'residual_2norm':float(residual)})
    return {'status':status,'eigenvalue_samples':rows,'N':s.N,'ncv':ncv,
            'matrix_free':True,'uses_frozen_base':True,'material_mode_certified':False,
            'g3_not_automatically_passed':True,'gpu_execution':False,
            'note':'Instantaneous Ritz samples are NOT Floquet exponents or certified clock modes.'}


def rk4_base_step(s,u,dt):
    """Single nonlinear Euler trajectory, NOT a paired/tangent lane.
    Four pseudo-spectral evaluations; no duplicate base/perturbation RK stages.
    """
    k1=s.rhs(u)
    k2=s.rhs(u+0.5*dt*k1)
    k3=s.rhs(u+0.5*dt*k2)
    k4=s.rhs(u+dt*k3)
    return s.project(u+(dt/6.0)*(k1+2*k2+2*k3+k4))
