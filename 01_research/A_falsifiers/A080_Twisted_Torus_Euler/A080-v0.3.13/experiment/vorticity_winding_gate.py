"""A080-v0.3.13: finite-pass *projected vorticity field-line* winding diagnostic.

This is NOT a topological field-line knot invariant or evidence of stable Euler
trajectories. The central trefoil is a reference curve, not an evolved material
filament. The reported normal-frame angle is a geometric observable with a
specified globally periodic framing; integer counts must not be assumed.

Numerical method: FFT curl of the *actual projected velocity*; periodic cubic
interpolation of the vorticity; RK4 integration of omega/|omega|; nearest segment
projection to a sampled, arclength-oriented trefoil; normal-frame unwrapping and
crossings of 1+ complete centerline circuits. Fail closed on loss of tube,
orientation, section crossing, low vorticity or angular aliasing.
"""
from __future__ import annotations
import hashlib
import json
import math
from dataclasses import dataclass
import numpy as np
from scipy.ndimage import map_coordinates, spline_filter
from scipy.spatial import cKDTree
from experiment.euler_twist import EulerFFT, base_components, centerline

SCHEMA = 'A080-PROJECTED-VORTICITY-WINDING-GATE-1'


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()


def rk4_unit(field, x, h):
    """Normalized fieldline arclength RK4, independent of vorticity magnitude."""
    def v(y):
        z=np.asarray(field(y),dtype=float)
        if z.shape!=(3,) or not np.all(np.isfinite(z)):
            raise ValueError('NONFINITE_VORTICITY')
        m=float(np.linalg.norm(z))
        if m <= 1.e-30:raise ValueError('VORTICITY_ZERO')
        return z/m
    a=v(x);b=v(x+.5*h*a);c=v(x+.5*h*b);d=v(x+h*c)
    return x+h*(a+2*b+2*c+d)/6


class CenterlineCoordinates:
    """Nearest segment and a globally periodic geometric normal frame.

    This toroidal radial-projection frame is *not* a Bishop zero-twist frame.
    Its dependence on the chosen embedding is declared and a n=0 subtraction
    is used to remove the baseline geometric rotation for each chirality.
    """
    def __init__(self,X,T):
        self.X=np.asarray(X,dtype=float)
        self.T=np.asarray(T,dtype=float)
        self.count=len(X)
        self.nxt=np.roll(self.X,-1,axis=0)
        self.seg=self.nxt-self.X
        self.lengths=np.linalg.norm(self.seg,axis=-1)
        self.cum=np.r_[0.,np.cumsum(self.lengths)]
        self.L=float(self.cum[-1])
        self.tree=cKDTree(self.X)
        if self.count<24 or np.min(self.lengths)<1e-9:raise ValueError('INVALID_REFERENCE_CENTERLINE')

    def locate(self, pos):
        # Choose nearest of two adjacent segments to nearest centerline vertex.
        _,j=self.tree.query(pos,k=1)
        best=None
        for i in ((int(j)-1)%self.count,int(j)):
            v=self.seg[i]
            lam=float(np.clip(np.dot(pos-self.X[i],v)/np.dot(v,v),0.,1.))
            foot=self.X[i]+lam*v
            r=pos-foot; rr=float(np.linalg.norm(r))
            if best is None or rr<best[0]:best=(rr,i,lam,foot,r)
        rr,i,lam,foot,r=best
        tangent=(1-lam)*self.T[i]+lam*self.T[(i+1)%self.count]
        tangent=tangent/np.linalg.norm(tangent)
        er=np.array([foot[0],foot[1],0.])
        er/=np.linalg.norm(er)
        e1=er-np.dot(er,tangent)*tangent
        e1/=np.linalg.norm(e1)
        e2=np.cross(tangent,e1)
        theta=math.atan2(float(np.dot(r,e2)),float(np.dot(r,e1)))
        s=float(self.cum[i]+lam*self.lengths[i])
        if s>=self.L:s-=self.L
        return {'s':s,'radius':rr,'theta':theta,'T':tangent,'e1':e1,'e2':e2,'foot':foot}


class PeriodicGridVorticity:
    def __init__(self,omega,box,order=3):
        a=np.asarray(omega,dtype=float)
        if a.ndim!=4 or a.shape[3]!=3 or len({*a.shape[:3]})!=1:
            raise ValueError('INVALID_VORTICITY_GRID')
        if order not in (1,3):raise ValueError('INTERPOLATION_ORDER_ONLY_1_OR_3')
        self.N=a.shape[0];self.box=float(box);self.dx=box/self.N
        self.omega=np.stack([spline_filter(a[...,j],order=3,mode="grid-wrap") for j in range(3)],axis=-1) if order==3 else a
        self.order=int(order)
        self.max_norm=float(np.max(np.linalg.norm(a,axis=-1)))

    def __call__(self,point):
        # Python float coordinate: map_coordinates with grid-wrap is periodic
        coord=((np.asarray(point,dtype=float)+self.box/2)/self.dx)%self.N
        return np.asarray([map_coordinates(self.omega[...,j],coord.reshape(3,1),order=self.order,
                                 mode='grid-wrap',prefilter=False)[0]
                          for j in range(3)])


def actual_projected_vorticity(f:EulerFFT,u):
    """Curl of the solenoidally projected, 2/3-dealiased velocity used by Euler.

    Not the raw Gaussian vorticity, and not the normalized material-ribbon framing.
    """
    uh=f.project_hat(f.fft(u))
    return f.ifft(f.curl_hat(uh))


def trace_line(field,coords,seed,*,passes=2,step=0.016,core=0.12,
               max_radius_factor=1.25,min_radius_factor=0.10,
               min_axial_fraction=0.06,max_steps=20000, min_omega_fraction=1e-6):
    """Trace one vorticity line, terminate after integer centerline circuits.

    Number of turns is a finite-pass normal-frame winding, generally not integer.
    The crossing is interpolated in (unwrapped s, unwrapped angle); raw endpoints
    and extrema are recorded for provenance.
    """
    x=np.asarray(seed,dtype=float)
    original_x=x.copy()
    old=coords.locate(x)
    s_total=0.;theta_total=0.;min_axial=1.;max_r=old['radius'];min_r=old['radius']
    min_magnitude=math.inf
    angular_step_max=0.;crossings=[];return_offsets=[];failure=None
    if not (min_radius_factor*core<=old['radius']<=max_radius_factor*core):
        failure='INITIAL_RADIUS_OUTSIDE_ADMITTED_TUBE'
    steps=0
    for k in range(max_steps):
        if failure or len(crossings)>=passes:break
        try:
            w=field(x)
            magnitude=float(np.linalg.norm(w))
            min_magnitude=min(min_magnitude,magnitude)
            if magnitude <= field.max_norm*min_omega_fraction:
                failure='WEAK_PROJECTED_VORTICITY';break
            axial=float(np.dot(w/magnitude,old['T']))
            min_axial=min(min_axial,axial)
            if axial < min_axial_fraction:
                failure='NONFORWARD_TUBE_FIELDLINE';break
            newx=rk4_unit(field,x,step)
            nxt=coords.locate(newx)
            max_r=max(max_r,nxt['radius']);min_r=min(min_r,nxt['radius'])
            if nxt['radius']>max_radius_factor*core:
                failure='FIELDLINE_LEFT_TUBE';break
            if nxt['radius']<min_radius_factor*core:
                failure='TOO_CLOSE_TO_CENTERLINE_PHASE_UNRESOLVED';break
            ds=(nxt['s']-old['s']+coords.L/2)%coords.L-coords.L/2
            if ds<=0 or ds>max(.06*coords.L, 5*step):
                failure='AMBIGUOUS_OR_REVERSED_CENTERLINE_PROGRESS';break
            da=math.atan2(math.sin(nxt['theta']-old['theta']),math.cos(nxt['theta']-old['theta']))
            angular_step_max=max(angular_step_max,abs(da))
            if abs(da)>.4:
                failure='ANGULAR_ALIASING_DECREASE_ARCLENGTH_STEP';break
            old_s=s_total;s_total+=ds
            old_angle=theta_total;theta_total+=da
            if s_total>=len(crossings)*coords.L+coords.L:
                target=(len(crossings)+1)*coords.L
                fraction=(target-old_s)/ds
                angle=old_angle+fraction*da
                crossings.append(float(angle/(2*math.pi)))
                cross_pos=x+fraction*(newx-x)
                return_offsets.append(float(np.linalg.norm(cross_pos-original_x)/core))
            old=nxt;x=newx;steps+=1
        except (ValueError,FloatingPointError) as exc:
            failure='INTEGRATION_ERROR_'+str(exc);break
    if not failure and len(crossings)<passes:failure='MAX_STEPS_BEFORE_FULL_CENTERLINE_CIRCUITS'
    value=(crossings[-1]/len(crossings)) if len(crossings)==passes else None
    return {'status':'FINITE_PASS_MEASURED' if failure is None else 'UNRESOLVED_'+failure,
      'rotation_per_centerline_circuit':value,'angle_turns_at_crossings':crossings,
      'converged_pass_count':len(crossings),'requested_passes':passes,
      'steps':steps,'unwrapped_centerline_circuits':s_total/coords.L,
      'return_displacement_over_core_at_section_crossings':return_offsets,
      'closed_one_pass_at_5pct_core':bool(return_offsets and return_offsets[0]<=0.05),
      'max_radius_over_core':max_r/core,'min_radius_over_core':min_r/core,
      'min_forward_field_fraction':min_axial,'min_vorticity_magnitude':min_magnitude if math.isfinite(min_magnitude) else None,
      'maximum_single_step_angle_rad':angular_step_max}


def trace_configuration(*,N=32,box=3.2,core=.12,samples=512,chirality='original',
   n_values=(0,-2,2),seed_angles=4,seed_radius_fractions=(.45,.65),passes=2,
   step_fraction=.25,interp_order=3,max_steps=18000,b=77/500):
    if N<16 or N&(N-1) or N>256:raise ValueError('N must be power-of-two 16..256')
    if not (0<core<box/3) or samples<64 or seed_angles<2 or passes<1:
        raise ValueError('Invalid physical/trace configuration')
    if any(not 0.1<=v<=.90 for v in seed_radius_fractions):
        raise ValueError('Seed radii require 0.1 <= r/core <= .9')
    if not (0<step_fraction<=.5):raise ValueError('Step fraction must be within (0,0.5]')
    ns=list(dict.fromkeys(int(n) for n in n_values))
    if 0 not in ns or len(ns)>7 or any(abs(n)>3 for n in ns):
        raise ValueError('Twists must include zero and stay in [-3,+3]')
    f=EulerFFT(N,box)
    u0,u1,geometry=base_components(f,2,3,b,core,samples,chirality=chirality)
    X,T,_=centerline(2,3,b,samples,chirality=chirality)
    coords=CenterlineCoordinates(X,T)
    t=coords.T[0]
    er=np.array([X[0,0],X[0,1],0.]);er/=np.linalg.norm(er)
    e1=er-np.dot(er,t)*t;e1/=np.linalg.norm(e1)
    e2=np.cross(t,e1)
    step=min(f.dx,core)*step_fraction
    fields=[]
    for n in ns:
        projected=actual_projected_vorticity(f,u0+n*u1)
        fp=PeriodicGridVorticity(projected,box,order=interp_order)
        seed_results=[]
        for radius_fraction in seed_radius_fractions:
            for a in range(seed_angles):
                angle=2*math.pi*a/seed_angles
                seed=X[0]+core*radius_fraction*(math.cos(angle)*e1+math.sin(angle)*e2)
                row=trace_line(fp,coords,seed,passes=passes,step=step,core=core,max_steps=max_steps)
                row.update({'radius_fraction':float(radius_fraction),'seed_angle_rad':float(angle)})
                seed_results.append(row)
        vals=[s['rotation_per_centerline_circuit'] for s in seed_results if s['status']=='FINITE_PASS_MEASURED']
        all_good=len(vals)==len(seed_results)
        fields.append({'n':n,'trace_status':'FINITE_PASS_MEASURED' if all_good else 'UNRESOLVED_INCOMPLETE_TRACERS',
         'successful_seeds':len(vals),'total_seeds':len(seed_results),
         'rotation_median':float(np.median(vals)) if vals else None,
         'rotation_range':float(max(vals)-min(vals)) if vals else None,
         'rotation_std':float(np.std(vals)) if vals else None,
         'closed_orbit_seed_count_5pct_core':sum(bool(s['closed_one_pass_at_5pct_core']) for s in seed_results),
         'max_projected_vorticity':fp.max_norm,'seeds':seed_results})
    base=next(v for v in fields if v['n']==0)
    for row in fields:
        row['relative_to_n0']=row['rotation_median']-base['rotation_median'] if row['rotation_median'] is not None and base['rotation_median'] is not None else None
        row['input_pitch_n']=row['n']
        row['deviation_from_input_n']=row['relative_to_n0']-row['n'] if row['relative_to_n0'] is not None else None
        row['integer_winding_certified']=False
    qualified=all(v['trace_status']=='FINITE_PASS_MEASURED' for v in fields)
    output={'schema':SCHEMA,'version':'v0.3.13','status':'FINITE_PASS_PROJECTED_VORTICITY_MEASURED' if qualified else 'UNRESOLVED_INCOMPLETE_FIELDLINES',
      'scientific_status':'UNRESOLVED','certified_integer_fieldline_winding':False,
      'field_source':'curl(project_2_3_fft(velocity_from_projected_finite_gaussian_core)) at t=0',
      'fieldline_equation':'dx/dl=omega_projected(x)/|omega_projected(x)|',
      'observable':'normal-frame angle per one centerline circuit, average over finite passes; NOT integer fieldline knot invariant',
      'normal_frame':'periodic toroidal radial projection onto local normal plane; e2=T cross e1',
      'model_time':'t=0 ONLY, NOT Euler-evolved vorticity',
      'falsifier_qualification':'ADDITIONAL_SPATIAL_INTERPOLATION_SEED_AND_PASS_CONVERGENCE_REQUIRED',
      'configuration':{'N':N,'box':box,'core':core,'samples':samples,'chirality':chirality,'n_values':ns,
        'seed_angles':seed_angles,'seed_radius_fractions':list(seed_radius_fractions),'passes':passes,
        'step_fraction':step_fraction,'interpolation_order':interp_order,'step_length':step},
      'geometry':{'centerline_length':coords.L,'core_cells':geometry['core_cells'],
        'nominal_core_overlap':geometry['nominal_core_overlap'],
        'geometric_winding':geometry['torus_winding']},
      'fields':fields}
    output['evidence_sha256']=digest(output)
    return output
