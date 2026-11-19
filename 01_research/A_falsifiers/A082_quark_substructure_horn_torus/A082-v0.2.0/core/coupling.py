"""G7 mathematical *candidate*: passive charged scalar in prescribed Euler flow.
No derivation of a gauge current from vorticity; no electroweak/QCD inference.
"""
from __future__ import annotations
import numpy as np

def passive_shear_continuity(n:int=96,scale_m:float=1e-15,
                             speed_m_s:float=1.09384563e6, rho0_c_m3:float=1.0,
                             contrast:float=.2,phase_time:float=.15):
    if n<16 or scale_m<=0 or speed_m_s<=0 or rho0_c_m3<=0 or abs(contrast)>=1:
        raise ValueError('Invalid candidate parameters')
    k=2*np.pi/scale_m; d=scale_m/n
    xx=(np.arange(n)+.5)*d; yy=xx.copy()
    X,Y=np.meshgrid(xx,yy,indexing='ij'); A=k*X-phase_time*np.sin(k*Y)
    rho=rho0_c_m3*(1+contrast*np.cos(A))
    v_x=speed_m_s*np.sin(k*Y)
    # t=phase_time/(k*speed); Euler shearing velocity v=(U sin(ky),0,0) is steady and divergence-free.
    dt_rho=rho0_c_m3*contrast*np.sin(A)*k*v_x
    dx_J=-rho0_c_m3*contrast*k*v_x*np.sin(A)
    residual=dt_rho+dx_J
    scale=rho0_c_m3*contrast*k*speed_m_s
    return {'schema':'SST-A082-PASSIVE-CURRENT-CONTROL-2','status':'MATHEMATICAL_CONTINUITY_CONTROL_ONLY',
            'grid_n':n,'velocity_m_s':speed_m_s,'scale_m':scale_m,
            'time_s':phase_time/(k*speed_m_s),'density_units':'C/m^3',
            'current_units':'A/m^2','residual_units':'C/(m^3 s)',
            'dimensionless_max_residual':float(np.max(np.abs(residual))/scale),
            'relative_total_charge_deviation':float(abs(np.mean(rho)/rho0_c_m3-1.)),
            'conserved_current_defined_by_assumption':True,
            'derived_from_euler_vorticity':False,'gauge_consistent_quark_current':False,
            'boundary':'Periodic mathematical control, not a physical scattering current'}

def source_nonidentifiability(q_inv_m=(1e15,1e18,1e20),
                            local_sigma_m=1e-21,environment_sigma_m=1e-15,
                            fractions=(0.0,0.01,0.1,1.0)):
    """Quantify freedom in a specified mixture: F=(1-f)F_local+f F_env.

    This arbitrary ansatz cannot be fitted to the target in a blind physics inference.
    """
    q=np.asarray(q_inv_m,dtype=float)
    rows=[]
    for f in fractions:
        FF=(1-f)*np.exp(-.5*(q*local_sigma_m)**2)+f*np.exp(-.5*(q*environment_sigma_m)**2)
        rows.append({'environment_interaction_fraction':float(f),
                     'F_real':FF.tolist(), 'max_point_source_deviation':float(np.max(abs(1-FF)))})
    return {'schema':'SST-A082-MIXTURE-IDENTIFIABILITY-1','q_inv_m':q.tolist(),
            'local_sigma_m':local_sigma_m,'environment_sigma_m':environment_sigma_m,
            'rows':rows,'authority':'ARBITRARY_COUPLING_SENSITIVITY_NOT_DERIVED_NOT_SCATTERING'}
