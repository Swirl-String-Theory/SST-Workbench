"""A084-v0.1.6: Kelvin-convergence diagnostics on SAME coupled Euler trajectory.

No claim of a material vortex tube, continuum Kelvin proof, eigenmode or Swirl Clock.
A closed polygon of advected tracer points approximates a continuous material loop;
its chord-midpoint circulation requires separate quadrature convergence.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np
from .material_tube import material_seed, material_loop_circulation

SCHEMA = 'A084-V016-KELVIN-RING-LADDER-1'


def validate_ladder(marker_counts):
    values = tuple(int(v) for v in marker_counts)
    if len(values) != 3 or any(v < 4 for v in values) or tuple(sorted(set(values))) != values:
        raise ValueError('require three distinct increasing marker counts e.g. 8,16,32')
    if any(values[i+1] != 2*values[i] for i in range(2)):
        raise ValueError('each marker count must double')
    return values


def make_shared_material_seed(ncenter, marker_counts, radius, B0, R0, L):
    """All quadrature levels start from the same Ruban centerline/material ring surface."""
    counts = validate_ladder(marker_counts)
    center = None; segments = {}; values=[]
    for count in counts:
        c, rings = material_seed(ncenter, count, radius, B0, R0, L)
        if center is None: center = c
        elif not np.array_equal(center, c): raise RuntimeError('centerline seed mismatch')
        segments[count] = slice(ncenter+sum(ncenter*v for v in counts if v<count),
                                ncenter+sum(ncenter*v for v in counts if v<=count))
        values.append(rings.reshape(-1,3))
    return np.concatenate([center,*values],axis=0),segments


def circulation_for_levels(s,u,x,sections,ncenter):
    out={}
    for m,sl in sections.items():
        ring = x[sl].reshape(ncenter,m,3)
        out[m] = material_loop_circulation(s,u,ring)
        if not np.all(np.isfinite(out[m])):raise FloatingPointError('nonfinite circulation')
    return out


def summarize_circulations(initial,final,max_drift=None):
    """No empirical PASS threshold; return per-ring errors and quadrature ratios."""
    counts=validate_ladder(sorted(initial))
    if set(final)!=set(initial):raise ValueError('circulation ladders mismatch')
    if any(initial[m].shape!=final[m].shape for m in counts):raise ValueError('ring rows mismatch')
    norms={}
    for m in counts:
        drift=final[m]-initial[m]
        norms[str(m)]={
            'initial_mean':float(np.mean(initial[m])),
            'final_mean':float(np.mean(final[m])),
            'max_abs_drift':float(np.max(np.abs(drift))),
            'rms_abs_drift':float(np.sqrt(np.mean(drift**2))),
            'mean_abs_drift':float(np.mean(np.abs(drift))),
            'max_abs_drift_observed':float(max_drift[m] if max_drift else np.max(np.abs(drift))),
            'initial_per_loop':initial[m].astype(float).tolist(),
            'final_per_loop':final[m].astype(float).tolist(),
            'difference_per_loop':drift.astype(float).tolist(),
        }
    a,b,c=counts
    def diff(x,y):return float(np.max(np.abs(x-y)))
    quad={
      'initial_max_8like_16like':diff(initial[a],initial[b]),
      'initial_max_16like_32like':diff(initial[b],initial[c]),
      'final_max_8like_16like':diff(final[a],final[b]),
      'final_max_16like_32like':diff(final[b],final[c]),
      'drift_max_8like_16like':diff(final[a]-initial[a],final[b]-initial[b]),
      'drift_max_16like_32like':diff(final[b]-initial[b],final[c]-initial[c]),
    }
    e0=quad['initial_max_8like_16like']; e1=quad['initial_max_16like_32like']
    f0=quad['final_max_8like_16like']; f1=quad['final_max_16like_32like']
    # A smaller inter-resolution difference is only a screening diagnostic.
    return {'per_marker_count':norms,
            'quadrature':quad,
            'initial_difference_decreases':bool(e1<e0) if e0>1e-14 else None,
            'final_difference_decreases':bool(f1<f0) if f0>1e-14 else None,
            'quadrature_certified':False,
            'Kelvin_continuum_certified':False}


def compare_time_levels(stage_data,marker_count=32):
    """Compare ONLY exactly equal physical end times and fixed initial fields."""
    labels=['dt','dt_half','dt_quarter']
    if any(k not in stage_data for k in labels):
        return {'status':'INCOMPLETE','missing':[k for k in labels if k not in stage_data]}
    ordered=[stage_data[k] for k in labels]
    times=[v['t_end'] for v in ordered]
    if max(times)-min(times)>1e-12*max(1.0,max(times)):
        return {'status':'INVALID_MISMATCHED_FINAL_TIME','t_ends':times}
    hashes=[v['initial_field_sha256'] for v in ordered]
    if len(set(hashes))!=1:
        return {'status':'INVALID_MISMATCHED_INITIAL_FIELDS','field_hashes':hashes}
    cfgs=[v['config'] for v in ordered]
    for key in ['N','L','R0','B0','Gamma','core_radius','marker_radius','tracer_points',
                'background_multiplier','shear_amplitude','marker_counts']:
        if len({json.dumps(c[key],sort_keys=True) for c in cfgs})!=1:
            return {'status':'INVALID_MISMATCHED_CONFIG','key':key}
    drifts=[np.array(v['kelvin']['per_marker_count'][str(marker_count)]['difference_per_loop']) for v in ordered]
    coarse_medium=float(np.max(np.abs(drifts[0]-drifts[1])))
    medium_fine=float(np.max(np.abs(drifts[1]-drifts[2])))
    if not np.isfinite(coarse_medium+medium_fine):
        return {'status':'INVALID_NONFINITE'}
    ratio=None;order=None
    if coarse_medium>1e-13 and medium_fine>1e-13:
        ratio=coarse_medium/medium_fine
        order=float(np.log2(ratio))
    return {'status':'DIAGNOSTIC_ONLY',
            'time_levels':[{'dt':c['config']['dt'],'steps':c['config']['steps'],'t_end':c['t_end']} for c in ordered],
            'maximum_drift_difference_dt_to_half':coarse_medium,
            'maximum_drift_difference_half_to_quarter':medium_fine,
            'difference_ratio':ratio,'empirical_order_if_asymptotic':order,
            'temporal_error_decreases':bool(medium_fine<coarse_medium) if coarse_medium>1e-13 else None,
            'fixed_final_time_verified':True,
            'same_initial_field_sha256':hashes[0],
            'NOT_a_spatial_convergence_test':True,
            'not_a_continuum_Kelvin_certification':True}
