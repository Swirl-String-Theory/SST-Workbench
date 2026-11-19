import numpy as np
from trefoil_clock.cpu import EulerCPU
from trefoil_clock.geometry import centerline_vorticity,background_velocity

def test_projection_and_curl_recovery():
 s=EulerCPU(16,5.)
 w=centerline_vorticity(16,5.,.14,Gamma=2.)
 u=s.from_vorticity(w)
 assert s.div_rms(u)<1e-11
 assert np.linalg.norm(s.project(u)-u)/np.linalg.norm(u)<1e-10

def test_zero_and_uniform_base_rhs():
 s=EulerCPU(16,5.)
 z=np.zeros((3,16,16,16))
 assert np.linalg.norm(s.rhs(z))==0
 u=background_velocity(16,5.,uniform=(1,2,3))
 assert np.linalg.norm(s.rhs(u))<1e-10

def test_galilean_covariance_reference_identity():
 s=EulerCPU(16,5.);w=centerline_vorticity(16,5.,.13,Gamma=1.)
 u=s.from_vorticity(w)
 U=np.array([.07,-.04,.03])[:,None,None,None]
 rhs=s.rhs(u+U)-s.rhs(u)
 transport=-sum(U[i]*s.gradient(u,i) for i in range(3))
 assert np.linalg.norm(rhs-transport)/max(np.linalg.norm(transport),1e-12)<1e-9

def test_tangent_linear_finite_difference():
 s=EulerCPU(16,5.);w=centerline_vorticity(16,5.,.13,Gamma=1.)
 u=s.from_vorticity(w)
 du=s.project(np.roll(u,1,axis=1)-u)
 eps=1e-5
 d=(s.rhs(u+eps*du)-s.rhs(u-eps*du))/(2*eps)
 ref=s.linear_rhs(u,du)
 assert np.linalg.norm(d-ref)/max(np.linalg.norm(ref),1e-12)<2e-8
