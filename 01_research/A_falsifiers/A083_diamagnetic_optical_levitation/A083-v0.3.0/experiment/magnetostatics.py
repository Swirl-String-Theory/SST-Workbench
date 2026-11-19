"""A083 finite cuboid checkerboard field: exact surface-charge physics, quadrature approximation.

External B of constant-Mz cuboids: B(r)=Br/(4*pi) * sum_face_sign integral_A
(r-r')/|r-r'|^3 dA. No SST parameters enter. Units: B=T, r=m, Br=T.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from numpy.polynomial.legendre import leggauss

@dataclass(frozen=True)
class Magnet:
    side_m: float=0.003
    gap_m: float=0.0001
    thickness_m: float=0.002
    remanence_T: float=1.2
    lattice_side: int=2
    pole_inverted: bool=False

@dataclass(frozen=True)
class Graphite:
    side_x_m: float=0.002
    side_y_m: float=0.002
    thickness_m: float=0.00005
    density_kg_m3: float=2200.0
    chi_parallel: float=-8.5e-5
    chi_perpendicular: float=-4.5e-4


def magnetic_face_nodes(m: Magnet, order: int):
    if not (m.side_m>0 and m.thickness_m>0 and order>=2 and m.lattice_side>=1):
        raise ValueError('invalid geometry/quadrature')
    xi,wi=leggauss(order)
    n=m.lattice_side; pitch=m.side_m+m.gap_m
    offsets=(np.arange(n)-(n-1)/2)*pitch
    u=xi*m.side_m/2; w=wi*m.side_m/2
    uu,vv=np.meshgrid(u,u,indexing='ij'); wa,wb=np.meshgrid(w,w,indexing='ij')
    weights=(wa*wb).ravel()
    centers=[];charges=[];ws=[]
    for i,x in enumerate(offsets):
      for j,y in enumerate(offsets):
        sign=(-1 if m.pole_inverted else 1)*(1 if (i+j)%2==0 else -1)
        for zz,face_sign in ((0.0,+1),(-m.thickness_m,-1)):
            pts=np.column_stack([x+uu.ravel(), y+vv.ravel(), np.full(uu.size,zz)])
            centers.append(pts)
            charges.append(np.full(len(pts),sign*face_sign,dtype=np.float64))
            ws.append(weights)
    return np.concatenate(centers),np.concatenate(charges)*np.concatenate(ws)


def field_numpy(points, m: Magnet, order: int=12, chunk: int=96):
    r=np.asarray(points,dtype=np.float64)
    shape=r.shape
    if shape[-1]!=3 or not np.isfinite(r).all(): raise ValueError('points must be finite (...,3)')
    src,weights=magnetic_face_nodes(m,order)
    coords=r.reshape(-1,3);out=np.empty_like(coords)
    for start in range(0,len(coords),chunk):
      delta=coords[start:start+chunk,None,:]-src[None,:,:]
      q=np.einsum('ijk,ijk->ij',delta,delta)
      if np.any(q<=0):raise ValueError('point on a magnet face integration node')
      factor=(weights[None,:]*np.power(q,-1.5))[:,:,None]
      out[start:start+chunk]=(m.remanence_T/(4*np.pi))*np.einsum('ijk->ik',delta*factor)
    return out.reshape(shape)


def plate_nodes(g: Graphite, order: int=5):
    xi,wi=leggauss(order)
    x=xi*g.side_x_m/2; y=xi*g.side_y_m/2
    u,v=np.meshgrid(x,y,indexing='ij'); p,q=np.meshgrid(wi*g.side_x_m/2,wi*g.side_y_m/2,indexing='ij')
    return np.column_stack((u.ravel(),v.ravel(),np.zeros(u.size))), (p*q).ravel()*g.thickness_m


def mag_potential(center_xyz,mag:Magnet,g:Graphite,order:int=12,plate_order:int=5,mu0:float=1.25663706127e-6):
    # thin-plate quadrature at central z: z-direction midpoint error O(t^2); validated against subdivided slices separately
    centers,weight=plate_nodes(g,plate_order)
    centers=centers+np.asarray(center_xyz,dtype=np.float64)
    B=field_numpy(centers,mag,order=order)
    ch=np.array([g.chi_parallel,g.chi_parallel,g.chi_perpendicular])
    return -float(np.dot(weight,np.einsum('ij,j,ij->i',B,ch,B)))/(2*mu0)


def total_potential(z,mag,g,order=12,plate_order=5,g_acc=9.80665,mu0=1.25663706127e-6):
    return mag_potential((0.,0.,z),mag,g,order,plate_order,mu0) + g.side_x_m*g.side_y_m*g.thickness_m*g.density_kg_m3*g_acc*z


def lift_force(z,mag,g,order=12,plate_order=5,dz=1e-6,mu0=1.25663706127e-6):
    if z<=dz:raise ValueError('z must be above dz')
    up=mag_potential((0.,0.,z+dz),mag,g,order,plate_order,mu0)
    dn=mag_potential((0.,0.,z-dz),mag,g,order,plate_order,mu0)
    return -(up-dn)/(2*dz)


def gravity_force(g:Graphite,g_acc=9.80665):
    return g.side_x_m*g.side_y_m*g.thickness_m*g.density_kg_m3*g_acc


def scan_lift(mag,g,heights,order=12,plate_order=5,dz=1e-6,mu0=1.25663706127e-6,g_acc=9.80665):
    grav=gravity_force(g,g_acc)
    f=np.array([lift_force(float(z),mag,g,order,plate_order,dz,mu0) for z in heights])
    return {'height_m':np.asarray(heights), 'force_N':f, 'weight_N':grav,'net_N':f-grav}


def find_equilibria(height,net_force):
    h=np.asarray(height); f=np.asarray(net_force)
    roots=[]
    for i in range(len(h)-1):
      if f[i]*f[i+1]<0:
        z=h[i]+(h[i+1]-h[i])*f[i]/(f[i]-f[i+1])
        slope=(f[i+1]-f[i])/(h[i+1]-h[i])
        roots.append({'z_m':float(z),'vertical_stable':bool(slope<0),'local_slope_N_m':float(slope)})
    return roots


def config_objects(cfg):
    m=cfg['magnet'];g=cfg['graphite']
    return Magnet(m['side_m'],m['gap_m'],m['thickness_m'],m['remanence_T'],m['lattice_side']),Graphite(g['side_x_m'],g['side_y_m'],g['thickness_m'],g['density_kg_m3'],g['chi_parallel'],g['chi_perpendicular'])
