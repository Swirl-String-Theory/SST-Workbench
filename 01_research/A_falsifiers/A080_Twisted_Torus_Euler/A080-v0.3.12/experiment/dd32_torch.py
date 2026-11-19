"""Research DD32 (double-single binary32x2) spectral operators on PyTorch tensors.

The 1D/3D FFT is explicitly a radix-2 complex double-single butterfly FFT.
It DOES NOT call torch.fft and DOES NOT masquerade as native SYCL framework worker.
All tensor arithmetic is binary32; on Intel XPU it runs on device.  This is a
numerical research implementation; native framework DD32 provenance is distinct.

The Python float64 reference is used only for generation of high/low constants
and CPU-side initial fields, never to evolve the device state.
"""
from __future__ import annotations
import math
import numpy as np

class DS:
    __slots__=('h','l')
    def __init__(self,h,l):self.h=h;self.l=l
    @staticmethod
    def make(x,torch,device):
        if isinstance(x,DS):return x
        if isinstance(x,torch.Tensor):
            if x.dtype==torch.float32:
                return DS(x,torch.zeros_like(x))
            if x.dtype==torch.float64:
                # Split on CPU, NEVER execute floating-point binary64 on Intel Arc.
                xcpu=x.detach().to('cpu').numpy()
                hi=np.asarray(xcpu,dtype=np.float32)
                lo=np.asarray(xcpu-hi.astype(np.float64),dtype=np.float32)
                return DS(torch.as_tensor(hi,device=device,dtype=torch.float32),
                          torch.as_tensor(lo,device=device,dtype=torch.float32))
            raise TypeError('Expected real float32/float64 array')
        if isinstance(x,(float,int)):
            h=torch.tensor(float(x),device=device,dtype=torch.float32)
            l=torch.tensor(float(x)-float(np.float32(x)),device=device,dtype=torch.float32)
            return DS(h,l)
        return DS.make(torch.as_tensor(x,dtype=torch.float64,device='cpu'),torch,device)
    def __neg__(self):return DS(-self.h,-self.l)
    @staticmethod
    def _sum(a,b):
        s=a+b;bb=s-a;e=(a-(s-bb))+(b-bb)
        return s,e
    @staticmethod
    def _fast(a,b):
        s=a+b;return s,b-(s-a)
    @staticmethod
    def _product(a,b):
        # Dekker splitting, all operations float32 and no assumed FMA support.
        p=a*b;ca=a*4097.;cb=b*4097.
        ah=ca-(ca-a);al=a-ah;bh=cb-(cb-b);bl=b-bh
        e=((ah*bh-p)+ah*bl+al*bh)+al*bl
        return p,e
    def __add__(self,other):
        if not isinstance(other,DS):other=as_ds(other,self)
        s,e=self._sum(self.h,other.h)
        h,l=self._fast(s,e+self.l+other.l)
        return DS(h,l)
    __radd__=__add__
    def __sub__(self,other):return self+(-as_ds(other,self))
    def __rsub__(self,other):return as_ds(other,self)+(-self)
    def __mul__(self,other):
        other=as_ds(other,self)
        p,e=self._product(self.h,other.h)
        e=e+self.h*other.l+self.l*other.h+self.l*other.l
        h,l=self._fast(p,e)
        return DS(h,l)
    __rmul__=__mul__
    def __truediv__(self,other):
        other=as_ds(other,self)
        import torch
        q=DS(self.h/other.h,torch.zeros_like(self.h))
        for _ in range(2):
            r=self-other*q
            q=q+DS(r.h/other.h,torch.zeros_like(r.h))
        return q
    def sqrt(self):
        import torch
        x=DS(torch.sqrt(torch.clamp(self.h,min=0.)),torch.zeros_like(self.h))
        two=DS.make(2.,torch,self.h.device)
        for _ in range(2):
            r=self-x*x;x=x+r/(two*x)
        return x
    def __getitem__(self,key):return DS(self.h[key],self.l[key])
    def permute(self,*axes):return DS(self.h.permute(*axes),self.l.permute(*axes))
    def reshape(self,*shape):return DS(self.h.reshape(*shape),self.l.reshape(*shape))
    def movedim(self,src,dst):return DS(self.h.movedim(src,dst),self.l.movedim(src,dst))
    def contiguous(self):return DS(self.h.contiguous(),self.l.contiguous())
    def item_double(self):return float(self.h.item())+float(self.l.item())


def as_ds(x,like):
    if isinstance(x,DS):return x
    import torch
    return DS.make(x,torch,like.h.device)

class CDS:
    __slots__=('r','i')
    def __init__(self,r,i):self.r=r;self.i=i
    @staticmethod
    def real(x):
        import torch
        return CDS(x,DS(torch.zeros_like(x.h),torch.zeros_like(x.l)))
    def __getitem__(self,k):return CDS(self.r[k],self.i[k])
    def reshape(self,*shape):return CDS(self.r.reshape(*shape),self.i.reshape(*shape))
    def movedim(self,src,dst):return CDS(self.r.movedim(src,dst),self.i.movedim(src,dst))
    def contiguous(self):return CDS(self.r.contiguous(),self.i.contiguous())
    def __add__(self,b):return CDS(self.r+b.r,self.i+b.i)
    def __sub__(self,b):return CDS(self.r-b.r,self.i-b.i)
    def __mul__(self,b):
        if isinstance(b,DS) or isinstance(b,(int,float)):
            return CDS(self.r*b,self.i*b)
        return CDS(self.r*b.r-self.i*b.i,self.r*b.i+self.i*b.r)
    __rmul__=__mul__
    def conjugate(self):return CDS(self.r,-self.i)
    def i_times(self):return CDS(-self.i,self.r)
    def magnitude_squared(self):return self.r*self.r+self.i*self.i


def concat(a,b,torch,dim=-1):
    def cat(x,y):return torch.cat((x,y),dim=dim)
    return CDS(DS(cat(a.r.h,b.r.h),cat(a.r.l,b.r.l)),
               DS(cat(a.i.h,b.i.h),cat(a.i.l,b.i.l)))


class DD32FFT:
    def __init__(self,torch,device):
        self.t=torch;self.device=device;self._rev={};self._tw={}
    def _bitrev(self,n):
        if n not in self._rev:
            bits=n.bit_length()-1
            ix=[int(f'{j:0{bits}b}'[::-1],2) for j in range(n)]
            self._rev[n]=self.t.tensor(ix,device=self.device,dtype=self.t.long)
        return self._rev[n]
    def _twiddle(self,m,inverse):
        key=(m,inverse)
        if key not in self._tw:
            t=np.arange(m//2,dtype=np.float64)
            angle=(2 if inverse else -2)*math.pi*t/m
            def split(x):
                hi=x.astype(np.float32).copy();lo=(x-hi.astype(np.float64)).astype(np.float32)
                return DS(self.t.from_numpy(hi).to(self.device),self.t.from_numpy(lo).to(self.device))
            self._tw[key]=CDS(split(np.cos(angle)),split(np.sin(angle)))
        return self._tw[key]
    def transform_axis(self,a,axis=-1,inverse=False):
        t=self.t;a=a.movedim(axis,-1).contiguous();shape=a.r.h.shape;n=shape[-1]
        if n<2 or n&(n-1):raise ValueError('radix2 FFT n power of two')
        rev=self._bitrev(n)
        a=CDS(DS(a.r.h.index_select(-1,rev),a.r.l.index_select(-1,rev)),
              DS(a.i.h.index_select(-1,rev),a.i.l.index_select(-1,rev)))
        for m in [2**i for i in range(1,n.bit_length())]:
            b=a.reshape(*shape[:-1],n//m,m)
            left=b[...,:m//2];right=b[...,m//2:]
            w=self._twiddle(m,inverse)
            y=right*w
            a=concat(left+y,left-y,t).reshape(*shape)
        if inverse:a=a*(1./n)
        return a.movedim(-1,axis)
    def fftn(self,a,inverse=False):
        for ax in (-1,-2,-3):a=self.transform_axis(a,ax,inverse=inverse)
        return a


class DD32Euler:
    """Full DD32 complex FFT/project/curl/RK4; host only for diagnostics & initial data."""
    def __init__(self,N,box,torch,device):
        if N<8 or N&(N-1):raise ValueError('N >= 8, radix 2')
        self.t=torch;self.device=device;self.N=N;self.Q=N**3;self.box=box;self.dx=box/N
        self.fft_op=DD32FFT(torch,device)
        freq=np.fft.fftfreq(N,d=box/N)*2*math.pi
        ix=np.fft.fftfreq(N)*N
        kk=np.meshgrid(freq,freq,freq,indexing='ij')
        self.K=[DS.make(torch.from_numpy(np.asarray(x,dtype=np.float64)),torch,device) for x in kk]
        sq=kk[0]**2+kk[1]**2+kk[2]**2
        inverse=np.divide(1.,sq,out=np.zeros_like(sq),where=sq>0)
        self.invK2=DS.make(torch.from_numpy(inverse),torch,device)
        mask=np.abs(ix)<N/3.
        self.mask=torch.from_numpy((mask[:,None,None]&mask[None,:,None]&mask[None,None,:]).copy()).to(device)
    def fft(self,a):return self.fft_op.fftn(a)
    def ifft(self,a):return self.fft_op.fftn(a,inverse=True).r
    def proj(self,u):
        k=self.K
        s=k[0]*u[0].r+k[1]*u[1].r+k[2]*u[2].r
        q=k[0]*u[0].i+k[1]*u[1].i+k[2]*u[2].i
        longi=CDS(s*self.invK2,q*self.invK2)
        return [mask_cds(u[j]-longi*k[j],self.mask) for j in range(3)]
    def curl(self,u):
        k=self.K
        return [(u[2]*k[1]-u[1]*k[2]).i_times(),
                (u[0]*k[2]-u[2]*k[0]).i_times(),
                (u[1]*k[0]-u[0]*k[1]).i_times()]
    def cross(self,a,b):
        return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
    def rhs(self,u):
        u=self.proj(u);w=self.curl(u)
        ur=[self.ifft(z) for z in u]
        wr=[self.ifft(z) for z in w]
        nonlinear=[CDS.real(x) for x in self.cross(ur,wr)]
        return self.proj([self.fft(z) for z in nonlinear])
    def step(self,u,dt):
        k1=self.rhs(u)
        k2=self.rhs([u[i]+k1[i]*(0.5*dt) for i in range(3)])
        k3=self.rhs([u[i]+k2[i]*(0.5*dt) for i in range(3)])
        k4=self.rhs([u[i]+k3[i]*dt for i in range(3)])
        return self.proj([u[i]+(k1[i]+k2[i]*2+k3[i]*2+k4[i])*(dt/6.) for i in range(3)])
    def real_to_fourier(self,real_fields):
        return self.proj([self.fft(CDS.real(x)) for x in real_fields])
    def stats(self,u,need_max=False):
        # DD32 pairwise reduction is used for the field separation; this scalar
        # diagnostic is evaluated from hi+lo and never used as FP64 evidence.
        def reduce_ds(values):
            return sum(float(z.h.sum().item())+float(z.l.sum().item()) for z in values)
        energy=reduce_ds([z.magnitude_squared() for z in u])
        E=0.5*self.box**3*energy/(self.Q*self.Q)
        vort=self.curl(u)
        helicity=reduce_ds([(u[j].conjugate()*vort[j]).r for j in range(3)])*self.box**3/(self.Q*self.Q)
        div=self.K[0]*u[0].r+self.K[1]*u[1].r+self.K[2]*u[2].r
        div_i=self.K[0]*u[0].i+self.K[1]*u[1].i+self.K[2]*u[2].i
        divergence=math.sqrt(max(reduce_ds([div*div,div_i*div_i]),0.))/self.Q
        umax=None
        if need_max:
            vv=[self.ifft(z) for z in u]
            umax=float(self.t.sqrt(sum((x.h+x.l)**2 for x in vv)).amax().item())
        return {'kinetic_energy':E,'helicity':helicity,'divergence_l2':divergence,'u_max':umax}
    def dist(self,a,b):
        # Use two separate device reductions; never round low part into hi on FP32.
        mag=[(a[j]-b[j]).magnitude_squared() for j in range(3)]
        val=sum(float(v.h.sum().item())+float(v.l.sum().item()) for v in mag)
        return math.sqrt(max(val,0.))/self.Q


def mask_cds(a,mask):
    return CDS(DS(a.r.h*mask,a.r.l*mask),DS(a.i.h*mask,a.i.l*mask))
