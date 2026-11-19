"""Independent FP64 pseudo-spectral incompressible 3-D Euler reference.

Unforced, inviscid, periodic, 2/3-dealiased Galerkin projection and RK4.
Finite-core tubes are initial conditions, not a claim of material knot stability.
Based on the public mathematical method; independent adapter implementation.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates

class Euler:
    def __init__(self, N, box):
        if N < 16 or N % 2: raise ValueError('even N>=16 required')
        self.N, self.box, self.dx = N, float(box), float(box)/N
        self.xyz=(np.arange(N)-N//2)*self.dx
        self.mesh=np.stack(np.meshgrid(self.xyz,self.xyz,self.xyz,indexing='ij'),axis=-1)
        k=2*np.pi*np.fft.fftfreq(N,d=self.dx)
        self.K=np.stack(np.meshgrid(k,k,k,indexing='ij'),axis=-1)
        k2=(self.K*self.K).sum(axis=-1)
        self.invK2=np.divide(1.,k2,out=np.zeros_like(k2),where=k2>0)
        f=np.fft.fftfreq(N)*N
        self.mask=((np.abs(f[:,None,None])<N/3)&(np.abs(f[None,:,None])<N/3)&(np.abs(f[None,None,:])<N/3))
    def fft(self,u):return np.fft.fftn(u,axes=(0,1,2))
    def ifft(self,uh):return np.fft.ifftn(uh,axes=(0,1,2)).real
    def project(self,uh):
        h=uh*self.mask[...,None]
        parallel=(self.K*h).sum(axis=-1)*self.invK2
        return (h-self.K*parallel[...,None])*self.mask[...,None]
    def curl(self,uh):return 1j*np.cross(self.K,uh,axis=-1)
    def from_vorticity(self,w):
        wh=self.project(self.fft(w))
        return self.ifft(self.project(1j*np.cross(self.K,wh,axis=-1)*self.invK2[...,None]))
    def rhs(self,uh):
        uh=self.project(uh)
        u=self.ifft(uh);w=self.ifft(self.curl(uh))
        return self.project(self.fft(np.cross(u,w,axis=-1)))
    def interp(self,uh,pts):
        u=self.ifft(uh)
        g=(np.asarray(pts,dtype=float)+self.box/2)/self.dx
        return np.stack([map_coordinates(u[...,i],g.T,order=1,mode='grid-wrap',prefilter=False) for i in range(3)],axis=-1)
    def diag(self,uh):
        u=self.ifft(uh);w=self.ifft(self.curl(uh))
        L3=self.box**3
        return {'energy':float(.5*L3*np.mean((u*u).sum(axis=-1))),
                'helicity':float(L3*np.mean((u*w).sum(axis=-1))),
                'div_l2':float(np.sqrt(np.mean(self.ifft(1j*(self.K*uh).sum(axis=-1))**2))),
                'u_max':float(np.max(np.linalg.norm(u,axis=-1)))}
    def flux(self,uh):
        """Instantaneous Eulerian axial flux through z=0 (not transmitted material mass)."""
        w=self.ifft(uh)[:,:,self.N//2,2]
        return {'positive':float(np.maximum(w,0.).sum()*self.dx**2),
                'negative':float(np.maximum(-w,0.).sum()*self.dx**2),
                'signed':float(w.sum()*self.dx**2)}

def local_rk4(e,uh,x,dt):
    k1=e.rhs(uh);v1=e.interp(uh,x)
    h2=e.project(uh+.5*dt*k1);k2=e.rhs(h2);v2=e.interp(h2,x+.5*dt*v1)
    h3=e.project(uh+.5*dt*k2);k3=e.rhs(h3);v3=e.interp(h3,x+.5*dt*v2)
    h4=e.project(uh+dt*k3);k4=e.rhs(h4);v4=e.interp(h4,x+dt*v3)
    return e.project(uh+dt*(k1+2*k2+2*k3+k4)/6),x+dt*(v1+2*v2+2*v3+v4)/6

def circle(radius,z,samples=192):
    q=np.linspace(0,2*np.pi,samples,endpoint=False)
    return np.column_stack([radius*np.cos(q),radius*np.sin(q),np.full_like(q,z)])

def analytic_trefoil(radius,z,samples=384,minor=.154,phase=0.):
    t=np.linspace(0,2*np.pi,samples,endpoint=False)+phase
    # (p,q)=(2,-3) chirality explicitly retained from A080 source.
    return np.column_stack([(radius+minor*np.sin(3*t))*np.cos(2*t),
                           (radius+minor*np.sin(3*t))*np.sin(2*t),
                           z+minor*np.cos(3*t)])

def load_xyz(path,scale=1.,z=0.,phase=0.):
    x=np.loadtxt(path,delimiter=',' if str(path).lower().endswith('.csv') else None)
    if x.ndim!=2 or x.shape[1]!=3 or len(x)<24:raise ValueError('Ruban seed must be Nx3 XYZ coordinates')
    if not np.all(np.isfinite(x)):raise ValueError('seed contains non-finite coords')
    if np.linalg.norm(x[0]-x[-1])<1.e-10: x=x[:-1]
    x=x-x.mean(axis=0)
    scale0=max(np.sqrt(x[:,0]**2+x[:,1]**2))
    if scale0<=0:raise ValueError('bad seed scale')
    xy=x[:,:2]/scale0*scale
    c,s=np.cos(phase),np.sin(phase)
    out=np.column_stack([c*xy[:,0]-s*xy[:,1],s*xy[:,0]+c*xy[:,1],x[:,2]/scale0*scale+z])
    return out

def tube_omega(e,X,gamma,core,twist):
    """Deposit regularized tubular vorticity with physical azimuthal pitch term.
    Endpoint proximity is a nearest-sampled-point approximation, with grid study required.
    """
    n=len(X);d=np.roll(X,-1,axis=0)-np.roll(X,1,axis=0)
    d=d/np.linalg.norm(d,axis=1)[:,None]
    length=float(np.linalg.norm(np.roll(X,-1,axis=0)-X,axis=1).sum())
    dist,idx=cKDTree(X).query(e.mesh.reshape(-1,3),workers=1)
    tg=d[idx]; q=e.mesh.reshape(-1,3)-X[idx]
    q=q-(q*tg).sum(axis=1,keepdims=True)*tg
    r=np.linalg.norm(q,axis=1);er=np.divide(q,r[:,None],out=np.zeros_like(q),where=r[:,None]>1.e-14)
    az=np.cross(tg,er)
    axial=gamma*np.exp(-(r/core)**2)/(np.pi*core*core)
    w=axial[:,None]*(tg+twist*(2*np.pi/length)*r[:,None]*az)
    return w.reshape((e.N,)*3+(3,)),{'length':length,'min_sample_spacing':float(np.min(np.linalg.norm(np.roll(X,-1,axis=0)-X,axis=1)))}

def reflection(u):
    """Polar push-forward: u_C(Mx)=M u_A(x), M=diag(1,1,-1)."""
    ind=(-np.arange(u.shape[2]))%u.shape[2]
    v=np.take(u,ind,axis=2).copy();v[...,2]*=-1
    return v

def mirror_points(x):
    y=np.array(x,copy=True);y[:,2]*=-1;return y

def seed_fields(e,family,case,core,twist,seed=None):
    if family.startswith('unknot'):
        body=circle(1.00,0.00)
        pos=-.72 if case!='B' else .72
        probe=circle(.78,pos)
    else:
        pos=-.92 if case!='B' else .92
        if seed:
            body=load_xyz(seed,scale=1.,z=0.,phase=0.)
            probe=load_xyz(seed,scale=.83,z=pos,phase=.35)
        else:
            body=analytic_trefoil(1.,0.,phase=0.)
            probe=analytic_trefoil(.83,pos,phase=.35)
    # A: co-circulating encounter; B: opposite probe circulation, same background.
    # This is an *active* reversal of the incident tube, NOT a passive valve port swap.
    probe_gamma=1.0 if case!='B' else -1.0
    wb,pb=tube_omega(e,body,1.,core,twist)
    wp,pp=tube_omega(e,probe,probe_gamma,core,twist)
    uh=e.project(e.fft(e.from_vorticity(wb+wp)))
    return uh,probe,{'body':pb,'probe':pp,'probe_circulation':probe_gamma,
                     'body_circulation':1.,'z_probe':pos,
                     'seed_authority':'EXTERNAL_XYZ_UNVERIFIED_TOPOLOGY' if seed else 'ANALYTIC_TEMPLATE'}
