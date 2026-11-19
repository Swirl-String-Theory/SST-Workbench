"""A081-v0.3.0 finite-width *material* incompressible Euler prototype.

CPU: A075-v0.2.9 SciPy/NumPy Fourier-Galerkin solver, unmodified.
GPU: independent PyTorch XPU/CUDA Fourier-Galerkin RHS + RK4.
Both evolve 3D velocity/vorticity, not prescribed passive velocity fields.
Material loops and Cauchy-stretch probes are diagnostics, NOT certified vortex tubes.
All quantities are dimensionless model units; the periodic box is not free space.
"""
from __future__ import annotations
import hashlib, json, math, sys
from pathlib import Path
import numpy as np

B_MINOR=0.154
GAMMA=2*math.pi
DEALIAS_FRACTION=2/3


def resolution(n:int, box:float, sigma:float):
    if n<16 or n%2 or box<=0 or not 0<sigma<B_MINOR:
        raise ValueError('INVALID_CORE_GRID_OR_SIGMA: require even N>=16, L>0, 0<sigma<0.154')
    return dict(n=n, box_length=box, dx=box/n, gaussian_sigma=sigma,
        ruban_minor_radius=B_MINOR, sigma_per_dx=sigma*n/box,
        retained_sigma_cells=DEALIAS_FRACTION*sigma*n/box,
        retained_ruban_minor_cells=DEALIAS_FRACTION*B_MINOR*n/box,
        min_retained_cells=4,
        resolution_screen=bool(DEALIAS_FRACTION*sigma*n/box>=4 and
                               DEALIAS_FRACTION*B_MINOR*n/box>=4),
        core_vs_minor_ratio=sigma/B_MINOR,
        ruban_delta_is_not_gaussian_sigma=True)


def loop_length(p):
    p=np.asarray(p,dtype=float)
    return float(np.sum(np.linalg.norm(np.roll(p,-1,axis=0)-p,axis=1)))


def load_a075(a075):
    root=Path(a075).resolve()
    if str(root) not in sys.path:sys.path.insert(0,str(root))
    from experiment import euler3d,ruban
    for m in (euler3d,ruban):
        if not Path(m.__file__).resolve().is_relative_to(root):
            raise RuntimeError('NONLOCAL_A075_MODULE '+str(m.__file__))
    p=root/'inputs'/'ruban_t23'/ruban.PRIMARY
    seed,provenance=ruban.load_primary_seed(p)
    return euler3d,seed,provenance,p


def initial_reference(a075,sc):
    """Initial 3D field from hash-pinned A075, not the generator's passive markers."""
    euler,seed,provenance,seedpath=load_a075(a075)
    cfg=euler.Config(n=sc['n'],box=sc['box_length'],core=sc['sigma'],
        gamma_receiver=GAMMA,dt=sc['dt'],final_time=sc['final_time'],
        initial_condition='ruban_isolated',ruban_seed_path=str(seedpath),
        incoming=False,receiver_on=True,backend='cpu-scipy-fft')
    s=euler.Euler3D(cfg)
    if sc['pair']=='isolated' and sc['profile_family']=='gaussian':
        uh,provider=s.initial_velocity()
    elif sc['pair'] in ('isolated','trefoil_ring'):
        raw=np.zeros((sc['n'],)*3+(3,),dtype=float)
        s.source_curve(raw,seed,GAMMA)
        if sc['pair']=='trefoil_ring':
            t=2*np.pi*np.arange(256)/256
            z=sc['ring_z']
            ring=np.column_stack((sc['ring_radius']*np.cos(t),
                                  sc['ring_radius']*np.sin(t),np.full(t.shape,z)))
            s.source_curve(raw,ring,sc['ring_gamma'])
        oh=s.project(s.fft(raw))
        if sc['profile_family']=='gaussian':
            smoothing=np.exp(-.5*sc['sigma']**2*s.k2)
        elif sc['profile_family']=='bi_gaussian':
            smoothing=.7*np.exp(-.5*sc['sigma']**2*s.k2)+.3*np.exp(-.5*(1.5*sc['sigma'])**2*s.k2)
        else:raise ValueError('UNKNOWN_CORE_PROFILE_FAMILY')
        oh=oh*smoothing[...,None]
        k=s.k
        uh=1j*np.stack((k[1]*oh[...,2]-k[2]*oh[...,1],
                        k[2]*oh[...,0]-k[0]*oh[...,2],
                        k[0]*oh[...,1]-k[1]*oh[...,0]),axis=-1)/s.k2safe[...,None]
        uh=s.project(uh)
        provider=[provenance,{'source':'A081_FINITE_CORE_PROFILE',
            'family':sc['profile_family'], 'additional_ring':sc['pair']=='trefoil_ring',
            'ring_radius':sc['ring_radius'] if sc['pair']=='trefoil_ring' else None,
            'ring_z':sc['ring_z'] if sc['pair']=='trefoil_ring' else None,
            'ring_circulation':sc['ring_gamma'] if sc['pair']=='trefoil_ring' else None}]
    else:raise ValueError('UNKNOWN_PAIR')
    curve=euler.resample_closed(seed,sc['markers'])
    ring_curve=None
    if sc['pair']=='trefoil_ring':
        t=2*np.pi*np.arange(sc['markers'])/sc['markers']
        ring_curve=np.column_stack((sc['ring_radius']*np.cos(t),
                     sc['ring_radius']*np.sin(t),np.full(t.shape,sc['ring_z'])))
    return s,uh,curve,ring_curve,dict(seed_provenance=provenance,
        seed_sha256=hashlib.sha256(seedpath.read_bytes()).hexdigest(),
        provider=provider,shared_initial_field=True)


def _trilinear_numpy(field,p,box):
    p=np.asarray(p,dtype=float);a=np.asarray(field);n=a.shape[0]
    ij_float=(p+box/2)*n/box-.5
    ij=np.floor(ij_float).astype('int64');fr=ij_float-ij
    out=np.zeros((len(p),3),dtype=float)
    for x in (0,1):
      for y in (0,1):
       for z in (0,1):
        bits=np.array([x,y,z]);ids=(ij+bits)%n
        weights=np.prod(np.where(bits[None,:]==1,fr,1-fr),axis=1)
        out+=weights[:,None]*a[ids[:,0],ids[:,1],ids[:,2]]
    return out


class CPU:
    lane='python_reference'
    def __init__(self,solver,uh):self.s=solver;self.uh=uh;self.dx=solver.dx
    def fields(self):return self.s.ifft(self.uh),self.s.ifft(self.s.curl_hat(self.uh))
    def step(self,dt):self.uh=self.s.rk4(self.uh,dt)
    def sample(self,f,p):return _trilinear_numpy(f,p,self.s.c.box)
    def array(self,x):return np.asarray(x)
    def host(self,x):return np.asarray(x,dtype=float)
    def diagnostics(self,u,w):
        dx3=self.s.dx**3
        divh=sum(1j*self.s.k[j]*self.uh[...,j] for j in range(3))
        divergence=float(np.sqrt(np.mean(self.s.ifft(divh)**2)))
        return dict(energy=float(.5*np.sum(u*u)*dx3),
            enstrophy=float(.5*np.sum(w*w)*dx3),
            helicity=float(np.sum(u*w)*dx3),divergence_rms=divergence,
            cfl=float(np.max(np.linalg.norm(u,axis=-1))*self.s.c.dt/self.s.dx))
    def modes(self):
        n=self.s.c.n;h=np.fft.fftshift(self.uh,axes=(0,1,2))/n**3
        m=min(16,n)
        return np.asarray(h[n//2-m//2:n//2+m//2,
                            n//2-m//2:n//2+m//2,
                            n//2-m//2:n//2+m//2,:],dtype=np.complex128)


class GPU:
    lane='gpu_torch'
    def __init__(self,uh,sc,backend):
        import torch
        self.t=torch
        if backend=='arc':
            if not hasattr(torch,'xpu') or not torch.xpu.is_available():
                raise RuntimeError('ARC_XPU_UNAVAILABLE_NO_CPU_FALLBACK')
            self.device=torch.device('xpu')
            name=torch.xpu.get_device_name(0)
            if 'intel' not in name.lower() and 'arc' not in name.lower():
                raise RuntimeError('NOT_VERIFIED_INTEL_XPU_DEVICE '+name)
        elif backend=='cuda':
            if not torch.cuda.is_available():raise RuntimeError('CUDA_UNAVAILABLE_NO_CPU_FALLBACK')
            self.device=torch.device('cuda')
            name=torch.cuda.get_device_name(0)
            if 'nvidia' not in name.lower() and not any(x in name.lower() for x in ('rtx','gtx','tesla','quadro')):
                raise RuntimeError('NOT_VERIFIED_NVIDIA_DEVICE '+name)
        else:raise ValueError('GPU_DEVICE_MUST_BE_ARC_OR_CUDA')
        self.name=name
        self.n=sc['n'];self.box=sc['box_length'];self.dt=sc['dt']
        self.dx=self.box/self.n
        self.uh=torch.as_tensor(np.asarray(uh,dtype=np.complex64),dtype=torch.complex64,device=self.device)
        k=2*math.pi*torch.fft.fftfreq(self.n,d=self.dx,device=self.device)
        self.k=torch.meshgrid(k,k,k,indexing='ij')
        self.k2=sum(q*q for q in self.k)
        self.k2safe=torch.where(self.k2>0,self.k2,1.)
        ix=torch.fft.fftfreq(self.n,device=self.device)*self.n
        self.mask=((ix.abs()[:,None,None]<=self.n/3)&
            (ix.abs()[None,:,None]<=self.n/3)&
            (ix.abs()[None,None,:]<=self.n/3))
    def project(self,h):
        dot=sum(self.k[j]*h[...,j] for j in range(3))/self.k2safe
        out=self.t.stack([h[...,j]-self.k[j]*dot for j in range(3)],dim=-1)
        out=out*self.mask[...,None]
        out[0,0,0,:]=0
        return out
    def curl(self,h):
        k=self.k
        return 1j*self.t.stack((k[1]*h[...,2]-k[2]*h[...,1],
            k[2]*h[...,0]-k[0]*h[...,2],k[0]*h[...,1]-k[1]*h[...,0]),dim=-1)
    def rhs(self,h):
        t=self.t
        h=self.project(h)
        u=t.fft.ifftn(h,dim=(0,1,2)).real
        w=t.fft.ifftn(self.curl(h),dim=(0,1,2)).real
        return self.project(t.fft.fftn(t.linalg.cross(u,w),dim=(0,1,2)))
    def step(self,dt):
        h=self.uh
        k1=self.rhs(h);k2=self.rhs(h+.5*dt*k1)
        k3=self.rhs(h+.5*dt*k2);k4=self.rhs(h+dt*k3)
        self.uh=self.project(h+dt*(k1+2*k2+2*k3+k4)/6)
    def fields(self):
        t=self.t
        return t.fft.ifftn(self.uh,dim=(0,1,2)).real,t.fft.ifftn(self.curl(self.uh),dim=(0,1,2)).real
    def array(self,x):return self.t.as_tensor(x,device=self.device,dtype=self.t.float32)
    def host(self,x):return x.detach().cpu().numpy().astype(float)
    def sample(self,field,p):
        t=self.t
        g=(p+self.box/2)*self.n/self.box-.5
        ij=t.floor(g).to(t.long);fr=g-ij.to(g.dtype)
        out=t.zeros((p.shape[0],3),device=self.device,dtype=t.float32)
        for a in (0,1):
         for b in (0,1):
          for c in (0,1):
           bits=t.tensor([a,b,c],device=self.device,dtype=t.long)
           ind=(ij+bits)%self.n
           coeff=t.prod(t.where(bits[None,:]==1,fr,1-fr),dim=1)
           out=out+coeff[:,None]*field[ind[:,0],ind[:,1],ind[:,2],:]
        return out
    def diagnostics(self,u,w):
        t=self.t
        divhat=sum(1j*self.k[j]*self.uh[...,j] for j in range(3))
        div=t.fft.ifftn(divhat,dim=(0,1,2)).real
        d3=self.dx**3
        return dict(energy=float((.5*(u*u).sum()*d3).item()),
             enstrophy=float((.5*(w*w).sum()*d3).item()),
             helicity=float(((u*w).sum()*d3).item()),
             divergence_rms=float(t.sqrt(t.mean(div*div)).item()),
             cfl=float((t.linalg.vector_norm(u,dim=-1).max()*self.dt/self.dx).item()))
    def modes(self):
        t=self.t;n=self.n;m=min(16,n)
        h=t.fft.fftshift(self.uh,dim=(0,1,2))/n**3
        return h[n//2-m//2:n//2+m//2,
                 n//2-m//2:n//2+m//2,
                 n//2-m//2:n//2+m//2,:].detach().cpu().numpy().astype(np.complex128)


def grad_at(engine,field,points,h):
    cols=[]
    for j in range(3):
        e=np.zeros((1,3));e[0,j]=h
        cols.append((engine.sample(field,points+engine.array(e))-
                     engine.sample(field,points-engine.array(e)))/(2*h))
    # (N, i_component, j_coordinate)
    if engine.lane=='gpu_torch':return engine.t.stack(cols,dim=-1)
    return np.stack(cols,axis=-1)


def stretch(engine,grad,w):
    if engine.lane=='gpu_torch':return (grad*w[:,None,:]).sum(dim=-1)
    return np.sum(grad*w[:,None,:],axis=-1)


def advance_material(engine,u0,u1,points,probe,wp,dt):
    # Heun predictor/corrector for material labels and Cauchy-stretch probes.
    v0=engine.sample(u0,points)
    pred=points+dt*v0
    v1=engine.sample(u1,pred)
    xnew=points+.5*dt*(v0+v1)
    g0=grad_at(engine,u0,probe,engine.dx)
    b0=stretch(engine,g0,wp)
    pp=probe+dt*engine.sample(u0,probe)
    wp_pred=wp+dt*b0
    g1=grad_at(engine,u1,pp,engine.dx)
    b1=stretch(engine,g1,wp_pred)
    pnew=probe+.5*dt*(engine.sample(u0,probe)+engine.sample(u1,pp))
    wnew=wp+.5*dt*(b0+b1)
    return xnew,pnew,wnew


def profile_diagnostic(engine,omega,positions,sigma,profile_family):
    """Cross-section tangential vorticity profile; diagnostic, not profile certification."""
    xyz=engine.host(positions)
    tan=np.roll(xyz,-1,axis=0)-np.roll(xyz,1,axis=0)
    tan/=np.maximum(np.linalg.norm(tan,axis=1)[:,None],1e-15)
    ref=np.tile([0.,0.,1.],(len(tan),1))
    ref[np.abs(tan[:,2])>.85]=[1.,0.,0.]
    normal=np.cross(tan,ref)
    normal/=np.maximum(np.linalg.norm(normal,axis=1)[:,None],1e-15)
    b=np.cross(tan,normal)
    base=np.abs(np.einsum('ij,ij->i',engine.host(engine.sample(omega,positions)),tan))
    rr=np.array([0,.5,1,1.5,2])*sigma
    ratios=[]
    for r in rr:
        values=[]
        for direction in (normal,-normal,b,-b):
            v=engine.host(engine.sample(omega,positions+engine.array(r*direction)))
            values.append(np.abs(np.einsum('ij,ij->i',v,tan)))
        ratios.append(float(np.mean(np.mean(values,axis=0)/np.maximum(base,1e-12))))
    ratios=np.asarray(ratios)
    ratios=ratios/max(ratios[0],1e-12)
    if profile_family=='gaussian':
        expected=np.exp(-.5*(rr/sigma)**2)
    elif profile_family=='bi_gaussian':
        # Normalized 2D cross-section of two Gaussian tube profiles.
        expected=(.7/sigma**2*np.exp(-.5*(rr/sigma)**2)+
                 .3/(1.5*sigma)**2*np.exp(-.5*(rr/(1.5*sigma))**2))
        expected/=expected[0]
    else:raise ValueError('UNKNOWN_PROFILE_FAMILY')
    return dict(profile_family=profile_family,relative_profile=ratios.tolist(),expected_gaussian=expected.tolist(),
                rms_mismatch=float(np.sqrt(np.mean((ratios-expected)**2))),
                claim='PROFILE_PROXY_NOT_INDEPENDENT_CORE_CERTIFICATION')


def events_from_separations(times,dists,sigma,min_count=3):
    """Separated local minima for two material loops; NO reconnection claim."""
    times=np.asarray(times);d=np.asarray(dists)
    if len(d)<5 or not np.isfinite(d).all():
        return {'count':0,'status':'NOT_EVALUABLE','events':[]}
    events=[]
    for i in range(1,len(d)-1):
        if d[i]<d[i-1] and d[i]<=d[i+1] and d[i] < 3*sigma:
            if events and i-events[-1]['sample_index']<3:continue
            events.append({'sample_index':i,'time':float(times[i]),'min_distance':float(d[i])})
    return {'count':len(events),'events':events,
        'status':'EVENT_SCREEN_ONLY' if len(events)>=min_count else 'INSUFFICIENT_REENCOUNTERS',
        'interpretation':'CLOSED_MATERIAL_LOOP_PROXIMITY_NOT_COLLISION_OR_RECONNECTION'}


def simulate(sc,a075,backend,output):
    """Actual full 3D ideal-Euler evolution; optional GPU never falls back to CPU."""
    from scipy.spatial import cKDTree
    from .models import compare_candidates
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    s,uh,x0,ring0,source=initial_reference(a075,sc)
    e=CPU(s,uh) if backend=='python' else GPU(uh,sc,backend)
    positions=e.array(x0)
    ring=e.array(ring0) if ring0 is not None else None
    probe=e.array(x0[::max(1,len(x0)//16)][:16])
    u,w=e.fields();wp=e.sample(w,probe)
    L0=loop_length(x0);t_end=sc['final_time'];nsteps=round(t_end/sc['dt'])
    if nsteps<=0 or abs(nsteps*sc['dt']-t_end)>1e-10:raise ValueError('NONINTEGRAL_TIME_AXIS')
    rows=[];trace_sep=[];trace_time=[]
    step_sample=max(1,int(sc['sample_stride']))
    for k in range(nsteps+1):
        if k%step_sample==0 or k==nsteps:
            geom=e.host(positions)
            L=loop_length(geom)
            q=(L-L0)/L0
            st=e.diagnostics(u,w)
            we=e.host(e.sample(w,probe));wp_np=e.host(wp)
            cauchy=float(np.linalg.norm(we-wp_np)/max(np.linalg.norm(we),1e-12))
            if ring is not None:
                rr=e.host(ring)
                dist=float(cKDTree((rr+sc['box_length']/2)%sc['box_length'], boxsize=sc['box_length']).query((geom+sc['box_length']/2)%sc['box_length'],k=1)[0].min())
            else:
                dist=float('nan')
            rows.append(dict(time=round(k*sc['dt'],12),q=q,material_curve_length=L,
                cauchy_relative_residual=cauchy,ring_min_distance=dist,**st))
            if ring is not None:
                trace_sep.append(dist);trace_time.append(k*sc['dt'])
        if k==nsteps:break
        e.step(sc['dt'])
        u1,w1=e.fields()
        positions,probe,wp=advance_material(e,u,u1,positions,probe,wp,sc['dt'])
        if ring is not None:
            # Coupled to the SAME 3-D evolving Euler field, not a kinematic ring trajectory.
            v0=e.sample(u,ring);guess=ring+sc['dt']*v0
            v1=e.sample(u1,guess);ring=ring+.5*sc['dt']*(v0+v1)
        u,w=u1,w1
    profile=profile_diagnostic(e,w,positions,sc['sigma'],sc['profile_family'])
    t=np.array([r['time'] for r in rows]);q=np.array([r['q'] for r in rows])
    events=events_from_separations(trace_time,trace_sep,sc['sigma']) if ring is not None else {
        'count':0,'status':'NOT_EVALUABLE_ISOLATED_KNOT','events':[]}
    drift=max(abs(r['energy']-rows[0]['energy']) for r in rows)/max(abs(rows[0]['energy']),1e-15)
    helicity_drift=max(abs(r['helicity']-rows[0]['helicity']) for r in rows)/max(abs(rows[0]['helicity']),1e-15)
    cauchy_max=max(r['cauchy_relative_residual'] for r in rows)
    core=resolution(sc['n'],sc['box_length'],sc['sigma'])
    diagnostics={'schema':'A081-FINITE-CORE-3D-EULER-0.3.0','backend':'PYTHON_A075_SCIPY' if backend=='python' else 'TORCH_'+backend.upper(),
        'device':getattr(e,'name','CPU_SCIPY'), 'precision':'float64/complex128' if backend=='python' else 'float32/complex64',
        'algorithm':'ROTATIONAL_FORM_FOURIER_GALERKIN_RK4_2OVER3',
        'initial_condition':'HASH_PINNED_A075_RUBAN_T23_PLUS_OPTIONAL_RING',
        'source':source,'scenario':sc,'core_resolution':core,
        'energy_drift_rel':float(drift),'helicity_drift_rel':float(helicity_drift),
        'cauchy_residual_max':float(cauchy_max),'divergence_rms_max':float(max(r['divergence_rms'] for r in rows)),
        'cfl_max':float(max(r['cfl'] for r in rows)),
        'core_profile':profile,'events':events,
        'candidate_model_fit':compare_candidates(t,q),
        'materiality':'FULL_VORTICITY_FIELD_EVOLVED_CAUCHY_PROBE_UNCERTIFIED_TUBE',
        'topology_certification':'NOT_EXECUTED',
        'periodic_domain_limitations':True}
    (out/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2,allow_nan=False,sort_keys=True)+'\n',encoding='utf8')
    np.savez_compressed(out/'timeseries.npz',t=t,q=q,
        energy=np.asarray([r['energy'] for r in rows]),
        enstrophy=np.asarray([r['enstrophy'] for r in rows]),
        helicity=np.asarray([r['helicity'] for r in rows]),
        cauchy=np.asarray([r['cauchy_relative_residual'] for r in rows]),
        ring_min_distance=np.asarray([r['ring_min_distance'] for r in rows]),
        final_curve=e.host(positions),
        final_ring=e.host(ring) if ring is not None else np.empty((0,3)),
        modes=e.modes())
    diagnostics['files_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (out/'timeseries.npz',)}
    (out/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2,allow_nan=False,sort_keys=True)+'\n',encoding='utf8')
    return diagnostics
