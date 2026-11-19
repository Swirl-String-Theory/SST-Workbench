import numpy as np
from trefoil_clock.metrics import matrix_pencil_eigenvalues
from trefoil_clock.cpu import EulerCPU
from trefoil_clock.modal_response import exploratory_xi,diagnostic_mkg

def test_known_two_mode_pencil():
 M=np.eye(2)*2;G=np.zeros((2,2));K=np.diag([8,18]);ev=matrix_pencil_eigenvalues(M,G,K)
 assert np.allclose(np.sort(np.abs(ev.imag)),[2,2,3,3])

def test_gyro_splits_helicities():
 M=np.eye(2);G=np.array([[0.,2.],[-2.,0.]]);K=np.eye(2)
 ev=matrix_pencil_eigenvalues(M,G,K)
 assert np.allclose(np.sort(np.abs(ev.imag)),[np.sqrt(2)-1]*2+[np.sqrt(2)+1]*2,atol=1e-11)
 assert np.linalg.norm(ev.real)<1e-9

def test_exploratory_mkg_symmetry():
 s=EulerCPU(12,5.)
 N=12;x=np.arange(N);f=np.sin(2*np.pi*x/N)
 u=np.zeros((3,N,N,N));u[0]=f[None,:,None]
 u=s.project(u)
 r=diagnostic_mkg(s,u,exploratory_xi(s,u,.13),rho=1.)
 assert r['status'].startswith('DIAGNOSTIC_ONLY')
 assert r['M_symmetry_error']<1e-9
 assert r['K_symmetry_error']<1e-9
 assert r['G_antisymmetry_error']<1e-9

def test_no_frequency_from_monotone_transient():
 from trefoil_clock.metrics import extract_spectral_feature
 t=np.linspace(0,.1,40)
 r=extract_spectral_feature(t,1-3*t**2)
 assert r['status']=='NO_PERIODICITY_OBSERVED'
 assert r['peak_hz'] is None
