"""A080 C++17/FP64 reference runner.

Only config parsing, statistics reporting and framework evidence are performed in
Python. The analytic finite-core initial field, FFT, projection, RK4 and paired
3D Euler trajectories all execute in native/cpp/native.cpp.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fit_growth(time, distance, window=(0.25, 0.8)):
    t = np.asarray(time, dtype=np.float64)
    d = np.asarray(distance, dtype=np.float64)
    if len(t) < 5 or np.any(~np.isfinite(d)) or np.any(d <= 0):
        return {'sigma': None, 'fit_r2': None}
    lo = t[0] + window[0] * (t[-1] - t[0])
    hi = t[0] + window[1] * (t[-1] - t[0])
    selection = (t >= lo) & (t <= hi)
    if np.count_nonzero(selection) < 3:
        return {'sigma': None, 'fit_r2': None}
    x = t[selection]
    y = np.log(d[selection] / d[0])
    slope, intercept = np.polyfit(x, y, 1)
    residual = y - (slope*x + intercept)
    variance = float(np.sum((y-y.mean())**2))
    return {'sigma': float(slope),
            'fit_r2': float(1-np.sum(residual**2)/variance) if variance > 1e-20 else None}


def execute(cfg, *, case_dir=None):
    try:
        from native_ext import _sst_native
    except ImportError as ex:
        raise RuntimeError('Native Euler module missing; run run_all.cmd BACKEND_PREFLIGHT first. No Python fallback.') from ex
    if not hasattr(_sst_native, 'euler_twist_simulate'):
        raise RuntimeError('Native Euler module is stale; rebuild native/cpp/native.cpp before running.')
    if case_dir is not None:
        root = Path(case_dir)
        root.mkdir(parents=True, exist_ok=False)
        identity = hashlib.sha256(json.dumps(cfg,sort_keys=True).encode('utf-8')).hexdigest()
        def save_case(item):
            n = int(item['n'])
            path = root / f'n_{n:+d}.json'
            evidence = {'schema':'A080-NATIVE-CPP-PARTIAL-CASE-1',
                        'config_sha256':identity,'case':dict(item),
                        'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY'}
            with path.open('x',encoding='utf-8') as out:
                json.dump(evidence,out,indent=2,sort_keys=True)
                out.write('\n')
        callback = save_case
    else:
        callback = None
    data = dict(_sst_native.euler_twist_simulate(cfg, callback))
    cases = data['results']
    for item in cases:
        item['fit'] = fit_growth(item['times'], item['distance'])
    sigmas = {int(item['n']): item['fit']['sigma'] for item in cases}
    baseline = sigmas.get(0)
    for item in cases:
        s = item['fit']['sigma']
        item['delta_sigma'] = s-baseline if s is not None and baseline is not None else None
    eligible = [item for item in cases if item['n'] != 0 and item['delta_sigma'] is not None]
    best = min(eligible, key=lambda item: item['delta_sigma']) if eligible else None
    data.update({
        'schema': 'A080-EULER-TWIST-NATIVE-CPP-DIAGNOSTICS-2',
        'scientific_status': 'UNRESOLVED_DIAGNOSTIC_ONLY',
        'run_config': dict(cfg),
        'model': 'Native C++17 periodic unforced incompressible Euler; 2/3 dealiased FP64 FFT RK4',
        'controls': {'ribbon_only_initial_velocity_identical': True, 'physical_twist_odd': True},
        'core_quality': {'radius_at_least_four_cells': data['geometry']['core_cells'] >= 4,
                         'nonoverlapping_core': not data['geometry']['nominal_core_overlap']},
        'circulation_consistency': {},
        'circulation_verification': 'NOT_MEASURED_AFTER_SOLENOIDAL_PROJECTION',
        'internal_vorticity_winding': 'NOT_VERIFIED',
        'topology_dynamics': 'NOT_VERIFIED',
        'discovery': {'min_delta_sigma': best['delta_sigma'] if best else None,
                      'best_n_diagnostic': best['n'] if best else None},
    })
    return data


if __name__ == '__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--config',required=True)
    ap.add_argument('--output',required=True)
    args=ap.parse_args()
    cfg=json.loads(Path(args.config).read_text(encoding='utf-8'))
    result=execute(cfg)
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print('CPP_DIAGNOSTIC_ONLY',result['discovery'],'->',out)
