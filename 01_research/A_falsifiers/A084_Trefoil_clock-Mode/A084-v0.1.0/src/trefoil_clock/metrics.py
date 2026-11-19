"""Strict scientific gates: spectral peaks are not certified eigenmodes."""
from __future__ import annotations
import numpy as np
from scipy.signal import find_peaks

def extract_spectral_feature(times,signal):
    times=np.asarray(times,float);s=np.asarray(signal,float)
    if len(s)<16:return {'status':'INSUFFICIENT_SAMPLES','n':len(s)}
    dt=np.diff(times)
    if not np.allclose(dt,dt[0],rtol=1e-8,atol=1e-10):return {'status':'NONUNIFORM_TIME_GRID'}
    y=s-np.polyval(np.polyfit(times,s,1),times)
    spec=np.abs(np.fft.rfft(y*np.hanning(len(y))))
    hz=np.fft.rfftfreq(len(y),d=dt[0])
    if len(spec)<3:return {'status':'INSUFFICIENT_FREQUENCY_BINS'}
    ix=int(np.argmax(spec[1:])+1)
    ratio=float(spec[ix]/max(np.linalg.norm(spec[1:]),1e-30))
    cycles=float(hz[ix]*(times[-1]-times[0]))
    slopes=np.diff(s)
    eps=max(1e-13,float(np.max(np.abs(slopes)))*1e-8)
    ss=np.sign(slopes[np.abs(slopes)>eps])
    turns=int(np.count_nonzero(np.diff(ss)))
    periodic=turns>=4
    return {'status':'SPECTRAL_FEATURE_ONLY' if periodic else 'NO_PERIODICITY_OBSERVED',
            'turning_points':turns,
            'fft_lowest_bin_hz':float(hz[1]),
            'peak_hz':float(hz[ix]) if periodic else None,
            'peak_angular_frequency_rad_s':float(2*np.pi*hz[ix]) if periodic else None,
            'relative_peak_fraction':ratio,'observed_cycles':cycles,
            'note':'FFT bin is not a frequency measurement without multiple observed oscillations and stationary/Floquet qualification.'}

def matrix_pencil_eigenvalues(M,G,K):
    """Evaluate M qdd + G qdot + K q = 0; does not establish matrices' provenance."""
    M=np.asarray(M,float);G=np.asarray(G,float);K=np.asarray(K,float)
    n=M.shape[0]
    if M.shape!=(n,n) or G.shape!=(n,n) or K.shape!=(n,n):raise ValueError('dimension mismatch')
    if not np.allclose(M,M.T,atol=1e-10):raise ValueError('M not symmetric')
    if not np.allclose(K,K.T,atol=1e-10):raise ValueError('K not symmetric')
    if not np.allclose(G,-G.T,atol=1e-10):raise ValueError('G not antisymmetric')
    if np.linalg.eigvalsh(M).min()<=0:raise ValueError('M not positive definite')
    A=np.block([[np.zeros((n,n)),np.eye(n)],[-np.linalg.solve(M,K),-np.linalg.solve(M,G)]])
    return np.linalg.eigvals(A)

def scientific_verdict(run,qualified_config):
    gates={
      'G0_UPSTREAM_SOURCE':'PASS' if run['provenance'].get('upstream_verified') and run['provenance'].get('a075_verified') else 'BLOCKED',
      'G1_RESOLUTION':'SCREEN_PASS' if run['resolution'].get('preflight_qualified') and not qualified_config else ('PASS' if run['resolution'].get('preflight_qualified') else 'BLOCKED'),
      'G2_DIVERGENCE_CONSERVATION':('SCREEN_PASS' if not qualified_config else 'PASS') if run['numerical_gates'].get('conservation_pass') else 'BLOCKED',
      'G3_RELATIVE_EQUILIBRIUM_OR_PERIODIC_ORBIT':'UNRESOLVED',
      'G4_INTRINSIC_EIGENMODE':'BLOCKED',
      'G5_BACKGROUND_FULL_BACKREACTION':'CODE_PATH_VERIFIED_ONLY' if run.get('one_field_euler_evolved') else 'BLOCKED',
      'G6_M_K_G_IDENTIFIABILITY':'BLOCKED',
      'G7_REFERENCE_GPU_PARITY':'BLOCKED',
      'G8_SPATIAL_TEMPORAL_CORE_BOX_CONVERGENCE':'BLOCKED',
      'G9_CLOCK_UNIVERSALITY':'NOT_EVALUATED'
    }
    # A single time series cannot identify full matrix M, G and K.
    return gates
