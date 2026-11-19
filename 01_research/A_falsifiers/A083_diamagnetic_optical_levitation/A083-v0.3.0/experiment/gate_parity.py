"""A083 v0.3.0: per-backend scientific numerical gates from verified matrix records.

A device probe or a fabricated evidence file is not execution. The framework's
run_auto_matrix validates source hashes, on-disk evidence, input/time matching,
compiled native hashes and hardware identity before this module sees records.
Pure decision tests must not be mistaken for hardware qualification.
"""
from __future__ import annotations
import math
import numpy as np


def _gate(matrix,cfg,kind,tolerance,required_backend):
    records=matrix.get('scientific',{})
    py=records.get('py',{})
    other=records.get(kind,{})
    base={'requested_backend':kind}
    if (py.get('scientific_execution') is not True or
            other.get('scientific_execution') is not True or
            not matrix.get('same_input_and_time')):
        return {**base,'status':'UNRESOLVED',
                'reason':f'{kind} and Python must execute with matching verified input/time; device detection is insufficient',
                'metrics':{'backend_status':other.get('status','NOT_EXECUTED'),
                           'input_identity_verified':False}}
    if other.get('actual_backend') != required_backend:
        return {**base,'status':'UNRESOLVED',
                'reason':f'{kind} backend identity is inconsistent with registered native implementation',
                'metrics':{'actual_backend':other.get('actual_backend')}}
    lhs=np.asarray(py.get('observable',[]),dtype=np.float64)
    rhs=np.asarray(other.get('observable',[]),dtype=np.float64)
    if lhs.size!=532 or rhs.shape!=lhs.shape or not np.isfinite(lhs).all() or not np.isfinite(rhs).all():
        return {**base,'status':'UNRESOLVED','reason':'Missing or nonfinite thermomagnetic transient vectors',
                'metrics':{'reference_length':int(lhs.size),'other_length':int(rhs.size)}}
    denom=float(np.linalg.norm(lhs))
    if not math.isfinite(denom) or denom<=1e-30:
        return {**base,'status':'UNRESOLVED','reason':'Reference norm is missing or degenerate'}
    error=float(np.linalg.norm(rhs-lhs)/denom)
    is_pass=bool(math.isfinite(error) and error<tolerance)
    return {**base,'status':'PASS' if is_pass else 'FAIL',
            'reason':('Independently executed photothermal transient numerical parity within preregistered tolerance; synthetic control only'
                      if is_pass else 'Genuine photothermal transient numerical parity exceeds preregistered tolerance'),
            'actual_backend':other['actual_backend'],
            'metrics':{'relative_l2':error,'tolerance':tolerance,
                       'observables':int(lhs.size),'evidence_class':'synthetic_control',
                       'source_sha256':other.get('source_sha256'),
                       'evidence_sha256':other.get('evidence_sha256'),
                       'input_sha256':other.get('input_sha256'),
                       'precision':other.get('precision'),
                       'device_type':('xpu' if kind=='gpu' else 'cpu'),
                       'evidence_scope':'pre_gate_matrix'}}


def eval_cpp_gate(matrix,cfg):
    return _gate(matrix,cfg,'cpp',float(cfg.get('auto_backends',{}).get('numeric_tolerance_cpp',1e-10)),'pybind11')


def eval_intel_gate(matrix,cfg):
    if cfg.get('gpu',{}).get('provider')!='intel':
        return {'status':'UNRESOLVED','reason':'Intel-specific gate not applicable to selected provider',
                'requested_backend':'gpu'}
    return _gate(matrix,cfg,'gpu',float(cfg.get('auto_backends',{}).get('numeric_tolerance_gpu',2e-5)),'sycl-native-dd32')
