"""A083-v0.2.0: synthetic photothermal Maxwell/material reference.

PDE: rho c h dT/dt = k h Laplacian_2D(T) - h_loss (T-T0) + q_laser''.
Optical intensity is normalized on the infinite plane; the portion outside plate
is not absorbed. Zero-flux (insulating) in-plane perimeter. Linear chi(T).
Six-DOF small-displacement mechanics uses a magnetic-energy Hessian about the
unilluminated equilibrium, not a claimed full nonlinear rigid-body evolution.

This is a model for testing algorithms; numeric coefficients NOT calibrated.
"""
from __future__ import annotations
from pathlib import Path
import json, math
from functools import lru_cache
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq
from scipy.spatial.transform import Rotation
from experiment.magnetostatics import Graphite, Magnet, config_objects, field_numpy, gravity_force

MU0=1.25663706127e-6


def read_input(root):
    root=Path(root)
    base=json.loads((root/'configs'/'baseline.json').read_text())
    cfg=json.loads((root/'configs'/'photothermal.json').read_text())
    return base,cfg


def nodes(graphite:Graphite,n:int):
    if n<3:raise ValueError('grid_n must be >=3')
    dx=graphite.side_x_m/n;dy=graphite.side_y_m/n
    xs=(np.arange(n)+.5)*dx-graphite.side_x_m/2
    ys=(np.arange(n)+.5)*dy-graphite.side_y_m/2
    gx,gy=np.meshgrid(xs,ys,indexing='ij')
    pts=np.column_stack((gx.ravel(),gy.ravel(),np.zeros(n*n)))
    return pts, dx, dy


def gaussian_irradiance(base,cfg,pts):
    laser=cfg['laser'];w=laser['spot_1e2_radius_m']
    if w<=0 or laser['power_W']<0 or not 0<=laser['absorptance']<=1:
        raise ValueError('invalid laser parameters')
    r2=(pts[:,0]-laser['center_x_m'])**2+(pts[:,1]-laser['center_y_m'])**2
    return laser['power_W']*laser['absorptance']*2/(math.pi*w*w)*np.exp(-2*r2/(w*w))


def lap_neumann(T,dx,dy):
    """Sum of standard nearest-neighbor fluxes. Each missing edge has zero flux."""
    l=np.zeros_like(T)
    l[1:,:]+=(T[:-1,:]-T[1:,:])/(dx*dx)
    l[:-1,:]+=(T[1:,:]-T[:-1,:])/(dx*dx)
    l[:,1:]+=(T[:,:-1]-T[:,1:])/(dy*dy)
    l[:,:-1]+=(T[:,1:]-T[:,:-1])/(dy*dy)
    return l


def thermal_arrays(graphite,cfg,override_power=None):
    h=cfg['heat'];pts,dx,dy=nodes(graphite,int(h['grid_n']))
    dt=float(h['dt_s']);steps=int(round(float(h['final_time_s'])/dt))
    if steps<1 or abs(steps*dt-h['final_time_s'])>1e-11:raise ValueError('final time not an integer number of steps')
    cap=graphite.density_kg_m3*h['c_p_J_kgK']*graphite.thickness_m
    diff=h['k_inplane_W_mK']/(graphite.density_kg_m3*h['c_p_J_kgK'])
    loss=h['h_loss_W_m2K']/cap
    stability=dt*(2*diff/(dx*dx)+2*diff/(dy*dy)+loss)
    if not (0<stability<=1.0):raise ValueError(f'explicit thermal stability restriction violated: {stability}')
    irradiance=gaussian_irradiance({},cfg,pts)
    if override_power is not None:
        irradiance*=float(override_power)/cfg['laser']['power_W'] if cfg['laser']['power_W'] else 0.0
    return {'pts':pts,'dx':dx,'dy':dy,'dt':dt,'steps':steps,'cap_areal':cap,'diff':diff,
            'loss_rate':loss,'heat_source_K_s':irradiance/cap,'irradiance_W_m2':irradiance,
            'effective_absorbed_W':float(np.sum(irradiance)*dx*dy), 'stability_factor':stability}


def simulate_thermal(graphite,cfg,override_power=None,store_history=False):
    a=thermal_arrays(graphite,cfg,override_power)
    h=cfg['heat']; laser=cfg['laser']; N=h['grid_n'];dT=np.zeros((N,N),float)
    checkpoints=[int(round(float(t)/a['dt'])) for t in h['checkpoint_times_s']]
    if any(i<1 or i>a['steps'] for i in checkpoints):raise ValueError('checkpoint outside simulation')
    out=[];times=[];energy=0.;absorbed=0.;loss_total=0.
    src=a['heat_source_K_s'].reshape(N,N)
    for i in range(a['steps']):
        active=laser['turn_on_s']<=i*a['dt']<laser['turn_off_s']
        supply=src if active else 0.0
        power_in=a['effective_absorbed_W'] if active else 0.
        power_loss=h['h_loss_W_m2K']*a['dx']*a['dy']*float(dT.sum())
        dT=dT+a['dt']*(a['diff']*lap_neumann(dT,a['dx'],a['dy'])-a['loss_rate']*dT+supply)
        absorbed+=a['dt']*power_in
        loss_total+=a['dt']*power_loss
        if i+1 in checkpoints:
            out.append(dT.ravel().copy());times.append((i+1)*a['dt'])
    energy=a['cap_areal']*a['dx']*a['dy']*dT.sum()
    residual=float((energy-(absorbed-loss_total))/max(abs(absorbed),1e-30))
    return {'times_s':np.array(times),'deltaT_checkpoints_K':np.array(out),
       'deltaT_final_K':dT.copy(),'thermal_energy_J':float(energy),
       'absorbed_energy_J':float(absorbed),'lost_energy_J':float(loss_total),
       'energy_balance_relative':residual,**a}


def coefficient_maps(q,magnet,graphite,pts,order):
    """Geometry-dependent C_parallel and C_perp, U=sum(C*chi(T))."""
    qq=np.asarray(q,float)
    orient=Rotation.from_rotvec(qq[3:]).as_matrix()
    xyz=pts@orient.T+np.array((qq[0],qq[1],qq[2]))
    if np.min(xyz[:,2])<=0:raise ValueError('plate intersects magnet-top plane')
    B=field_numpy(xyz,magnet,order=order)
    B_local=B@orient
    dV=graphite.side_x_m*graphite.side_y_m*graphite.thickness_m/len(pts)
    coeff=-dV/(2*MU0)
    return coeff*(B_local[:,0]**2+B_local[:,1]**2),coeff*B_local[:,2]**2


def _energy(q,magnet,graphite,pts,order,T_delta=None,beta_p=0.,beta_z=0.):
    cp,cz=coefficient_maps(q,magnet,graphite,pts,order)
    if T_delta is None:
        return np.sum(cp)*graphite.chi_parallel+np.sum(cz)*graphite.chi_perpendicular
    return np.dot(cp,graphite.chi_parallel+beta_p*T_delta)+np.dot(cz,graphite.chi_perpendicular+beta_z*T_delta)


def linearized_mechanics(magnet,graphite,cfg):
    heat=cfg['heat']; mechanic=cfg['mechanics'];pts,dx,dy=nodes(graphite,heat['grid_n'])
    order=int(mechanic['linearization_surface_order'])
    dq=np.array([mechanic['force_derivative_translation_m']]*3+[mechanic['force_derivative_angle_rad']]*3)
    def e(q):return _energy(q,magnet,graphite,pts,order)
    def dz_force(z):
        q=np.array([0.,0.,z,0.,0.,0.]);p=q.copy();m=q.copy();p[2]+=dq[2];m[2]-=dq[2]
        return -(e(p)-e(m))/(2*dq[2])-gravity_force(graphite)
    # Use the same plate grid in all thermal and mechanical terms, not the old Gauss-only quadrature.
    z0=brentq(dz_force,0.00036,0.00140,xtol=1e-12,rtol=1e-11)
    q0=np.array([0.,0.,z0,0.,0.,0.]);up=[];down=[]
    cp0,cz0=coefficient_maps(q0,magnet,graphite,pts,order)
    F0=np.empty(6);D=np.empty((len(pts),6));K=np.empty((6,6))
    e0=e(q0)
    for j in range(6):
        qp=q0.copy();qm=q0.copy();qp[j]+=dq[j];qm[j]-=dq[j]
        a,b=coefficient_maps(qp,magnet,graphite,pts,order),coefficient_maps(qm,magnet,graphite,pts,order)
        ep=graphite.chi_parallel*np.sum(a[0])+graphite.chi_perpendicular*np.sum(a[1]);
        em=graphite.chi_parallel*np.sum(b[0])+graphite.chi_perpendicular*np.sum(b[1]);
        F0[j]=-(ep-em)/(2*dq[j]);
        D[:,j]=-((a[0]-b[0])/(2*dq[j])*cfg['susceptibility']['dchi_parallel_dT_per_K']+
                 (a[1]-b[1])/(2*dq[j])*cfg['susceptibility']['dchi_perpendicular_dT_per_K'])
        K[j,j]=(ep-2*e0+em)/(dq[j]**2)
        for i in range(j):
            qi=q0.copy();qi[i]+=dq[i];qi[j]+=dq[j];epp=e(qi)
            qi=q0.copy();qi[i]+=dq[i];qi[j]-=dq[j];epm=e(qi)
            qi=q0.copy();qi[i]-=dq[i];qi[j]+=dq[j];emp=e(qi)
            qi=q0.copy();qi[i]-=dq[i];qi[j]-=dq[j];emm=e(qi)
            K[i,j]=K[j,i]=(epp-epm-emp+emm)/(4*dq[i]*dq[j])
    F0[2]-=gravity_force(graphite)
    mass=graphite.density_kg_m3*graphite.side_x_m*graphite.side_y_m*graphite.thickness_m
    Ix=mass*(graphite.side_y_m**2+graphite.thickness_m**2)/12
    Iy=mass*(graphite.side_x_m**2+graphite.thickness_m**2)/12
    Iz=mass*(graphite.side_x_m**2+graphite.side_y_m**2)/12
    inertias=np.array([mass,mass,mass,Ix,Iy,Iz])
    return {'q0':q0,'baseline_residual':F0,'K':K,'sensitivity':D,'mass_inertia':inertias,
            'pts':pts,'finite_difference_steps':dq,'magnetic_energy_J':e0,
            'eigenvalues_of_normalized_K_s2':np.linalg.eigvalsh(K/np.sqrt(np.outer(inertias,inertias)))}


def simulate_coupled(magnet,graphite,cfg, mech=None, override_power=None):
    mech=mech or linearized_mechanics(magnet,graphite,cfg)
    a=thermal_arrays(graphite,cfg,override_power);n=cfg['heat']['grid_n'];N=a['steps'];dt=a['dt']
    T=np.zeros((n,n),float); source=a['heat_source_K_s'].reshape(n,n)
    q=np.zeros(6);v=np.zeros(6);weights=np.asarray(mech['mass_inertia']);
    damping=np.array([cfg['mechanics']['damping_translation_N_s_m']]*3+
                     [cfg['mechanics']['damping_rotation_N_m_s_rad']]*3)
    checkpoints=set(int(round(t/dt)) for t in cfg['heat']['checkpoint_times_s'])
    out=[];series=[];power_abs=0.;energy_lost=0.
    for i in range(N):
        active=cfg['laser']['turn_on_s']<=i*dt<cfg['laser']['turn_off_s']
        pin=a['effective_absorbed_W'] if active else 0.
        ploss=cfg['heat']['h_loss_W_m2K']*a['dx']*a['dy']*float(T.sum());power_abs+=pin*dt;energy_lost+=ploss*dt
        T+=dt*(a['diff']*lap_neumann(T,a['dx'],a['dy'])-a['loss_rate']*T+(source if active else 0.))
        f=mech['sensitivity'].T@T.ravel()+mech['baseline_residual']-mech['K']@q-damping*v
        v+=dt*f/weights
        q+=dt*v
        if np.max(np.abs(q[:3]))>cfg['mechanics']['max_translation_m'] or np.max(np.abs(q[3:]))>cfg['mechanics']['max_angle_rad']:
            raise RuntimeError(f'out of linearization region step={i} {q}')
        if i+1 in checkpoints:
            tt=(i+1)*dt
            series.append({'time_s':tt,'position_m':(mech['q0'][:3]+q[:3]).tolist(),
                           'rotation_rad':q[3:].tolist(),'displacement_m':q[:3].tolist(),
                           'deltaT_mean_K':float(T.mean()),'deltaT_max_K':float(T.max()),
                           'thermal_force_N':(mech['sensitivity'][:,:3].T@T.ravel()).tolist(),
                           'thermal_torque_Nm':(mech['sensitivity'][:,3:].T@T.ravel()).tolist()})
            out.append(T.ravel().copy())
    cap=a['cap_areal']*a['dx']*a['dy'];energy=cap*T.sum()
    return {'checkpoints':series,'temperatures_K':np.array(out),'temperature_final_K':T,
            'absorbed_energy_J':power_abs,'lost_energy_J':energy_lost,'stored_energy_J':float(energy),
            'energy_balance_relative':float((energy-(power_abs-energy_lost))/max(power_abs,1e-30)),
            'equilibrium_m':float(mech['q0'][2]),'dof_endpoint':q.tolist(), 'mass_kg':float(weights[0]),
            'stability_factor':a['stability_factor'], 'laser_absorbed_while_on_W':a['effective_absorbed_W']}
