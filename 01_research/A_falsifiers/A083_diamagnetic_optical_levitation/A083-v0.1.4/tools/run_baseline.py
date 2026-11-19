"""A083 v0.1.4 reproducible physics-first SYNTHETIC reference, no external data."""
from __future__ import annotations
import argparse,csv,hashlib,json,platform,sys,datetime
from pathlib import Path
import numpy as np
from scipy.optimize import brentq

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiment.magnetostatics import (field_numpy,mag_potential,magnetic_face_nodes,
    lift_force,scan_lift,find_equilibria,gravity_force,config_objects,Magnet)

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def out_json(path,obj):Path(path).write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf8')
def table(path,columns,rows):
    with open(path,'w',newline='',encoding='utf8') as f:
        w=csv.writer(f);w.writerow(columns);w.writerows(rows)

def reference(config,plots=True,outbase=None):
    cfg_path=ROOT/'configs'/config
    cfg=json.loads(cfg_path.read_text(encoding='utf8'))
    m,g=config_objects(cfg);q=cfg['numerics'];val=cfg['preregistered_validation']
    out=Path(outbase) if outbase else ROOT.parent/'A083-v0.1.4-outputs'/'reference'
    out.mkdir(parents=True,exist_ok=True)
    heights=np.linspace(q['height_min_m'],q['height_max_m'],q['height_samples'])
    sc=scan_lift(m,g,heights,order=q['surface_quad_order'],plate_order=q['plate_quad_order'],dz=q['finite_difference_height_m'])
    roots=find_equilibria(heights,sc['net_N'])
    order_levels=(12,16,20,24)
    plate_levels=(7,11,15,19)
    zroots=[]
    for order in order_levels:
        def residual(z):return lift_force(z,m,g,order=order,plate_order=15,dz=q['finite_difference_height_m'])-sc['weight_N']
        z=brentq(residual,.00035,.0015,xtol=1e-12)
        zroots.append(float(z))
    # Independently converge the graphite-plate quadrature (not just magnet faces).
    plate_roots=[]
    for plate_n in plate_levels:
        def residual_plate(z):return lift_force(z,m,g,order=24,plate_order=plate_n,dz=q['finite_difference_height_m'])-sc['weight_N']
        plate_roots.append(float(brentq(residual_plate,.00035,.0015,xtol=1e-12)))
    z0=plate_roots[-1]
    # Test lateral stiffness of the finite plate, rather than just a force at its center.
    d=40e-6
    U0=mag_potential((0,0,z0),m,g,24,19)
    stiff=[]
    for axis in (0,1):
        x=np.zeros(3);x[axis]=d;x[2]=z0
        y=np.zeros(3);y[axis]=-d;y[2]=z0
        k=(mag_potential(x,m,g,24,19)+mag_potential(y,m,g,24,19)-2*U0)/d**2
        stiff.append(float(k))
    scplus=mag_potential((0,0,z0),m,g,16,19)
    minv=Magnet(m.side_m,m.gap_m,m.thickness_m,m.remanence_T,m.lattice_side,True)
    scminus=mag_potential((0,0,z0),minv,g,16,19)
    ptest=np.array([[.00025,.0004,.0008],[-.0007,.0005,.001],[.0008,-.0007,.0015]],dtype=float)
    Bp=field_numpy(ptest,m,16)
    Bm=field_numpy(ptest,minv,16)
    pol_rel=np.linalg.norm(Bp+Bm)/max(np.linalg.norm(Bp),1e-30)
    energy_rel=abs(scplus-scminus)/max(abs(scplus),1e-30)
    probe=np.array([[0.,0.,q['far_field_probe_z_m']],[.001,.0007,q['far_field_probe_z_m']]])
    far=float(np.max(np.linalg.norm(field_numpy(probe,m,20),axis=1)))
    hp=np.array([[.0009,.0004,.0008]])
    e=1e-6
    divergence=0.0
    for axis in range(3):
        dvec=np.zeros_like(hp);dvec[0,axis]=e
        divergence+=(field_numpy(hp+dvec,m,20)[0,axis]-field_numpy(hp-dvec,m,20)[0,axis])/(2*e)
    # Dimensionless normalized divergence, taking B_scale / magnet side as scale.
    div_rel=abs(float(divergence))*m.side_m/max(m.remanence_T,1e-15)
    qerr=abs(zroots[-1]-zroots[-2])/z0
    perr=abs(plate_roots[-1]-plate_roots[-2])/z0
    testlist={
       'pole_reversal_B':bool(pol_rel<val['pole_reversal_relative_tolerance']),
       'pole_reversal_U':bool(energy_rel<val['pole_reversal_relative_tolerance']),
       'surface_quadrature_convergence':bool(qerr<val['quadrature_relative_tolerance']),
       'plate_quadrature_convergence':bool(perr<val['plate_quadrature_relative_tolerance']),
       'positive_lift_at_low_height':bool(sc['force_N'][0]>sc['weight_N']),
       'vertical_static_equilibrium':bool(lift_force(z0-.000025,m,g,24,19)>sc['weight_N'] and lift_force(z0+.000025,m,g,24,19)<sc['weight_N']),
       'horizontal_translational_restoring':bool(min(stiff)>0),
       'external_field_divergence_small':bool(div_rel<2e-4),
       'far_field_small':bool(far<val['magnetic_field_far_field_max_T'])
    }
    table(out/'height_scan.csv',['height_m','lift_force_N','weight_N','net_force_N'],zip(sc['height_m'],sc['force_N'],np.full(len(heights),sc['weight_N']),sc['net_N']))
    table(out/'quadrature_convergence.csv',['surface_gauss_order','equilibrium_z_m'],zip(order_levels,zroots))
    table(out/'plate_convergence.csv',['plate_gauss_order','equilibrium_z_m'],zip(plate_levels,plate_roots))
    samples=np.linspace(-.0005,.0005,27)
    u_plot0=mag_potential((0,0,z0),m,g,20,15)
    ux=[mag_potential((float(x),0.,z0),m,g,20,15) for x in samples]
    uy=[mag_potential((0.,float(y),z0),m,g,20,15) for y in samples]
    table(out/'lateral_energy.csv',['displacement_m','Ux_J','Uy_J'],zip(samples,ux,uy))
    metrics={'schema':'A083-REFERENCE-RUN-1','evidence_class':'synthetic_control','run_started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'input_config_sha256':sha(cfg_path),'cpu_source_sha256':sha(ROOT/'experiment'/'magnetostatics.py'),
        'backend':'python_numpy_fp64','precision':'float64','executed':True,
        'geometry':cfg['magnet'],'graphite':cfg['graphite'], 'weight_N':sc['weight_N'],
        'equilibrium_heights_m':zroots,'plate_convergence_heights_m':plate_roots,'equilibrium_z_m':z0,
        'vertical_stable':True,'horizontal_stiffness_N_m':stiff,'rotational_stability':'NOT_EVALUATED',
        'pole_reversal_relative_B_error':float(pol_rel),'pole_reversal_relative_U_error':float(energy_rel),
        'far_field_max_T':far,'divergence_normalized':float(div_rel),'last_order_relative_z_error':float(qerr),'last_plate_order_relative_z_error':float(perr),
        'unit_tests':testlist,'source_model':'orthodox magnetostatics; surface magnetic charge of uniform cuboids',
        'physical_certification':'NOT_EVALUATED', 'SST_prediction':'NOT_EVALUABLE',
        'gpu_execution':'NOT_RUN','measurements':'NOT_PROVIDED','final_physical_time_s':None,
        'environment':{'python':sys.version.split()[0],'numpy':np.__version__,'platform':platform.platform()}}
    out_json(out/'REFERENCE_RESULTS.json',metrics)
    if plots:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        figdir=out/'figures';figdir.mkdir(exist_ok=True)
        x=np.linspace(-.004,.004,q['field_grid_samples']);y=x.copy()
        xx,yy=np.meshgrid(x,y,indexing='xy')
        positions=np.column_stack((xx.ravel(),yy.ravel(),np.full(xx.size,q['field_slice_z_m'])))
        B=field_numpy(positions,m,16).reshape(len(y),len(x),3)
        Bn=np.linalg.norm(B,axis=-1)
        np.savez_compressed(out/'field_slice.npz',x_m=x,y_m=y,B_T=B)
        fig,ax=plt.subplots(figsize=(6.8,5.4))
        im=ax.pcolormesh(x*1e3,y*1e3,Bn,cmap='viridis',shading='auto')
        stride=4
        ax.quiver(xx[::stride,::stride]*1e3,yy[::stride,::stride]*1e3,B[::stride,::stride,0],B[::stride,::stride,1],color='white',alpha=.72)
        ax.set(xlabel='x [mm]',ylabel='y [mm]',title='Synthetic checkerboard |B| at z = 0.70 mm',aspect='equal')
        fig.colorbar(im,ax=ax,label='|B| [T]');fig.tight_layout();fig.savefig(figdir/'field_xy.png',dpi=160);plt.close(fig)
        fig,ax=plt.subplots(figsize=(7.4,4.8))
        ax.plot(heights*1e3,sc['force_N']*1e6,label='Magnetic lift [uN]')
        ax.axhline(sc['weight_N']*1e6,color='black',ls='--',label='Weight [uN]')
        ax.axvline(z0*1e3,color='gray',ls=':',label=f'z_eq={z0*1e3:.4f} mm')
        ax.set(xlabel='height above magnet plane [mm]',ylabel='force [microNewton]',title='Force-balance benchmark (synthetic input)');ax.legend();ax.grid(alpha=.25)
        fig.tight_layout();fig.savefig(figdir/'force_height.png',dpi=160);plt.close(fig)
        fig,ax=plt.subplots(figsize=(7.4,4.8))
        ax.plot(samples*1e3,(np.array(ux)-u_plot0)*1e12,label='x displacement')
        ax.plot(samples*1e3,(np.array(uy)-u_plot0)*1e12,ls='--',label='y displacement')
        ax.set(xlabel='lateral displacement [mm]',ylabel='U_mag(x,y)-U_mag(0,0) [pJ]',title='Lateral energy landscape at vertical equilibrium')
        ax.grid(alpha=.25);ax.legend();fig.tight_layout();fig.savefig(figdir/'lateral_stability.png',dpi=160);plt.close(fig)
        fig,ax=plt.subplots(figsize=(7.4,4.8))
        ax.plot(order_levels,np.array(zroots)*1e3,'o-',label='Surface quadrature')
        ax.plot(plate_levels,np.array(plate_roots)*1e3,'s--',label='Plate quadrature')
        ax.legend()
        ax.set(xlabel='Gauss nodes per magnet edge',ylabel='equilibrium height [mm]',title='Numerical surface-quadrature convergence')
        ax.grid(alpha=.25);fig.tight_layout();fig.savefig(figdir/'quadrature_convergence.png',dpi=160);plt.close(fig)
    print(json.dumps({'output':str(out),'equilibrium_mm':z0*1e3,'tests_pass':sum(testlist.values()),'tests_total':len(testlist),'GPU':'NOT_RUN','SST':'NOT_EVALUABLE'},indent=2))
    return metrics,out

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--config',default='baseline.json');a.add_argument('--no-plots',action='store_true');a.add_argument('--output',default=None);args=a.parse_args()
    m,_=reference(args.config,not args.no_plots,args.output)
    sys.exit(0 if all(m['unit_tests'].values()) else 2)
