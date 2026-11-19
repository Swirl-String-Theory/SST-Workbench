"""Exploratory local cylindrical circulation-profile extraction for curved vortex tube.

Required inputs are existing full Euler 3D velocity and independently selected
centerline. Never silently treats passive marker centerline as material.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import pathlib
import numpy as np


def sample_periodic(v, p, box_length, origin='centered'):
    """Trilinear periodic interpolation, grid covering [-L/2,L/2) or [0,L)."""
    if v.ndim!=4 or v.shape[-1]!=3 or len({*v.shape[:3]})!=1:
        raise ValueError('velocity must be [N,N,N,3]')
    n=v.shape[0]
    offset=(box_length/2-box_length/(2*n)) if origin=='centered_cell' else (box_length/2 if origin=='centered' else 0.)
    t=np.mod((np.asarray(p)+offset)*n/box_length,n)
    i0=np.floor(t).astype(int);f=t-i0;i1=(i0+1)%n
    out=np.zeros(t.shape[:-1]+(3,),float)
    for ax in (0,1):
        wx=(1-f[...,0]) if ax==0 else f[...,0]
        ix=i0[...,0] if ax==0 else i1[...,0]
        for ay in (0,1):
            wy=(1-f[...,1]) if ay==0 else f[...,1]
            iy=i0[...,1] if ay==0 else i1[...,1]
            for az in (0,1):
                wz=(1-f[...,2]) if az==0 else f[...,2]
                iz=i0[...,2] if az==0 else i1[...,2]
                out+=(wx*wy*wz)[...,None]*v[ix,iy,iz]
    return out


def frame_for_curve(x,i):
    n=len(x)
    tangent=x[(i+1)%n]-x[(i-1)%n]
    norm=np.linalg.norm(tangent)
    if norm<=0:raise ValueError('Invalid duplicate seed vertices')
    t=tangent/norm
    basis=np.eye(3)[int(np.argmin(np.abs(t)))]
    a=np.cross(t,basis);a/=np.linalg.norm(a)
    b=np.cross(t,a)
    return t,a,b


def extract(v, centerline, radii, box_length, origin='centered',planes=12,theta_points=64):
    if box_length<=0 or theta_points<12 or planes<3:raise ValueError('Invalid extraction parameters')
    xyz=np.asarray(centerline,dtype=float)
    if xyz.ndim!=2 or xyz.shape[1]!=3 or len(xyz)<16 or not np.isfinite(xyz).all():
        raise ValueError('Expected >=16 centerline vertices with x,y,z')
    radii=np.asarray(radii,dtype=float)
    if np.any(radii<=0) or np.any(np.diff(radii)<=0):raise ValueError('radii strictly increasing, positive')
    ii=np.linspace(0,len(xyz)-1,planes,endpoint=False,dtype=int)
    angles=2*np.pi*np.arange(theta_points)/theta_points
    mean=[];std=[];all_section=[]
    for r in radii:
        samples=[];section_means=[]
        for i in ii:
            t,a,b=frame_for_curve(xyz,i)
            radial=np.cos(angles)[:,None]*a+np.sin(angles)[:,None]*b
            azimuth=-np.sin(angles)[:,None]*a+np.cos(angles)[:,None]*b
            local=sample_periodic(v,xyz[i][None,:]+r*radial,box_length,origin)
            central=sample_periodic(v,xyz[i][None,:],box_length,origin)[0]
            vt=np.einsum('ij,ij->i',local-central[None,:],azimuth)
            samples.extend(vt.tolist());section_means.append(float(np.mean(vt)))
        mean.append(float(np.mean(samples)))
        std.append(float(np.std(samples,ddof=1)))
        all_section.append(section_means)
    return {'r':radii.tolist(),'vtheta':mean,'vtheta_std_across_angles_and_sections':std,
            'section_azimuthal_means':all_section,
            'nominal_centerline_samples':int(planes),'theta_points':int(theta_points),
            'qualification':'DIAGNOSTIC_ONLY',
            'warning':'Local circular mean from provided centerline. Not independent core-radius estimation, vorticity-ridge tracking, pressure matching, or a material Euler tube.'}


def main():
    p=argparse.ArgumentParser(description='K02 curved-tube profile extractor, diagnostic-only')
    p.add_argument('--field',required=True,help='NPZ containing velocity array')
    p.add_argument('--velocity-key',default='velocity')
    p.add_argument('--frame',type=int,default=0)
    p.add_argument('--centerline',required=True,help='XYZ text: N rows of x y z')
    p.add_argument('--box-length',required=True,type=float)
    p.add_argument('--grid-origin',choices=('centered','centered_cell','zero'),default='centered_cell')
    p.add_argument('--core-radius',required=True,type=float,help='INDEPENDENT core radius, not Ruban minor radius')
    p.add_argument('--planes',type=int,default=12);p.add_argument('--theta-points',type=int,default=64)
    p.add_argument('--out-csv',required=True)
    a=p.parse_args()
    if a.core_radius<=0:raise ValueError('core radius must be independently supplied and >0')
    path=pathlib.Path(a.out_csv)
    if path.exists() or path.with_suffix('.metadata.json').exists():raise FileExistsError('Output exists: create-only refusal')
    xyz=np.loadtxt(a.centerline,dtype=float,usecols=(0,1,2))
    with np.load(a.field,allow_pickle=False) as raw:
        v=np.asarray(raw[a.velocity_key])
        if v.ndim==5:v=v[a.frame]
    radii=np.linspace(.30*a.core_radius,2.2*a.core_radius,80)
    result=extract(v,xyz,radii,a.box_length,a.grid_origin,a.planes,a.theta_points)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['r','vtheta','angular_std'])
        w.writerows(zip(result['r'],result['vtheta'],result['vtheta_std_across_angles_and_sections']))
    def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
    result['input_hashes']={'field_sha256':sha(a.field),'centerline_sha256':sha(a.centerline)}
    result['a_core_supplied']=a.core_radius
    path.with_suffix('.metadata.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(f'DIAGNOSTIC_ONLY: {path}')
if __name__=='__main__':main()
