"""Conservative polygonal-link topology gates; NOT a Milnor invariant solver.

Only robust integer pairwise linking via signed crossings and a sufficient
small-ambient-isotopy certificate are emitted. Milnor mu_123 remains UNRESOLVED.
"""
from __future__ import annotations
import itertools
import math
import numpy as np
from scipy.spatial import cKDTree


def _basis(direction):
    z=np.asarray(direction,dtype=float);z/=np.linalg.norm(z)
    axis=np.eye(3)[np.argmin(np.abs(z))]
    x=axis-np.dot(axis,z)*z;x/=np.linalg.norm(x)
    return np.stack((x,np.cross(z,x),z),axis=1)

PROJECTIONS=((1.,2.,3.),(1.,-1.6,2.9),(-2.3,1.1,2.0),(2.4,1.7,-1.3))


def _all_crossings(a,b,unit,identical=False):
    """Regular xy projection crossing signs for closed oriented PL polygons.

    Counts over/under signed crossings. Degeneracy results in an explicit BLOCK.
    Returns signed crossing sum and number of self crossings (when identical).
    """
    Q=_basis(unit)
    aa=np.asarray(a)@Q;bb=np.asarray(b)@Q
    a0=aa;a1=np.roll(aa,-1,axis=0)
    b0=bb;b1=np.roll(bb,-1,axis=0)
    A=(a0+a1)/2;B=(b0+b1)/2
    da=a1-a0;db=b1-b0
    ra=np.linalg.norm(da[:,:2],axis=1)*.5
    rb=np.linalg.norm(db[:,:2],axis=1)*.5
    tree=cKDTree(B[:,:2]);search_radius=float(ra.max()+rb.max()+1e-12)
    total=0;ncr=0
    def cross2(x,y):return x[0]*y[1]-x[1]*y[0]
    for i,neighbors in enumerate(tree.query_ball_point(A[:,:2],r=search_radius)):
        for j in neighbors:
            if identical:
                if j<=i:continue
                if j==(i+1)%len(a) or (j+1)%len(a)==i:continue
            if np.linalg.norm(A[i,:2]-B[j,:2])>ra[i]+rb[j]+1e-12:continue
            den=cross2(da[i,:2],db[j,:2])
            if abs(den)<1e-13:
                # Degenerate near-parallel coincident projections cannot be certified.
                if (np.linalg.norm(a0[i,:2]-b0[j,:2])<1e-10):
                    raise ValueError('AMBIGUOUS_PROJECTION_OVERLAP')
                continue
            r=b0[j,:2]-a0[i,:2]
            t=cross2(r,db[j,:2])/den
            u=cross2(r,da[i,:2])/den
            if not (0<=t<=1 and 0<=u<=1):continue
            if min(t,1-t,u,1-u)<1e-8:raise ValueError('PROJECTION_VERTEX_CROSSING')
            height=a0[i,2]+t*da[i,2]-b0[j,2]-u*db[j,2]
            if abs(height)<1e-10:raise ValueError('3D_POLYGON_INTERSECTION_OR_DEPTH_DEGENERACY')
            total+=1 if den*height>0 else -1
            ncr+=1
    return int(total),int(ncr)


def pairwise_linking(parts):
    out=[]
    for unit in PROJECTIONS:
        d={'projection':list(unit),'pairwise':[],'individual_self_crossings':[]}
        for i,j in itertools.combinations(range(3),2):
            try:
                twice,count=_all_crossings(parts[i],parts[j],unit)
                lk=twice/2
                d['pairwise'].append({'components':[i,j],'linking':lk,'crossings':count,'integer_certified_for_regular_polygon_projection':lk==round(lk)})
            except ValueError as exc:d['pairwise'].append({'components':[i,j],'error':str(exc)})
        for p in parts:
            try:_,c=_all_crossings(p,p,unit,True);d['individual_self_crossings'].append(c)
            except ValueError:d['individual_self_crossings'].append(None)
        out.append(d)
    valid=[d for d in out if all('linking' in p and p['integer_certified_for_regular_polygon_projection'] for p in d['pairwise'])]
    if not valid:
        return {'status':'BLOCKED_DEGENERATE_PROJECTIONS','pairwise_integer_linking':None,
                'milnor_mu123':'UNRESOLVED','projections':out}
    tuples=[tuple(p['linking'] for p in d['pairwise']) for d in valid]
    consistent=len(set(tuples))==1
    return {'status':'NUMERICALLY_CONSISTENT_PAIRWISE_INTEGER_LINKING' if consistent else 'BLOCKED_DISAGREEMENT',
            'pairwise_integer_linking':list(tuples[0]) if consistent else None,
            'all_components_unknot_via_zero_self_crossings':[any(d['individual_self_crossings'][i]==0 for d in out) for i in range(3)],
            'projections':out,'milnor_mu123':'UNRESOLVED',
            'full_borromean_isotopy':'UNRESOLVED',
            'note':'Pairwise linking zero and unknotted components do not imply Borromean; exact triple invariant is required.'}


def _segment_distance(a,b,c,d):
    """Exact shortest distance between two finite 3D line segments (floating point)."""
    u=b-a;v=d-c;w=a-c
    A=float(u@u);B=float(u@v);C=float(v@v);D=float(u@w);E=float(v@w)
    den=A*C-B*B
    if A<1e-25 or C<1e-25:raise ValueError('DEGENERATE_SEGMENT')
    if den<1e-20:
        s=0.;t=np.clip(E/C,0,1)
    else:
        s=np.clip((B*E-C*D)/den,0,1)
        t=np.clip((B*s+E)/C,0,1)
    s=np.clip((B*t-D)/A,0,1)
    t=np.clip((B*s+E)/C,0,1)
    return float(np.linalg.norm(w+s*u-t*v))


def clearance_nonadjacent(parts,max_edges=400):
    """Conservative source-polygon global edge-clearance via actual segment distances.

    Refuse exact-source clearance for huge source polylines rather than silently
    decimating them. For sparse FLAT/BALANCED this is fully evaluated.
    """
    nsum=sum(len(x) for x in parts)
    if nsum>max_edges:
        return {'status':'UNRESOLVED_TOO_MANY_SOURCE_EDGES','edges':nsum,'limit':max_edges,
                'certified_min_distance':None}
    edges=[]
    for ci,pts in enumerate(parts):
        for j,a in enumerate(pts):
            edges.append((ci,j,np.asarray(a),np.asarray(pts[(j+1)%len(pts)]),len(pts)))
    best=float('inf')
    for i, x in enumerate(edges):
        for y in edges[i+1:]:
            if x[0]==y[0] and (x[1]==y[1] or (x[1]+1)%x[4]==y[1] or (y[1]+1)%x[4]==x[1]):continue
            dij=_segment_distance(x[2],x[3],y[2],y[3]);best=min(best,dij)
    return {'status':'POLYGON_EDGE_SEPARATION_COMPUTED','edges':nsum,
            'certified_min_distance':best,'positive_with_margin':best>1e-10}


def conservative_isotopy(original,new,clearance):
    """Sufficient, restrictive straight-line PL isotopy bound.

    Every corresponding polygon vertex moves at most delta. Each segment
    remains inside a delta-neighborhood of original; all nonadjacent pairs
    remain disjoint if d_min>2delta. Adjacent edges remain nonparallel when
    the cross-product lower bound is positive, avoiding overlaps/collapse.
    """
    d=clearance.get('certified_min_distance')
    if d is None or d<1e-12:return {'status':'UNRESOLVED_NO_EXACT_SOURCE_CLEARANCE'}
    if [len(x) for x in original]!=[len(y) for y in new]:return {'status':'BLOCKED_DIFFERENT_VERTEX_COUNTS'}
    delta=max(float(np.linalg.norm(x-y,axis=1).max()) for x,y in zip(original,new))
    shortest=min(float(np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1).min()) for x in original)
    # Adjacent edges cannot reverse direction or overlap if the cross product
    # remains bounded away from zero along the linear homotopy.
    margins=[]
    for x in original:
        first=x-np.roll(x,1,axis=0);second=np.roll(x,-1,axis=0)-x
        lhs=np.linalg.norm(np.cross(first,second),axis=1)
        bound=2*delta*(np.linalg.norm(first,axis=1)+np.linalg.norm(second,axis=1))+4*delta**2
        margins.extend((lhs-bound).tolist())
    status='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND' if (2*delta<d and delta<shortest/4 and min(margins)>1e-10) else 'UNRESOLVED_DEFORMATION_MARGIN'
    return {'status':status,'max_original_vertex_displacement':delta,
            'clearance_source':d,'d_minus_2delta':d-2*delta,'shortest_original_edge':shortest,
            'minimum_adjacent_cross_margin':min(margins),
            'note':'If sufficient, preserves the original PL link type but cannot establish which link type original was.'}
