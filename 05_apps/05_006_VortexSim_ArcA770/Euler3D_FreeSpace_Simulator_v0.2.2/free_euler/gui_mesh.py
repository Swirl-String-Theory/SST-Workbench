"""Bishop-style parallel-transport mesh used ONLY for displaying reference geometry."""
from __future__ import annotations
import numpy as np
from .geometry import resample_closed

PALETTE=np.array([[0.17,0.77,0.96],[0.31,0.94,0.60],[0.75,0.50,0.99],
                  [1.00,0.66,0.34]],dtype=np.float32)

def _unit(v):
    return v/max(np.linalg.norm(v),1e-13)

def _rotate(v,axis,angle):
    a=_unit(axis)
    return v*np.cos(angle)+np.cross(a,v)*np.sin(angle)+a*np.dot(a,v)*(1-np.cos(angle))

def frames(points):
    """Orthogonal reference framing; distributes polygonal closing holonomy."""
    p=np.asarray(points,dtype=np.float64)
    n=len(p)
    if n<8:raise ValueError('Need >=8 curve points')
    tan=np.roll(p,-1,axis=0)-np.roll(p,1,axis=0)
    norms=np.linalg.norm(tan,axis=1)
    if np.any(norms<1e-12):raise ValueError('Degenerate curve tangent')
    tan/=norms[:,None]
    normals=np.empty_like(tan)
    ref=np.array([0.,0.,1.]) if abs(tan[0,2])<.85 else np.array([1.,0.,0.])
    normals[0]=_unit(np.cross(tan[0],ref))
    for i in range(1,n):
        t0,t1=tan[i-1],tan[i]
        ax=np.cross(t0,t1);sz=np.linalg.norm(ax)
        candidate=normals[i-1].copy()
        if sz>1e-12:candidate=_rotate(candidate,ax,np.arctan2(sz,np.dot(t0,t1)))
        candidate-=np.dot(candidate,t1)*t1
        normals[i]=_unit(candidate)
    ax=np.cross(tan[-1],tan[0]);sz=np.linalg.norm(ax)
    closed=normals[-1].copy()
    if sz>1e-12:closed=_rotate(closed,ax,np.arctan2(sz,np.dot(tan[-1],tan[0])))
    # phase rotating endpoint normal to initial normal
    ph=np.arctan2(np.dot(tan[0],np.cross(closed,normals[0])),np.dot(closed,normals[0]))
    for i in range(1,n):normals[i]=_rotate(normals[i],tan[i],ph*i/n)
    binormal=np.cross(tan,normals)
    return tan,normals,binormal

def tube_mesh(components,radius=.04,n_curve=160,n_circle=10):
    """Indexed smooth-shaded tube; visual cylinder radius is NOT Euler core sigma."""
    if radius<=0 or n_circle<3 or n_curve<16:raise ValueError('Invalid tube resolution or radius')
    vertices=[];indices=[];colors=[];offset=0
    for cid,component in enumerate(components):
        p=resample_closed(component,n_curve)
        t,n,b=frames(p)
        angle=2*np.pi*np.arange(n_circle)/n_circle
        radial=np.cos(angle)[None,:,None]*n[:,None,:]+np.sin(angle)[None,:,None]*b[:,None,:]
        vert=(p[:,None,:]+radius*radial).reshape(-1,3)
        inds=[]
        for i in range(n_curve):
            nexti=(i+1)%n_curve
            for j in range(n_circle):
                j1=(j+1)%n_circle
                a=offset+i*n_circle+j; bb=offset+i*n_circle+j1
                c=offset+nexti*n_circle+j; d=offset+nexti*n_circle+j1
                inds.extend([(a,c,d),(a,d,bb)])
        vertices.append(vert.astype(np.float32))
        indices.extend(inds)
        colors.extend([PALETTE[cid%len(PALETTE)]]*len(vert))
        offset+=len(vert)
    return np.vstack(vertices).astype(np.float32),np.array(indices,np.int32),np.array(colors,np.float32)

def geometry_bounds(components,margin=0.18):
    allp=np.vstack(components);mn=allp.min(axis=0);mx=allp.max(axis=0)
    center=.5*(mn+mx);size=max(float(np.max(mx-mn)),1e-6)
    radius=size*(.5+margin)
    return center,radius

def shaded_facecolors(vertices, triangles, vertex_colors):
    """Directional visual lighting for Matplotlib polygons (not Euler physics)."""
    face=np.asarray(vertices)[triangles]
    u=face[:,1]-face[:,0];v=face[:,2]-face[:,0]
    normal=np.cross(u,v)
    normal/=np.maximum(np.linalg.norm(normal,axis=1)[:,None],1e-12)
    light=_unit(np.array([.6,-.5,1.2]))
    illumination=.38+.62*np.maximum(0,np.sum(normal*light,axis=1))
    color=np.asarray(vertex_colors)[triangles[:,0]]
    return np.clip(color*illumination[:,None],0,1).astype(np.float32)
