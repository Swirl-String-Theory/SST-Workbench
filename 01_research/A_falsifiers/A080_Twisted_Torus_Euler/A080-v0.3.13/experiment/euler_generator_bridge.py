"""A080 provider *adapter* for v0.4.0 generator's genuine shared RK4 API.

Uses original `resolver/run.py::rk4_shared` from the full, source-verified
local v0.4.0 or byte-identical bundled source subset. The v0.4.0 A075/A077
Adapter class is NOT mutated or claimed to support an A080 provider.
The one-step check is not a production Euler Trajectory Generator campaign,
and never counts as a second scientific backend in A080's 2-of-3 rule.
"""
from __future__ import annotations
import sys,types,importlib.util,json,hashlib
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from experiment.euler_twist import EulerFFT,base_components
from verify_euler_generator import locate,verify_bundled,digest,ROOT


def get_source_root():
    local=locate()
    if local['status']=='SOURCE_MANIFEST_QUALIFIED':
        return Path(local['path']), 'LOCAL_COMPLETE_208_MANIFEST_VERIFIED',local
    fallback=verify_bundled()
    if fallback['status']!='VERIFIED_SUBSET':
        raise RuntimeError('NO_VERIFIED_EULER_GENERATOR_SOURCE; external='+local['status']+' bundled='+fallback['status'])
    return Path(fallback['path']),'EMBEDDED_THREE_FILE_VERIFIED_SUBSET',fallback


def load_rk4_shared(root):
    """Module name unique and import path source-locked. Runtime changes forbidden."""
    resolver=Path(root)/'resolver'
    original=resolver/'run.py'
    if not original.is_file():raise FileNotFoundError(original)
    namespace='_a080_verified_euler_generator_v040_'+digest(original)[:12]
    pkg=types.ModuleType(namespace);pkg.__path__=[str(resolver)]
    sys.modules[namespace]=pkg
    module_name=namespace+'.run'
    try:
        spec=importlib.util.spec_from_file_location(module_name,original)
        module=importlib.util.module_from_spec(spec)
        sys.modules[module_name]=module
        spec.loader.exec_module(module)
        if Path(module.__file__).resolve()!=original.resolve():raise RuntimeError('GENERATOR_MODULE_ORIGIN_MISMATCH')
        return module.rk4_shared
    finally:
        # Function retains globals; imported adapters remain in sys.modules until
        # the process exits. No change to global resolver/provider selections.
        pass


class A080ReferenceAdapter:
    def __init__(self,fft):
        self.fft=fft
    def rhs(self,uh):return self.fft.rhs(uh)
    def proj(self,uh):return self.fft.project_hat(uh)
    def interp(self,uh,pos):
        position=np.asarray(pos,dtype=np.float64)
        if position.ndim!=2 or position.shape[1]!=3:raise ValueError('tracer positions must be N x 3')
        physical=self.fft.ifft(uh)
        grid=((position+self.fft.box/2)/self.fft.dx).T
        return np.column_stack([map_coordinates(physical[...,j],grid,order=1,mode='grid-wrap',prefilter=False)
                                for j in range(3)])


def api_smoke(N=16,box=5.0,core=.25,samples=128,n=-3,dt=.001):
    if N>32:raise ValueError('Reference API gate is a small one-step check only; never a replacement for FULL')
    source_root,authority,qualified=get_source_root()
    rk4_shared=load_rk4_shared(source_root)
    fft=EulerFFT(N,box)
    u0,u1,geometry=base_components(fft,2,3,77/500,core,samples)
    uh=fft.project_hat(fft.fft(u0+int(n)*u1))
    x=np.array([[.3,.3,.3],[-.3,.25,-.25],[0.,0.,0.]],dtype=np.float64)
    a=A080ReferenceAdapter(fft)
    step_field,step_markers=rk4_shared(a,uh,x,dt)
    reference=fft.step(uh,dt)
    residual=float(np.linalg.norm(step_field-reference)/max(np.linalg.norm(reference),1.e-20))
    divergence=float(fft.div_norm(step_field))
    marker_disp=float(np.linalg.norm(step_markers-x))
    expected=(np.isfinite(residual) and np.isfinite(divergence) and np.isfinite(marker_disp)
              and residual<=2.e-11 and divergence<=2.e-10 and marker_disp>0)
    return {'schema':'A080-EULER-GENERATOR-V040-RK4-API-SMOKE-1',
            'status':'REFERENCE_API_SMOKE_PASS' if expected else 'REFERENCE_API_SMOKE_FAIL',
            'generator_source':str(source_root),'source_authority':authority,
            'loaded_generator_function':'resolver.run.rk4_shared',
            'generator_source_sha256':digest(source_root/'resolver/run.py'),
            'provider':'A080_local_adapter_not_an_A075_or_A077_generator_provider',
            'actual_shared_integrator_invoked':True,
            'N':N,'twist_n':n,'dt':dt,
            'relative_field_step_error':residual,'divergence_l2':divergence,
            'tracer_displacement_norm':marker_disp,
            'qualification':'REFERENCE_DIAGNOSTIC_ONLY_NOT_FULL_GENERATOR_CAMPAIGN',
            'full_solver_uses_generator_for_initial_data':False,
            'full_cpp_gpu_execution_count':0}


def main():
    result=api_smoke()
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='REFERENCE_API_SMOKE_PASS' else 4
if __name__=='__main__':raise SystemExit(main())
