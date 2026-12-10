"""Polygon-to-diagram projection. Reject unresolved crossings, never infer knot identity."""
import numpy as np
from .khovanov import Diagram, compute
from collections import Counter

DIRECTIONS=((1,2,3),(2,-3,5),(5,4,-2))

def diagram_from_curves(curves,direction,tol=1e-8,max_crossings=10):
    p=[np.asarray(c,dtype=float) for c in curves]
    if not p or any(c.ndim!=2 or c.shape[1]!=3 or len(c)<3 or not np.isfinite(c).all() for c in p): raise ValueError('invalid curves')
    pts=np.concatenate(p); center=pts.mean(0); scale=np.linalg.norm(pts-center,axis=1).max()
    if scale<=0: raise ValueError('zero scale')
    p=[(c-center)/scale for c in p]; z=np.asarray(direction,dtype=float); z/=np.linalg.norm(z)
    x=np.cross(z,np.eye(3)[np.argmin(abs(z))]); x/=np.linalg.norm(x); y=np.cross(z,x)
    p=[c@np.stack([x,y,z],axis=1) for c in p]
    segments=[(i,k,a,c[(k+1)%len(c)]) for i,c in enumerate(p) for k,a in enumerate(c)]
    hits=[[] for c in p]; signs=[]; lk=Counter(); points=[]; min_gap=float('inf')
    for i,k,a,b in segments:
        if np.linalg.norm((b-a)[:2])<=tol: raise ValueError('degenerate projected segment')
    for s,(i,k,a,b) in enumerate(segments):
        u=b-a
        for j,l,c,d in segments[s+1:]:
            if i==j and ((k-l)%len(p[i]) in (0,1,len(p[i])-1)): continue
            v=d-c
            if np.any(np.maximum(np.minimum(a[:2],b[:2]),np.minimum(c[:2],d[:2]))>np.minimum(np.maximum(a[:2],b[:2]),np.maximum(c[:2],d[:2]))+tol): continue
            det=u[0]*v[1]-u[1]*v[0]; w=c-a
            if abs(det)<=tol*np.linalg.norm(u[:2])*np.linalg.norm(v[:2]):
                # conservative rejection of nearly parallel overlapping bounding boxes
                if abs(w[0]*u[1]-w[1]*u[0])<=tol*np.linalg.norm(u[:2]): raise ValueError('collinear projection')
                continue
            t=(w[0]*v[1]-w[1]*v[0])/det; r=(w[0]*u[1]-w[1]*u[0])/det
            if not (-tol<=t<=1+tol and -tol<=r<=1+tol): continue
            if not (tol<t<1-tol and tol<r<1-tol): raise ValueError('crossing at projected vertex')
            h=(a+t*u-c-r*v)[2]; min_gap=min(min_gap,abs(h))
            if abs(h)<=tol: raise ValueError('unresolved depth or intersection')
            xy=(a+t*u)[:2]
            if any(np.linalg.norm(xy-q)<=tol for q in points): raise ValueError('triple crossing')
            points.append(xy)
            if len(signs)>=max_crossings: raise ValueError('crossing budget exceeded')
            a0,b0,c0,d0=range(4*len(signs),4*len(signs)+4)
            positive=(det<0) if h>0 else (det>0)
            sign=1 if positive else -1; signs.append(sign)
            over=(a0,c0); under=(b0,d0) if positive else (d0,b0)
            hits[i].append((k+t,*(over if h>0 else under)))
            hits[j].append((l+r,*(under if h>0 else over)))
            if i!=j: lk[i,j]+=sign
    edges=[]; free=0
    for h in hits:
        h.sort()
        if not h: free+=1; continue
        for k,(_,incoming,outgoing) in enumerate(h): edges.append((outgoing,h[(k+1)%len(h)][1]))
    if any(v%2 for v in lk.values()): raise ValueError('noninteger linking number')
    return Diagram(tuple(signs),tuple(edges),free), {'crossings':len(signs),'linking':{f'{i},{j}':lk[i,j]//2 for i in range(len(p)) for j in range(i+1,len(p))},'min_projected_depth_gap_normalized':None if not np.isfinite(min_gap) else min_gap}

def analyze_curves(curves,directions=DIRECTIONS):
    results=[]; rejected=[]
    for d in directions:
        try:
            diagram,info=diagram_from_curves(curves,d); results.append({'direction':list(d),**info,**compute(diagram)})
        except (ValueError,ArithmeticError) as e: rejected.append({'direction':list(d),'reason':str(e)})
    agreement=len(results)>=2 and all(r['kh']==results[0]['kh'] and r['linking']==results[0]['linking'] for r in results)
    return {'status':'PASS' if agreement else 'UNRESOLVED','projections':results,'rejected':rejected,'kh':results[0]['kh'] if agreement else None}
