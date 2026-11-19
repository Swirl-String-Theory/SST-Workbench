"""Diagnostic isovortical 2-parameter energy variation (NOT a certified M/K/G closure).
Given physically identified divergence-free displacement modes xi_i, compute
 M_ij=rho integral xi_i.xi_j (kg), G_ij=rho integral omega.(xi_i x xi_j)
 (kg/s, candidate symplectic 2-form), and K^H_ij from second variation of
 unaugmented Euler kinetic energy (kg/s^2).  For a free moving knot H_aug,
 not H, is required; output status refuses to identify K^H as physical stiffness.
"""
from __future__ import annotations
import numpy as np

def diagnostic_mkg(s,u,xi,rho=1.):
    if len(xi)!=2:raise ValueError('two physical displacement fields are required')
    xi=[s.project(z) for z in xi]
    h3=s.h**3
    om=s.curl(u)
    domega=[s.curl(s.cross(x,om)) for x in xi]
    dvel=[s.from_vorticity(w) for w in domega]
    M=np.zeros((2,2));G=np.zeros((2,2));Kh=np.zeros((2,2))
    for i in range(2):
      for j in range(2):
        M[i,j]=rho*h3*np.sum(xi[i]*xi[j])
        G[i,j]=rho*h3*np.sum(om*s.cross(xi[i],xi[j]))
        d2om=.5*(s.curl(s.cross(xi[i],domega[j]))+s.curl(s.cross(xi[j],domega[i])))
        d2u=s.from_vorticity(d2om)
        Kh[i,j]=rho*h3*(np.sum(dvel[i]*dvel[j])+np.sum(u*d2u))
    return {'status':'DIAGNOSTIC_ONLY_NOT_MKG_EXPLANATION',
        'M_kg':M.tolist(),'G_candidate_kg_per_s':G.tolist(),
        'K_unaugmented_Hessian_N_per_m':Kh.tolist(),
        'positive_M':bool(np.linalg.eigvalsh(M).min()>0),
        'M_symmetry_error':float(np.linalg.norm(M-M.T)),
        'K_symmetry_error':float(np.linalg.norm(Kh-Kh.T)),
        'G_antisymmetry_error':float(np.linalg.norm(G+G.T)),
        'warning': 'Unaugmented energy Hessian is not constrained stiffness, symplectic G may require frame/gauge terms; xi must be certified same intrinsic modes and base relatively stationary.'}

def exploratory_xi(s,u,scale):
    """Toy divergence-free displacement basis; NEVER claimed to match a trefoil eigenmode."""
    om=s.curl(u)
    wmag=np.sqrt(np.sum(om**2,axis=0))
    f=wmag/max(float(wmag.max()),1e-30)
    a=np.zeros_like(u);b=np.zeros_like(u)
    a[2]=f;b[0]=f
    return [s.project(scale*s.curl(a)),s.project(scale*s.curl(b))]
