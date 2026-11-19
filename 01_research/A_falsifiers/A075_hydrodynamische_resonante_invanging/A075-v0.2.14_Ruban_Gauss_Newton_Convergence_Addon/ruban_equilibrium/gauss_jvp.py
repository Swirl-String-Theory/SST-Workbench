"""Analytic directional derivative of the independently checked Gauss field.

Mathematical base: Ruban regularized Biot--Savart + curvature-binormal,
fixed delta, fixed Lambda. Real D operator (no complex-step). This avoids
finite-difference directional derivatives changing at high N.
"""
from __future__ import annotations
import math
import numpy as np
from .core import derivative, GAMMA, DELTA
from .free_gauge_nk import axial_spin,InvalidCurve, GaugeSlice
from .independent_quadrature import local_coefficient
from .gauss_fast import shifted_gauss_nodes
try:
 from numba import njit
except ImportError:
 njit=None

if njit is not None:
 @njit(cache=True)
 def _sum_and_jvp(x,src,dl,h,hs,hdl,delta):
  nt=len(x);ns=len(src);v=np.zeros((nt,3));dv=np.zeros((nt,3));dd=delta*delta
  for i in range(nt):
   for j in range(ns):
    rx=x[i,0]-src[j,0];ry=x[i,1]-src[j,1];rz=x[i,2]-src[j,2]
    drx=h[i,0]-hs[j,0];dry=h[i,1]-hs[j,1];drz=h[i,2]-hs[j,2]
    D=rx*rx+ry*ry+rz*rz+dd
    coef=.5/(D*math.sqrt(D))
    rdot=rx*drx+ry*dry+rz*drz
    fac=-3*rdot/D
    ax=dl[j,1]*rz-dl[j,2]*ry
    ay=dl[j,2]*rx-dl[j,0]*rz
    az=dl[j,0]*ry-dl[j,1]*rx
    dax=hdl[j,1]*rz-hdl[j,2]*ry+dl[j,1]*drz-dl[j,2]*dry
    day=hdl[j,2]*rx-hdl[j,0]*rz+dl[j,2]*drx-dl[j,0]*drz
    daz=hdl[j,0]*ry-hdl[j,1]*rx+dl[j,0]*dry-dl[j,1]*drx
    v[i,0]+=coef*ax; v[i,1]+=coef*ay;v[i,2]+=coef*az
    dv[i,0]+=coef*(dax+fac*ax)
    dv[i,1]+=coef*(day+fac*ay)
    dv[i,2]+=coef*(daz+fac*az)
  return v,dv
else:
 _sum_and_jvp=None


def field_jvp(x, dx, *,order=4,delta=DELTA):
 x=np.asarray(x,float);dx=np.asarray(dx,float)
 if dx.shape!=x.shape:raise ValueError('JVP direction shape mismatch')
 d1=derivative(x);d2=derivative(x,2)
 h1=derivative(dx);h2=derivative(dx,2)
 speed=np.linalg.norm(d1,axis=1)
 if np.min(speed)<=1e-6:raise InvalidCurve('Degenerate filament')
 src,dl=shifted_gauss_nodes(x,order)
 hs,hdl=shifted_gauss_nodes(dx,order,geometry=False)
 if _sum_and_jvp is None:raise RuntimeError('Native numba required for analytic JVP')
 v,dv=_sum_and_jvp(x,src,dl,dx,hs,hdl,float(delta))
 local=local_coefficient(delta)
 aa=np.cross(d1,d2);daa=np.cross(h1,d2)+np.cross(d1,h2)
 speed3=speed**3
 v+=local*aa/speed3[:,None]
 dv+=local*(daa/speed3[:,None]-3*aa*(np.sum(d1*h1,axis=1)/speed**5)[:,None])
 return v,dv


def evaluate_and_jvp(gauge:GaugeSlice,y,direction,*,order=4,delta=DELTA,
                     max_displacement=.55):
 n=gauge.n
 z=gauge.coordinates(y)
 if np.max(np.linalg.norm(z-gauge.reference,axis=1))>max_displacement:
  raise InvalidCurve('Exceeded normal graph chart')
 dy=np.asarray(direction,float)
 if dy.shape!=y.shape:raise ValueError('direction size')
 dir_uv=dy[:-2].reshape(n,2)
 dz=dir_uv[:,0,None]*gauge.normal1+dir_uv[:,1,None]*gauge.normal2
 x1=derivative(z);x2=derivative(z,2);h1=derivative(dz)
 sp=np.linalg.norm(x1,axis=1)
 if sp.min()<1e-6:raise InvalidCurve('Degenerate speed')
 t=x1/sp[:,None];dsp=np.sum(t*h1,axis=1)
 dt=(h1-t*dsp[:,None])/sp[:,None]
 v,dv=field_jvp(z,dz,order=order,delta=delta)
 u,om=y[-2:]*GAMMA;du,dom=dy[-2:]*GAMMA
 ez=np.array([0.,0.,1.]);spin=axial_spin(z)
 w=v-u*ez-om*spin
 dw=dv-du*ez-dom*spin-om*axial_spin(dz)
 wt=np.sum(w*t,axis=1)
 dwt=np.sum(dw*t,axis=1)+np.sum(w*dt,axis=1)
 g=w-wt[:,None]*t
 dg=dw-dwt[:,None]*t-wt[:,None]*dt
 mean=np.mean(sp);dmean=np.mean(dsp)
 fac=np.sqrt(sp/mean)
 dfac=fac*.5*(dsp/sp-dmean/mean)
 com=np.stack([np.sum(g*gauge.normal1,axis=1),np.sum(g*gauge.normal2,axis=1)],axis=1)
 dcom=np.stack([np.sum(dg*gauge.normal1,axis=1),np.sum(dg*gauge.normal2,axis=1)],axis=1)
 F=np.r_[(com*fac[:,None]/GAMMA).ravel(),gauge.phase(y)]
 Jv=np.r_[((dcom*fac[:,None]+com*dfac[:,None])/GAMMA).ravel(),gauge.phase(dy)]
 eps=float(np.sqrt(np.sum(sp*np.sum(g*g,axis=1))/np.sum(sp))/GAMMA)
 return F,Jv,{'epsilon':eps,'U':float(u),'Omega':float(om),'gauge_norm':float(np.linalg.norm(gauge.phase(y))),
              'max_edge_over_delta':float(np.max(np.linalg.norm(np.roll(z,-1,axis=0)-z,axis=1))/delta)}
