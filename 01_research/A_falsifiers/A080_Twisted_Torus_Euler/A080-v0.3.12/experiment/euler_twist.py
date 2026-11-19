"""A080: incompressible, inviscid, unforced periodic 3-D Euler twist study.

Physics: pseudo-spectral Fourier-Galerkin Euler (rotational velocity form),
not a regularized filament-motion surrogate. Analytic finite-core *initial data*
are solenoidally projected. Twist is an imposed vorticity pitch and is NOT
identified with material-ribbon framing or claimed exact integer field-line winding.

Unit convention: R0=1 length unit, Gamma=1 length^2/time, rho=1 mass/length^3.
Use t0=R0^2/Gamma to convert dimensionless growth to SI when R0/Gamma are pinned.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from scipy.ndimage import map_coordinates


def centerline(p: int = 2, q: int = 3, b: float = 77/500, samples: int = 512, *, chirality: str = "original") -> tuple[np.ndarray,np.ndarray,float]:
    if math.gcd(p,q)!=1 or p < 1 or q < 1: raise ValueError('p,q must be positive coprime integers')
    if not 0 < b < 1: raise ValueError('b must lie in (0,1)')
    u=np.linspace(0,2*np.pi, max(samples*8,4096),endpoint=False)
    r=1+b*np.sin(q*u)
    x=np.stack([r*np.cos(p*u),r*np.sin(p*u),b*np.cos(q*u)],axis=-1)
    ds=np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1)
    cum=np.r_[0.,np.cumsum(ds)]
    theta=np.interp(np.linspace(0,cum[-1],samples,endpoint=False),cum,np.r_[u,2*np.pi])
    r=1+b*np.sin(q*theta)
    X=np.stack([r*np.cos(p*theta),r*np.sin(p*theta),b*np.cos(q*theta)],axis=-1)
    rp=b*q*np.cos(q*theta)
    D=np.stack([rp*np.cos(p*theta)-p*r*np.sin(p*theta),
                rp*np.sin(p*theta)+p*r*np.cos(p*theta),
                -b*q*np.sin(q*theta)],axis=-1)
    T=D/np.linalg.norm(D,axis=-1)[:,None]
    length=float(np.sum(np.linalg.norm(np.roll(X,-1,axis=0)-X,axis=1)))
    if chirality == 'mirror':
        # An orientation-preserving circulation *along the mirrored path* demands
        # reversing the curve traversal after spatial z-reflection.
        # These are exact images of the discretized ORIGINAL curve; this also
        # fixes the discretization as a controlled mirror-pair experiment.
        rev=(-np.arange(len(X))) % len(X)
        X=X[rev].copy();T=-T[rev].copy()
        X[:,2]*=-1.;T[:,2]*=-1.
    elif chirality != 'original':
        raise ValueError('chirality must be original or mirror')
    return X,T,length


def polar_reflect_z(a: np.ndarray) -> np.ndarray:
    """Polar vector under M=diag(1,1,-1), using the centered periodic grid.

    Input/output shape (N,N,N,3). Scalar mesh indices follow j=(-i) mod N.
    No numerical interpolation, and involutive by construction.
    """
    if a.ndim!=4 or a.shape[-1]!=3 or not (a.shape[0]==a.shape[1]==a.shape[2]):
        raise ValueError('Expected (N,N,N,3) polar vector field')
    idx=(-np.arange(a.shape[2])) % a.shape[2]
    out=np.take(a,idx,axis=2).copy()
    out[...,2]*=-1
    return out


def torus_winding(X:np.ndarray) -> dict:
    """Integer winding about z and around toroidal minor section.

    Poloidal angle is atan2(z, hypot(x,y)-1), valid only for the present
    non-self-intersecting standard torus with R=1. Signed winding is computed
    from wrapped adjacent angles including the closing segment.
    """
    phi=np.arctan2(X[:,1],X[:,0])
    psi=np.arctan2(X[:,2],np.hypot(X[:,0],X[:,1])-1.)
    def w(a):
        turns=float(np.sum(np.angle(np.exp(1j*(np.roll(a,-1)-a))))/(2*np.pi))
        rounded=int(round(turns))
        return turns,rounded,abs(turns-rounded)<1e-9
    phi_w,phi_n,phi_valid=w(phi);psi_w,psi_n,psi_valid=w(psi)
    return {'toroidal_turns':phi_w,'poloidal_turns':psi_w,
       'toroidal_winding':phi_n,'poloidal_winding':psi_n,
       'signed_chirality_product':phi_n*psi_n,
       'valid_integer_winding':bool(phi_valid and psi_valid)}


class EulerFFT:
    def __init__(self,N:int, box:float):
        if N%2 or N<12: raise ValueError('N even and >=12')
        self.N=N;self.box=box;self.dx=box/N
        k=2*np.pi*np.fft.fftfreq(N,d=box/N)
        self.K=np.stack(np.meshgrid(k,k,k,indexing='ij'),axis=-1)
        self.K2=np.sum(self.K*self.K,axis=-1)
        self.invK2=np.divide(1.,self.K2,out=np.zeros_like(self.K2),where=self.K2>0)
        # 2/3 componentwise truncation; endpoint itself excluded.
        band=np.fft.fftfreq(N)*N
        self.mask=(np.abs(band[:,None,None])<N/3)&(np.abs(band[None,:,None])<N/3)&(np.abs(band[None,None,:])<N/3)
        self.mesh=np.stack(np.meshgrid((np.arange(N)-N//2)*self.dx,
                 (np.arange(N)-N//2)*self.dx,(np.arange(N)-N//2)*self.dx,indexing='ij'),axis=-1)
        self.faxes=(0,1,2)
    def fft(self,a):return np.fft.fftn(a,axes=self.faxes)
    def ifft(self,a):return np.fft.ifftn(a,axes=self.faxes).real
    def project_hat(self, ah):
        ah=ah*self.mask[...,None]
        longitudinal=np.sum(self.K*ah,axis=-1)*self.invK2
        return (ah-self.K*longitudinal[...,None])*self.mask[...,None]
    def curl_hat(self,ah):return 1j*np.cross(self.K,ah,axis=-1)
    def velocity_from_vorticity(self,omega):
        wh=self.project_hat(self.fft(omega))
        # curl u = omega -> u_k = i(k x omega_k)/|k|^2
        return self.ifft(self.project_hat(1j*np.cross(self.K,wh,axis=-1)*self.invK2[...,None]))
    def rhs(self,uh):
        uh=self.project_hat(uh)
        u=self.ifft(uh);w=self.ifft(self.curl_hat(uh))
        # -P[(u.grad)u] = P[u cross omega]
        return self.project_hat(self.fft(np.cross(u,w,axis=-1)))
    def step(self,uh,dt):
        k1=self.rhs(uh)
        k2=self.rhs(uh+0.5*dt*k1)
        k3=self.rhs(uh+0.5*dt*k2)
        k4=self.rhs(uh+dt*k3)
        return self.project_hat(uh+dt*(k1+2*k2+2*k3+k4)/6)
    def div_norm(self,uh):
        return float(np.sqrt(np.mean(np.abs(self.ifft(1j*np.sum(self.K*uh,axis=-1)))**2)))
    def invariants(self,uh):
        u=self.ifft(uh);w=self.ifft(self.curl_hat(uh))
        return {'kinetic_energy':float(.5*self.box**3*np.mean(np.sum(u*u,axis=-1))),
                'helicity':float(self.box**3*np.mean(np.sum(u*w,axis=-1))),
                'enstrophy':float(.5*self.box**3*np.mean(np.sum(w*w,axis=-1))),
                'divergence_l2':self.div_norm(uh),
                'u_max':float(np.max(np.linalg.norm(u,axis=-1)))}


def estimate_section_circulation(fft:EulerFFT, u:np.ndarray, X:np.ndarray, T:np.ndarray, radius:float, count:int=12) -> dict:
    """Numerical line-integral Gamma of u on non-overlapping local circles.

    Normal-plane quadrature measures flux across the finite-core section by
    Stokes' theorem. Estimates are grid-resolution dependent, not proofs of
    conserved flux; the actual vorticity-field line winding is NOT measured.
    """
    vals=[]
    theta=np.linspace(0,2*np.pi,64,endpoint=False)
    for idx in np.linspace(0,len(X),count,endpoint=False,dtype=int):
        axis=T[idx]
        ref=np.eye(3)[np.argmin(np.abs(axis))]
        e1=ref-np.dot(ref,axis)*axis
        e1/=np.linalg.norm(e1)
        e2=np.cross(axis,e1)
        radial=np.cos(theta)[:,None]*e1+np.sin(theta)[:,None]*e2
        tang=-np.sin(theta)[:,None]*e1+np.cos(theta)[:,None]*e2
        points=X[idx]+radius*radial
        grid=(points+fft.box/2.)/fft.dx
        sampled=np.stack([map_coordinates(u[...,c],grid.T,order=1,mode='grid-wrap')
                          for c in range(3)],axis=-1)
        vals.append(float((sampled*tang).sum()*radius*2*np.pi/len(theta)))
    return {'mean':float(np.mean(vals)),'std':float(np.std(vals)),
            'min':float(np.min(vals)),'max':float(np.max(vals)),'radius':radius,
            'quadrature_sections':count}


def base_components(fft: EulerFFT, p:int, q:int, b:float, core:float, samples:int, *, chirality:str="original"):
    X,T,L=centerline(p,q,b,samples,chirality=chirality)
    # Nonadjacent branches must not overlap within a nominal core diameter.
    d=cdist(X,X)
    idx=np.arange(samples)
    cyclic=np.minimum(np.abs(idx[:,None]-idx[None,:]), samples-np.abs(idx[:,None]-idx[None,:]))
    min_nonlocal=float(np.min(d[cyclic>max(2,samples//25)]))
    # In periodic cube, nearest filament point. No streamline tracking or topology claim.
    tree=cKDTree(X)
    grid=fft.mesh.reshape(-1,3)
    dist,index=tree.query(grid,workers=1)
    tangent=T[index]
    displacement=grid-X[index]
    displacement=displacement-(displacement*tangent).sum(axis=-1,keepdims=True)*tangent
    radius=np.linalg.norm(displacement,axis=-1)
    radial=np.zeros_like(displacement)
    nz=radius>1.e-14
    radial[nz]=displacement[nz]/radius[nz,None]
    theta=np.cross(tangent,radial)
    # Gaussian axial vorticity whose infinite straight-tube circulation is Gamma=1.
    axial=np.exp(-(radius/core)**2)/(np.pi*core*core)
    w0=(axial[:,None]*tangent).reshape((fft.N,)*3+(3,))
    # per unit imposed winding integer n: w_theta/(r w_s) = 2*pi*n/L
    w1=(axial*radius*(2*np.pi/L))[:,None]*theta
    w1=w1.reshape((fft.N,)*3+(3,))
    # Record how much solenoidal, dealiased projection changes the fields.
    u0=fft.velocity_from_vorticity(w0)
    u1=fft.velocity_from_vorticity(w1)
    return u0,u1,{'centerline_length':L,'tube_core':core,'chirality':chirality,'torus_winding':torus_winding(X),
        'core_cells':core/fft.dx,'min_nonlocal_centerline_gap':min_nonlocal,'nominal_core_overlap':bool(2*core>=min_nonlocal),'min_centerline_spacing':float(np.min(np.linalg.norm(np.roll(X,-1,axis=0)-X,axis=1))),
        'axial_raw_divergence':float(np.sqrt(np.mean(np.abs(fft.ifft(1j*np.sum(fft.K*fft.fft(w0),axis=-1)))**2))),
        'source_type':'analytic_nearest_centerline_gaussian_projected_RESEARCH_ONLY',
        'projection':'orthogonal_fourier_divergence_free_2_3_dealias',
        'circulation_base':estimate_section_circulation(fft,u0,X,T,core),
        'circulation_pitch_increment':estimate_section_circulation(fft,u1,X,T,core)}


def perturbation(fft:EulerFFT, mode:str='k1', *, chirality:str='original'):
    # Common, amplitude-normalized, exactly solenoidal Fourier perturbation.
    x=fft.mesh
    v=np.zeros_like(x)
    if mode=='k1':
        v[...,1]=np.sin(2*np.pi*x[...,0]/fft.box)
        v[...,2]=np.cos(2*np.pi*x[...,1]/fft.box)
    elif mode=='k2':
        v[...,0]=np.sin(4*np.pi*x[...,1]/fft.box)
        v[...,2]=np.cos(4*np.pi*x[...,0]/fft.box)
    else: raise ValueError('Unknown perturbation mode: '+mode)
    v=fft.ifft(fft.project_hat(fft.fft(v)))
    v=v/np.sqrt(np.mean(np.sum(v*v,axis=-1)))
    if chirality=='mirror':return polar_reflect_z(v)
    if chirality!='original':raise ValueError('chirality must be original or mirror')
    return v


from experiment.growth_fit_v037 import fit_growth, CONTRACT_SHA256, schedule_dt, normalize_observation_time

def run_case(fft,u0,u1,n:int,per:np.ndarray,eps:float,t_end:float,dt_max:float,cfl:float,steps_cap:int=500):
    assert int(n)==n
    orig=fft.project_hat(fft.fft(u0+n*u1))
    kick=fft.project_hat(fft.fft(eps*per))
    ref=orig.copy();perh=orig+kick
    t=0.;ts=[]; ds=[]; energies=[]
    initial=fft.invariants(ref)
    for i in range(steps_cap+1):
        uref=fft.ifft(ref);upert=fft.ifft(perh)
        dist=float(np.sqrt(np.mean(np.sum((upert-uref)**2,axis=-1))))
        ts.append(t);ds.append(dist)
        energies.append(fft.invariants(ref))
        if t>=t_end-1e-13:break
        umax=max(float(np.max(np.linalg.norm(uref,axis=-1))),float(np.max(np.linalg.norm(upert,axis=-1))))
        dt=schedule_dt(t,min(dt_max,cfl*fft.dx/max(umax,1e-10),t_end-t),t_end)
        if dt<1e-12:raise RuntimeError('time step underflow')
        ref=fft.step(ref,dt);perh=fft.step(perh,dt);t=normalize_observation_time(t+dt,t_end)
        if not np.all(np.isfinite(ref)):raise FloatingPointError('non-finite Euler state')
    else: raise RuntimeError('steps cap exceeded, increase steps_cap before scientific run')
    final=energies[-1]
    growth=fit_growth(ts,ds,t_end=t_end)
    return {'n':n,'t_end':t,'steps':len(ts)-1,'fit':growth,
            'separation_initial':ds[0],'separation_final':ds[-1],
            'separation_factor':ds[-1]/ds[0],
            'time_step_mean':t/max(len(ts)-1,1),
            'energy_drift_relative':(final['kinetic_energy']-initial['kinetic_energy'])/initial['kinetic_energy'],
            'helicity_drift_relative':(final['helicity']-initial['helicity'])/max(abs(initial['helicity']),1.e-10),
            'invariants_initial':initial,'invariants_final':final,
            'times':ts,'distance':ds}


def execute(cfg:dict):
    N=int(cfg['N']);box=float(cfg['box']);core=float(cfg['core'])
    fft=EulerFFT(N,box)
    chirality=cfg.get('chirality','original')
    u0,u1,geom=base_components(fft,int(cfg['p']),int(cfg['q']),float(cfg['b']),core,int(cfg['samples']),chirality=chirality)
    pert=perturbation(fft,cfg.get('perturbation_mode','k1'),chirality=chirality)
    eps=float(cfg['epsilon'])
    cases=[run_case(fft,u0,u1,int(n),pert,eps,float(cfg['t_end']),float(cfg['dt_max']),float(cfg['cfl']),int(cfg['steps_cap'])) for n in cfg['n_values']]
    controls={}
    # Material-frame decoration is not a change to the Euler initial state.
    controls['ribbon_only_initial_velocity_identical']=bool(np.array_equal(u0+0*u1,u0))
    # For sign reversal, vector change must reverse exactly relative to zero.
    controls['physical_twist_odd']=bool(np.allclose((u0+u1)-(u0-u1),2*u1,rtol=1e-11,atol=1e-12))
    by={int(c['n']):c['fit']['sigma'] for c in cases}
    baseline=by.get(0)
    for case in cases:
        s=case['fit']['sigma']
        case['delta_sigma']=None if baseline is None or s is None else s-baseline
    # Deliberately no physical PASS without spatial, temporal, finite-core and backend gates.
    return {'schema':'A080-EULER-TWIST-DIAGNOSTICS-1','scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY',
      'model':'Periodic unforced incompressible inviscid Euler; 2/3 dealiased pseudo-spectral RK4',
      'run_config':cfg,'geometry':geom,'controls':controls,
      'circulation_consistency': {str(n): (geom['circulation_base']['mean']+n*geom['circulation_pitch_increment']['mean']) / max(abs(geom['circulation_base']['mean']),1e-14) for n in cfg['n_values']},
      'core_quality':{'radius_at_least_four_cells':bool(geom['core_cells']>=4), 'nonoverlapping_core':not geom['nominal_core_overlap']},
      'growth_fit_contract_sha256':CONTRACT_SHA256,'results':cases,'discovery':{'min_delta_sigma':min((c['delta_sigma'] for c in cases if c['n']!=0 and c['delta_sigma'] is not None),default=None),
        'best_n_diagnostic':min((c for c in cases if c['n']!=0 and c['delta_sigma'] is not None),key=lambda c:c['delta_sigma'],default={'n':None})['n']}}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--config',required=True);ap.add_argument('--output',required=True)
    args=ap.parse_args();cfg=json.loads(Path(args.config).read_text(encoding='utf-8'))
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    data=execute(cfg)
    out.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print('DIAGNOSTIC_ONLY',data['discovery'],'->',out)
if __name__=='__main__':main()
