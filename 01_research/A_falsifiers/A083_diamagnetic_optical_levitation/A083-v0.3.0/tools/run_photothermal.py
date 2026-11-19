"""Generate A083 v0.3.0 thermomagnetic reference CSV/NPZ/PNG/JSON."""
from __future__ import annotations
import os,json,csv,hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from experiment.magnetostatics import config_objects
from experiment.photothermal import (read_input,linearized_mechanics,simulate_coupled,
   simulate_thermal,thermal_arrays)

def main(root=None,output=None,draw=True):
    root=Path(root or Path(__file__).resolve().parents[1]);base,cfg=read_input(root)
    m,g=config_objects(base);out=Path(output or root.parent/'A083-v0.3.0-outputs'/'photothermal')
    out.mkdir(parents=True,exist_ok=True)
    mech=linearized_mechanics(m,g,cfg)
    result=simulate_coupled(m,g,cfg,mech)
    control=simulate_thermal(g,cfg,override_power=0.0)
    if not np.allclose(control['deltaT_final_K'],0,atol=1e-14):raise RuntimeError('Zero-laser control failed')
    if abs(result['energy_balance_relative'])>cfg['validation']['thermal_energy_rel_tolerance']:
        raise RuntimeError('Finite-volume energy balance failed')
    times=np.array([x['time_s'] for x in result['checkpoints']]);
    positions=np.array([x['displacement_m'] for x in result['checkpoints']]);
    angles=np.array([x['rotation_rad'] for x in result['checkpoints']]);
    forces=np.array([x['thermal_force_N'] for x in result['checkpoints']]);
    torque=np.array([x['thermal_torque_Nm'] for x in result['checkpoints']]);
    with (out/'trajectory.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f);w.writerow(['time_s','x_m','y_m','dz_m','roll_rad','pitch_rad','yaw_rad',
                              'deltaT_max_K','deltaT_mean_K','Fx_N','Fy_N','Fz_N','tau_x_Nm','tau_y_Nm','tau_z_Nm'])
        for i,r in enumerate(result['checkpoints']):
            w.writerow([r['time_s'],*r['displacement_m'],*r['rotation_rad'],r['deltaT_max_K'],
                        r['deltaT_mean_K'],*r['thermal_force_N'],*r['thermal_torque_Nm']])
    np.savez_compressed(out/'temperature_checkpoints.npz',times_s=times,
        deltaT_K=result['temperatures_K'],surface_points_m=mech['pts'],
        magnetic_sensitivity_SI=mech['sensitivity'],stiffness_SI=mech['K'],
        inertia_SI=mech['mass_inertia'])
    manifest={'schema':'A083-PHOTOTHERMAL-RESULTS-1','evidence_class':'synthetic_control','sst':'NOT_EVALUABLE',
       'gpu':'NOT_RUN_IN_REFERENCE','configuration_sha256':hashlib.sha256((root/'configs'/'photothermal.json').read_bytes()).hexdigest(),
       'baseline_sha256':hashlib.sha256((root/'configs'/'baseline.json').read_bytes()).hexdigest(),
       'grid_n':cfg['heat']['grid_n'],'equilibrium_height_m':result['equilibrium_m'],
       'magnetic_energy_J':float(mech['magnetic_energy_J']),
       'laser_absorbed_while_on_W':result['laser_absorbed_while_on_W'],
       'max_deltaT_K':float(result['temperature_final_K'].max()),
       'max_deltaT_over_transient_K':max(x['deltaT_max_K'] for x in result['checkpoints']),
       'absorbed_energy_J':result['absorbed_energy_J'],
       'lost_energy_J':result['lost_energy_J'],'stored_energy_J':result['stored_energy_J'],
       'thermal_energy_relative_error':result['energy_balance_relative'],
       'end_displacement_m':result['dof_endpoint'][:3],
       'end_rotation_rad':result['dof_endpoint'][3:],'last_thermal_force_N':forces[-1].tolist(),
       'last_thermal_torque_Nm':torque[-1].tolist(),
       'stability_factor_explicit':result['stability_factor'],
       'stiffness_eigenvalues_per_s2':mech['eigenvalues_of_normalized_K_s2'].tolist(),
       'rotation_stability':'UNSTABLE_YAW_IN_LINEAR_STIFFNESS' if np.min(mech['eigenvalues_of_normalized_K_s2'])<0 else 'STIFFNESS_POSITIVE',
       'assumptions':['2D insulated edge thermal transport','synthetic constant material coefficients',
          'linear chi(T)','small-angle 6DOF magneto-mechanical linearization',
          'prescribed laser footprint fixed in plate coordinates','no air drag, optical radiation force or fluid coupling',
          'no independent SST constitutive closure']}
    (out/'PHOTOTHERMAL_RESULTS.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
    if draw:
        plt.rcParams['figure.dpi']=120
        N=cfg['heat']['grid_n'];extent=[-g.side_x_m/2*1e3,g.side_x_m/2*1e3,-g.side_y_m/2*1e3,g.side_y_m/2*1e3]
        fig,ax=plt.subplots(figsize=(6.5,4.8));im=ax.imshow(result['temperature_final_K'].T,extent=extent,origin='lower',cmap='inferno');ax.scatter([cfg['laser']['center_x_m']*1e3],[cfg['laser']['center_y_m']*1e3],marker='+',s=130,c='white');fig.colorbar(im,ax=ax,label=r'$\Delta T$ (K)');ax.set(xlabel='Plate x (mm)',ylabel='Plate y (mm)',title='Thermal excess - t = 80 ms (synthetic)');fig.tight_layout();fig.savefig(out/'temperature_map.png');plt.close(fig)
        fig,ax=plt.subplots(figsize=(6.5,4.3));ax.plot(times*1e3,[x['deltaT_max_K'] for x in result['checkpoints']],marker='o',label='Peak');ax.plot(times*1e3,[x['deltaT_mean_K'] for x in result['checkpoints']],marker='s',label='Mean');ax.set(xlabel='Time (ms)',ylabel='Temperature rise (K)',title='Laser on 2-55 ms; cooling thereafter');ax.legend();fig.tight_layout();fig.savefig(out/'temperature_history.png');plt.close(fig)
        fig,ax=plt.subplots(figsize=(6.5,4.3));
        for i,label in enumerate(['x','y','z']):ax.plot(times*1e3,positions[:,i]*1e6,marker='o',label=label)
        ax.set(xlabel='Time (ms)',ylabel='Displacement (micrometers)',title='Linearized center-of-mass response');ax.legend();fig.tight_layout();fig.savefig(out/'motion_xyz.png');plt.close(fig)
        fig,ax=plt.subplots(figsize=(6.5,4.3));
        for i,label in enumerate(['roll','pitch','yaw']):ax.plot(times*1e3,angles[:,i]*1e3,marker='o',label=label)
        ax.set(xlabel='Time (ms)',ylabel='Small rotation (mrad)',title='Orientation response; yaw stiffness unstable');ax.legend();fig.tight_layout();fig.savefig(out/'rotation.png');plt.close(fig)
        fig,ax=plt.subplots(figsize=(6.5,4.3));
        for i,label in enumerate(['Fx','Fy','Fz']):ax.plot(times*1e3,forces[:,i]*1e9,marker='o',label=label)
        ax.set(xlabel='Time (ms)',ylabel='Photothermal force (nN)',title='Force from local chi(T) and B gradients');ax.legend();fig.tight_layout();fig.savefig(out/'force.png');plt.close(fig)
        fig,ax=plt.subplots(figsize=(6.5,4.3));
        for i,label in enumerate(['tau_x','tau_y','tau_z']):ax.plot(times*1e3,torque[:,i]*1e15,marker='o',label=label)
        ax.set(xlabel='Time (ms)',ylabel='Photothermal torque (fN m)',title='Magneto-optical torque');ax.legend();fig.tight_layout();fig.savefig(out/'torque.png');plt.close(fig)
    print(json.dumps({'output':str(out),'equilibrium_mm':1000*result['equilibrium_m'],
      'peak_deltaT_K':manifest['max_deltaT_over_transient_K'],
      'end_displacement_um':(np.array(result['dof_endpoint'][:3])*1e6).tolist(),
      'rotation_stability':manifest['rotation_stability'],
      'GPU':'NOT_RUN','SST':'NOT_EVALUABLE'},indent=2))
    return manifest
if __name__=='__main__':main()
