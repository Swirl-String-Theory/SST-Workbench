"""A084-v0.1.4: material markers, geometric knot screening and online return monitor.

All statements concern discrete Lagrangian tracer polygons, NOT an independently
certified finite-core vortex tube or verified topology of the continuum Euler field.
No full 3D snapshots are kept. Arc GPU dynamics is NOT implemented by this module.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
import numpy as np
from .geometry import ruban


def material_seed(points=96, ring_points=8, ring_radius=.06, B0=.154, R0=1., L=5.):
    if points<24 or ring_points<4 or ring_radius<=0 or L<=0:
        raise ValueError('invalid tracer discretization')
    t=2*np.pi*np.arange(points)/points
    c=ruban(t,B0,R0)
    dt=1e-5
    tang=(ruban(t+dt,B0,R0)-ruban(t-dt,B0,R0))/(2*dt)
    tang/=np.linalg.norm(tang,axis=1)[:,None]
    # Smooth global normal: project z-axis into normal plane (Ruban tangents
    # never parallel z). Periodic frame with no seam discontinuity.
    z=np.zeros_like(tang);z[:,2]=1.
    n=z-(np.sum(tang*z,axis=1))[:,None]*tang
    n_norm=np.linalg.norm(n,axis=1)
    if np.min(n_norm)<1e-3:raise ValueError('normal frame singular')
    n/=n_norm[:,None]
    b=np.cross(tang,n)
    phi=2*np.pi*np.arange(ring_points)/ring_points
    rings=c[:,None,:]+ring_radius*(np.cos(phi)[None,:,None]*n[:,None,:]+np.sin(phi)[None,:,None]*b[:,None,:])
    return c,rings


def interpolate_periodic(u, x, L):
    """Periodic trilinear field samples with cell-centered grid convention.

    Velocity interpolation is not exactly divergence-free inside grid cells.
    Particle trajectories require independent interpolation/time-step convergence.
    """
    N=u.shape[-1]
    if u.shape!=(3,N,N,N):raise ValueError('expected 3xNxNxN')
    shp=x.shape[:-1]
    coords=((np.asarray(x).reshape(-1,3)+L/2)/(L/N)-.5)%N
    lo=np.floor(coords).astype(np.int64)
    frac=coords-lo
    out=np.zeros((coords.shape[0],3),float)
    for dx in (0,1):
        ix=(lo[:,0]+dx)%N;wx=frac[:,0] if dx else 1-frac[:,0]
        for dy in (0,1):
            iy=(lo[:,1]+dy)%N;wy=frac[:,1] if dy else 1-frac[:,1]
            for dz in (0,1):
                iz=(lo[:,2]+dz)%N;wz=frac[:,2] if dz else 1-frac[:,2]
                out+=u[:,ix,iy,iz].T*(wx*wy*wz)[:,None]
    return out.reshape(shp+(3,))


def paired_rk4_step(s,u,x,dt):
    """Advance Euler grid AND Lagrangian tracers with consistent RK4 stages.
    For grid memory the stage velocities are discarded when finished. This still
    holds RK4 stages in working memory; no history of full snapshots is stored.
    """
    k1=s.rhs(u);p1=interpolate_periodic(u,x,s.L)
    u2=s.project(u+.5*dt*k1)
    k2=s.rhs(u2);p2=interpolate_periodic(u2,x+.5*dt*p1,s.L)
    del u2
    u3=s.project(u+.5*dt*k2)
    k3=s.rhs(u3);p3=interpolate_periodic(u3,x+.5*dt*p2,s.L)
    del u3
    u4=s.project(u+dt*k3)
    k4=s.rhs(u4);p4=interpolate_periodic(u4,x+dt*p3,s.L)
    del u4
    un=s.project(u+dt*(k1+2*k2+2*k3+k4)/6)
    xn=x+dt*(p1+2*p2+2*p3+p4)/6
    return un,xn


def _seg_intersection_2d(a,b,c,d,eps=1e-11):
    r=b-a;s=d-c
    cr=r[0]*s[1]-r[1]*s[0]
    if abs(cr)<eps:return None
    q=c-a
    t=(q[0]*s[1]-q[1]*s[0])/cr
    v=(q[0]*r[1]-q[1]*r[0])/cr
    if eps<t<1-eps and eps<v<1-eps:return float(t),float(v)
    return None


def _determinant_one_projection(curve, direction, minimum_height=1e-8):
    """Fox 3-coloring determinant from transverse knot diagram.

    For a one-component polygon with C undercrossings, arcs are defined between
    successive undercrossings. Each crossing yields 2*over-under_in-under_out=0.
    Absolute cofactor determinant is the knot determinant |Delta(-1)|.
    Projection degeneracies return no result rather than a false topology value.
    """
    p=np.asarray(curve,float);count=len(p)
    d=np.asarray(direction,float);d/=np.linalg.norm(d)
    ref=np.array([0.,0.,1.]) if abs(d[2])<.9 else np.array([0.,1.,0.])
    e=np.cross(d,ref);e/=np.linalg.norm(e);f=np.cross(d,e)
    q=np.stack((p@e,p@f),axis=1);h=p@d
    crossings=[]
    scale=max(float(np.ptp(q,axis=0).max()),1.)
    for i in range(count):
        a,b=q[i],q[(i+1)%count]
        for j in range(i+1,count):
            if j==i or j==(i+1)%count or i==(j+1)%count:continue
            hit=_seg_intersection_2d(a,b,q[j],q[(j+1)%count],1e-10*scale)
            if hit is None:continue
            ti,tj=hit
            hi=h[i]+ti*(h[(i+1)%count]-h[i]);hj=h[j]+tj*(h[(j+1)%count]-h[j])
            if abs(hi-hj)<minimum_height*scale:return {'status':'DEGENERATE_HEIGHT'}
            upper=(i+ti) if hi>hj else (j+tj)
            lower=(j+tj) if hi>hj else (i+ti)
            crossings.append((upper,lower))
    c=len(crossings)
    if not c:return {'status':'OK','crossings':0,'knot_determinant':1}
    under=np.array([x[1] for x in crossings]);order=np.argsort(under)
    sorted_under=under[order]
    # Under arc k connects under[k-1] to under[k] modulo knot parameter.
    # A crossing at under[k] uses arcs k and k+1; an over position belongs to
    # the arc ending at the NEXT undercrossing.
    mat=np.zeros((c,c),dtype=np.int64)
    for z,(over,lower) in enumerate(crossings):
        k=int(np.where(order==z)[0][0])
        j=int(np.searchsorted(sorted_under,over,side='right'))%c
        mat[z,j]+=2
        mat[z,k]-=1
        mat[z,(k+1)%c]-=1
    from sympy import Matrix
    determinant=int(abs(Matrix(mat[:-1,:-1]).det())) if c>1 else 1
    return {'status':'OK','crossings':c,'knot_determinant':determinant}


def knot_determinant(curve):
    """Multiple fixed generic projections. Requires consistent knot determinant."""
    dirs=((.311,.573,.758),(.751,-.245,.613),(-.541,.613,.574))
    rows=[_determinant_one_projection(curve,d) for d in dirs]
    valid=[x for x in rows if x['status']=='OK']
    if len(valid)<2 or len({x['knot_determinant'] for x in valid})!=1:
        return {'status':'UNRESOLVED_PROJECTION','projections':rows}
    return {'status':'DIAGNOSTIC_ONLY','knot_determinant':valid[0]['knot_determinant'],
            'crossings_by_projection':[v['crossings'] for v in valid],
            'projections':rows,'isotopy_certified':False}


def _segment_segment_distance(a,b,c,d):
    """Closest distance of finite line segments in R^3; clamped robustly."""
    u=b-a;v=d-c;w=a-c
    A=u@u;B=u@v;C=v@v;D=u@w;E=v@w
    if A<1e-24 or C<1e-24:return np.linalg.norm(a-c)
    den=A*C-B*B
    s=0. if den<1e-18 else float(np.clip((B*E-C*D)/den,0,1))
    t=float(np.clip((B*s+E)/C,0,1))
    s=float(np.clip((B*t-D)/A,0,1))
    return float(np.linalg.norm(w+s*u-t*v))


def nonlocal_clearance(curve, exclusion=3, periodic_length=None):
    """Minimum distance between separated polygon edges; periodic-image-aware.
    Adjacent / near-adjacent edges excluded to avoid local radius of curvature.
    The core tube's nonlocal clearance needs > 2*r_seed, but local curvature
    and self-contact between samples remain separate unresolved issues.
    """
    p=np.asarray(curve,float);n=len(p)
    if n<=2*exclusion+1:raise ValueError('too few segments')
    best=float('inf');pair=None
    for i in range(n):
        for j in range(i+1,n):
            if min(j-i,n-(j-i))<=exclusion:continue
            a,b=p[i],p[(i+1)%n];c,d=p[j],p[(j+1)%n]
            shifts=[np.zeros(3)]
            if periodic_length:
                dd=(a+b-c-d)/2
                center=np.rint(dd/periodic_length)*periodic_length
                # nearest-periodic image plus adjacent translations for edges
                shifts=[center+np.array(v)*periodic_length for v in
                        ((0,0,0),(-1,0,0),(1,0,0),(0,-1,0),(0,1,0),(0,0,-1),(0,0,1))]
            for sh in shifts:
                val=_segment_segment_distance(a,b,c+sh,d+sh)
                if val<best:best=val;pair=(i,j)
    return {'minimum_nonlocal_segment_distance':float(best),'closest_segment_indices':pair,
            'periodic_image_screen':periodic_length is not None,
            'exclusion_edges':exclusion,
            'continuous_time_contact_certified':False}


def optimal_rigid_return(reference,current):
    """Proper Kabsch fit of matching MATERIAL labels, no cyclic relabeling.
    Rigid rotations are not continuous symmetries of a periodic Euler box.
    """
    a=np.asarray(reference,float);b=np.asarray(current,float)
    ac=a.mean(axis=0);bc=b.mean(axis=0)
    A=a-ac;B=b-bc
    U,_,Vh=np.linalg.svd(B.T@A)
    d=np.sign(np.linalg.det(U@Vh));rot=U@np.diag([1.,1.,d])@Vh
    fitted=B@rot+ac
    residual=np.linalg.norm(fitted-a)/max(np.linalg.norm(A),1e-30)
    displacement=np.linalg.norm(bc-ac)
    return {'material_label_rigid_residual':float(residual),
            'centroid_translation':float(displacement),
            'rotation_removed_for_geometry_only':True,
            'periodic_box_rotational_symmetry':False}


class TrueReturnMonitor:
    """Online finite-state detection of *interior* minima AFTER a prior excursion.

    Detects candidate minima only. Does not prove orbital periodicity, vector-field
    return, topological safety between checkpoints, or global Lyapunov stability.
    """
    def __init__(self, min_excursion=.03, relative_return_tolerance=.01,
                 earliest_time=.05):
        self.min_excursion=min_excursion
        self.tolerance=relative_return_tolerance
        self.earliest_time=earliest_time
        self.recent=[];self.max_excursion=0.;self.local_minima=[]
        self.samples=0;self.total_minima=0;self.best_candidate=None;self.first_excursion_time=None
    def observe(self,time,residual):
        self.samples+=1
        t=float(time);r=float(residual)
        if t<=0:return
        self.max_excursion=max(self.max_excursion,r)
        if self.first_excursion_time is None and r>=self.min_excursion:
            self.first_excursion_time=t
        self.recent.append((t,r))
        if len(self.recent)>3:self.recent.pop(0)
        if len(self.recent)==3:
            left,center,right=self.recent
            if center[0]>=self.earliest_time and left[1]>center[1] and right[1]>center[1]:
                entry={'time':center[0], 'residual':center[1],
                    'candidate':bool(self.first_excursion_time is not None and
                                      self.first_excursion_time<center[0] and
                                      center[1]<self.tolerance),
                    'observed_prior_excursion':self.max_excursion}
                self.total_minima+=1
                if entry['candidate'] and (self.best_candidate is None or
                        entry['residual']<self.best_candidate['residual']):
                    self.best_candidate=entry
                self.local_minima.append(entry)
                if len(self.local_minima)>16:self.local_minima.pop(0)
    def result(self):
        return {'method':'interior_local_minimum_after_excursion',
                'max_excursion':self.max_excursion,
                'first_excursion_time':self.first_excursion_time,
                'recent_minima':self.local_minima,
                'local_minima_count':self.total_minima,
                'best_candidate':self.best_candidate,
                'candidate_count':int(self.best_candidate is not None),
                'samples':self.samples,
                'endpoint_as_return_allowed':False,
                'periodic_orbit_certified':False}


def cyclic_shape_return(reference,current):
    """Unlabeled shape screen; cyclic sample relabeling is NOT material return."""
    best=None
    for k in range(len(current)):
        d=optimal_rigid_return(reference,np.roll(current,k,axis=0))
        if best is None or d['material_label_rigid_residual']<best['shape_residual']:
            best={'shape_residual':d['material_label_rigid_residual'],'cyclic_label_shift':int(k),
                  'not_material_label_return':True,'frame_only_geometry_screen':True}
    return best


def tube_section_observables(center,rings):
    """Cross-section area against local centerline tangent; no physical tube flux claim."""
    tangent=np.roll(center,-1,axis=0)-np.roll(center,1,axis=0)
    tangent/=np.linalg.norm(tangent,axis=1)[:,None]
    radial=rings-center[:,None,:]
    a=np.cross(radial,np.roll(radial,-1,axis=1))
    projected=.5*np.sum(np.sum(a*tangent[:,None,:],axis=2),axis=1)
    return {'ring_signed_area_min':float(projected.min()),
            'ring_signed_area_max':float(projected.max()),
            'ring_signed_area_mean':float(projected.mean()),
            'ring_orientation_positive':bool(np.all(projected>0))}


def centerline_vorticity_alignment(s,u,center):
    """Deviation of tracked material tangent from local interpolated vorticity.

    Local trilinear interpolation and underresolved profiles are only screening.
    Alignment is necessary, not sufficient, for a material vortex line.
    """
    vort=interpolate_periodic(s.curl(u),center,s.L)
    tangent=np.roll(center,-1,axis=0)-np.roll(center,1,axis=0)
    vn=np.linalg.norm(vort,axis=1);tn=np.linalg.norm(tangent,axis=1)
    valid=(vn>1e-10)&(tn>1e-10)
    if not np.any(valid):return {'status':'BLOCKED_ZERO_OR_UNRESOLVED_VORTICITY'}
    align=np.abs(np.sum(vort[valid]*tangent[valid],axis=1)/(vn[valid]*tn[valid]))
    return {'status':'DIAGNOSTIC_ONLY',
            'fraction_vorticity_nonzero':float(valid.mean()),
            'mean_abs_cos_alignment':float(align.mean()),
            'worst_abs_cos_alignment':float(align.min()),
            'vortex_line_certified':False}


def material_loop_circulation(s,u,rings):
    """Midpoint-quadrature estimate of Kelvin circulation along each material ring.

    A circulation change can indicate numerical violations, but low measured
    drift alone is not sufficient: tracer and quadrature convergence required.
    """
    following=np.roll(rings,-1,axis=1)
    mid=.5*(rings+following)
    dl=following-rings
    v=interpolate_periodic(u,mid,s.L)
    circulation=np.sum(np.sum(v*dl,axis=-1),axis=-1)
    return circulation
