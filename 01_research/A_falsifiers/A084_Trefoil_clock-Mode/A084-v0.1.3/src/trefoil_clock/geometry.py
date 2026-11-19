"""Alpha-blind exact analytic Ruban T(2,3) geometry and smooth finite-core rasterization.
The filament parameter B0=77/500 is a GEOMETRIC minor radius; delta=0.05 in
Ruban's paper is a FILAMENT regularization, not a resolved Euler core radius.
"""
from __future__ import annotations
import numpy as np
from scipy.ndimage import gaussian_filter

def ruban(t, b=77/500, R=1.0, amplitude=0., mode=2, phase=0.):
    t=np.asarray(t, dtype=float)
    rb=R+b*np.sin(3*t)
    xyz=np.stack([rb*np.cos(2*t), rb*np.sin(2*t), b*np.cos(3*t)],axis=-1)
    if amplitude:
        n=np.stack([np.cos(2*t),np.sin(2*t),np.zeros_like(t)],axis=-1)
        z=np.zeros_like(xyz);z[:,2]=1.0
        xyz=xyz+amplitude*(np.cos(mode*t+phase)[:,None]*n+
                             np.sin(mode*t+phase)[:,None]*z)/np.sqrt(2.)
    return xyz

def curve_properties(b=77/500,R=1.):
    from scipy.integrate import quad
    def speed(t):
        dr=np.array([3*b*np.cos(3*t),0.,-3*b*np.sin(3*t)])
        r=R+b*np.sin(3*t)
        return np.sqrt(dr[0]**2+(2*r)**2+dr[2]**2)
    length=quad(speed,0,2*np.pi,epsabs=1e-11)[0]
    return {"length":float(length),"paired_chord":2*b,"tube_radius_upper_bound":float(b),
            "ropelength_lower_bound":float(length/(2*b)),"R0":R,"B0":b}

def centerline_vorticity(N,L,core_radius,Gamma=2*np.pi,b=77/500,R=1.,
                          amplitude=0.,mode=2,phase=0.):
    """Rasterize 3D line distribution with trilinear mass deposition, then Gaussian smooth.
    Convolve vector tangent ds with a normalized mollifier, return vorticity in 1/s.
    Mean-zero closed curve; downstream spectral Leray projection enforces solenoidality.
    Core is Gaussian width sigma in physical units, not a hard tube boundary.
    """
    h=L/N
    p=curve_properties(b,R)
    ns=int(max(512,8*np.ceil(p['length']/h)))
    ts=np.arange(ns)*2*np.pi/ns
    verts=ruban(ts,b,R,amplitude,mode,phase)
    following=np.roll(verts,-1,axis=0)
    mid=.5*(verts+following)
    dl=following-verts
    grid=np.zeros((3,N,N,N),dtype=np.float64)
    coordinate=(mid+L/2)/h
    indexes=np.floor(coordinate).astype(np.int64)
    frac=coordinate-indexes
    for dx in (0,1):
      wx=frac[:,0] if dx else (1-frac[:,0])
      ix=(indexes[:,0]+dx)%N
      for dy in (0,1):
        wy=frac[:,1] if dy else (1-frac[:,1])
        iy=(indexes[:,1]+dy)%N
        for dz in (0,1):
          wz=frac[:,2] if dz else (1-frac[:,2])
          iz=(indexes[:,2]+dz)%N
          weight=Gamma*wx*wy*wz/h**3
          for c in range(3):
            np.add.at(grid[c],(ix,iy,iz),weight*dl[:,c])
    for c in range(3):
      grid[c]=gaussian_filter(grid[c],core_radius/h,mode='wrap',truncate=4.0)
    return grid

def background_velocity(N,L,amplitude=0.,turns=1,uniform=(0.,0.,0.)):
    h=L/N
    y=-L/2+(np.arange(N)+.5)*h
    v=np.zeros((3,N,N,N),float)
    v[0]=amplitude*np.sin(2*np.pi*turns*y/L)[None,:,None]
    for i in range(3):v[i]+=uniform[i]
    return v
