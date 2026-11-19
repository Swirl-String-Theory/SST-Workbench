"""New geometry *candidate* via optimization of source control vertices.

Unlike simple resampling, vertices move under a stated variational smoother.
No independent source information is invented and no physical minimizer is claimed.
Topology is preserved only on a conservative PL isotopy gate.
"""
from __future__ import annotations
import numpy as np
from scipy.linalg import solve
from scipy.interpolate import CubicSpline
from .topology_borromean import clearance_nonadjacent,conservative_isotopy
from .filaments import resample


def smoothed_controls(parts,strength=0.001):
    """Minimize ||p-p0||_2^2 + strength ||D2 p||_2^2 by exact normal equations.

    D2 is the periodic second-difference on the *original source controls*.
    A nonzero strength changes the geometry: this is variational modeling,
    not an increase of independent geometric source resolution.
    """
    if strength<0:raise ValueError('strength must be nonnegative')
    out=[]
    for q in parts:
        n=len(q);D=np.roll(np.eye(n),1,axis=1)-2*np.eye(n)+np.roll(np.eye(n),-1,axis=1)
        x=solve(np.eye(n)+strength*D.T@D,q,assume_a='pos')
        out.append(x)
    return out


def periodic_cubic(parts,n):
    """Smooth C2 candidate derived from source/model controls; not measured data."""
    curves=[]
    for pts in parts:
        q=np.vstack([pts,pts[:1]]);ch=np.linalg.norm(np.diff(q,axis=0),axis=1)
        if min(ch)<1e-13:raise ValueError('degenerate polygon')
        s=np.insert(np.cumsum(ch),0,0);s/=s[-1]
        curves.append(CubicSpline(s,q,bc_type='periodic')(np.arange(n)/n))
    return curves


def refine_geometry(parts,strength=.001,output_points=512):
    """Returns optimized original-resolution controls AND optional dense smooth model.

    The small polygon deformation may admit a conservative PL isotopy proof.
    The cubic reconstruction is separately unqualified unless an independent
    smooth isotopy proof is provided (not implemented here).
    """
    if output_points<16:raise ValueError('need >=16 output points')
    base=clearance_nonadjacent(parts)
    if base['status']=='UNRESOLVED_TOO_MANY_SOURCE_EDGES':
        # Fail early. Never construct an O(N^3) dense matrix for uncertified links.
        # Preserve raw controls; a separate smooth curve is only an unaudited model.
        trial=[x.copy() for x in parts]
        output=periodic_cubic(trial,output_points)
        return {'controls':trial,'smooth_candidate':output,
                'dense_control_polygon':[resample(x,output_points) for x in trial],
                'audit':{'requested_strength':strength,'applied_strength':0.,
                         'max_source_control_displacement':0.,
                         'original_vs_cubic_dense_max_distance':None,
                         'source_edges':sum(len(p) for p in parts),
                         'smooth_candidate_is_independent_source':False,
                         'smooth_candidate_status':'MODEL_RECONSTRUCTION_UNCERTIFIED',
                         'control_polygon_isotopy':{'status':'UNRESOLVED_NO_EXACT_SOURCE_CLEARANCE'},
                         'source_polygon_clearance':base,
                         'model_functional':'NOT_OPTIMIZED_SOURCE_CLEARANCE_GATE',
                         'model_status':'REFINEMENT_BLOCKED_SOURCE_CLEARANCE_UNVERIFIED'}}
    trial=smoothed_controls(parts,strength)
    certification=conservative_isotopy(parts,trial,base)
    # Independently test a constrained admissible step in control space.
    applied_strength=strength
    if certification['status']!='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND':
        for scale in (.5,.25,.125,.0625,.03125,.015625):
            s=strength*scale;t=smoothed_controls(parts,s)
            c=conservative_isotopy(parts,t,base)
            if c['status']=='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND':
                trial=t;certification=c;applied_strength=s;break
    if certification['status']!='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND':
        trial=[x.copy() for x in parts]
        certification=conservative_isotopy(parts,trial,base)
        applied_strength=0.
    # The analytic smooth candidate is intentionally not admitted as a
    # topology-preserving geometry until its own homotopy can be certified.
    dense_smooth=periodic_cubic(trial,output_points)
    dense_polygon=[resample(p,output_points) for p in trial]
    deviation=max(float(np.linalg.norm(x-y,axis=1).max()) for x,y in zip(dense_polygon,dense_smooth))
    changed=max(float(np.linalg.norm(x-y,axis=1).max()) for x,y in zip(trial,parts))
    return {
        'controls':trial, 'smooth_candidate':dense_smooth, 'dense_control_polygon':dense_polygon,
        'audit':{'requested_strength':strength,'applied_strength':applied_strength,
          'max_source_control_displacement':changed,
          'original_vs_cubic_dense_max_distance':deviation,
          'source_edges':sum(len(p) for p in parts),
          'smooth_candidate_is_independent_source':False,
          'smooth_candidate_status':'MODEL_RECONSTRUCTION_UNCERTIFIED',
          'control_polygon_isotopy':certification,
          'source_polygon_clearance':base,
          'model_functional':'sum ||p_i-p0_i||^2 + alpha sum ||p_{i-1}-2p_i+p_{i+1}||^2',
          'model_status':'NEW_OPTIMIZED_CONTROL_POLYGON_NOT_INDEPENDENT_EMPIRICAL_SOURCE'}}
