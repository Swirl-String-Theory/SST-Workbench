"""Adaptive bracket refinement of *already detected* m=2 ring transitions.

The reported location is always an INTERVAL of finite grid width, never an
apparent machine-precision root from growth-floor interpolation.
"""
from __future__ import annotations
import hashlib,json,math,time
from pathlib import Path
from .finite_core_spectral.fourier import fourier_scan


def growth_brackets(scan):
    matches=[]
    for c in scan.get('candidates',[]):
        if (c.get('kind')=='fourier_sector_growth_transition'
             and c.get('dominant_abs_m')==2 and c.get('q_bracket')
             and c.get('quality_gate') is True
             and c.get('mode_overlap_prev',c.get('overlap',0))>=.8):
            pair=tuple(map(float,c['q_bracket']))
            if pair not in matches: matches.append(pair)
    return sorted(matches)


def separation(a,b):
    """Distance between closed intervals, zero if they overlap."""
    return max(0.0, a[0]-b[1], b[0]-a[1])


def summarise_brackets(rows):
    required=(96,128,160,192)
    by_n={int(k):v['refined_brackets'] for k,v in rows.items() if v.get('status')=='MEASURED'}
    unique=all(k in by_n and len(by_n[k])==1 for k in required)
    if not unique:
        return {'status':'UNRESOLVED','reason':'Missing or non-unique m=2 bracket at required resolutions; no root invented',
                'brackets_by_n':by_n,'required':list(required)}
    a=by_n[160][0];b=by_n[192][0]
    sep=separation(a,b)
    all_lo=max(by_n[k][0][0] for k in required)
    all_hi=min(by_n[k][0][1] for k in required)
    return {'status':'CONVERGENT_BRACKET_DIAGNOSTIC_ONLY' if sep<=.005 and all_lo<=all_hi else 'NOT_CONVERGED',
            'interval_separation_N160_N192':sep,'tolerance':.005,
            'all_N_intersection':[all_lo,all_hi] if all_lo<=all_hi else None,
            'brackets_by_n':by_n,'requires_independent_spatial_model_and_full_field_gates':True}


def run_zoom(dst, coarse, settings, cfg_base, *, force_python=False):
    """Runs only in FULL, native required, saves each unique resolution's zoom.

    Coarse data select *where to measure*, never a target value; each zoom
    retains a finite grid bracket, no numerical precision amplification.
    """
    from .abc_compute import canonical_json, shaval
    dst=Path(dst);out={}
    for x in coarse:
        if x['axis']!='resolution' or x['value'] not in (96,128,160,192):continue
        n=int(x['value']);raw=growth_brackets(x['result'])
        if len(raw)!=1:
            out[str(n)]={'status':'UNRESOLVED','coarse_brackets':raw,
                          'reason':'Missing or multiple coarse brackets; cannot choose a target'}
            continue
        lo,hi=raw[0];step=.0025
        # 4x refinement inside registered parent bracket + one buffer cell.
        qmin=round(lo-.005,8);qmax=round(hi+.005,8)
        cfg={**cfg_base,'n_nodes':n,'q_min':qmin,'q_max':qmax,'q_step':step}
        key=shaval({'config':cfg,'settings':settings.__dict__,'force_python':force_python,
                    'coarse_bracket':raw[0],'method':'parent bracket plus one 0.005 buffer each side'})
        dest=dst/f'zoom_N{n}.json'
        if dest.exists():
            dat=json.loads(dest.read_text())
            if dat.get('input_hash')!=key:raise RuntimeError('zoom file hash mismatch: '+str(dest))
            scan=dat['result']
        else:
            print(f'[ABC][ZOOM] N={n} q=[{qmin},{qmax}] dq={step} native full Jacobian',flush=True)
            start=time.monotonic()
            scan=fourier_scan(cfg,settings,force_python=force_python,progress=True,
                              use_c4_accel=False,audit_c4_accel=True)
            scan['elapsed_seconds']=time.monotonic()-start
            dest.write_text(json.dumps({'input_hash':key,'coarse_bracket':raw[0],
                              'config':cfg,'result':scan},indent=2,allow_nan=False)+'\n')
        brackets=growth_brackets(scan)
        backends=sorted({r.get('backend') for r in scan['rows']})
        out[str(n)]={'status':'MEASURED' if backends==['cpp'] else 'DIAGNOSTIC_PYTHON',
                     'coarse_brackets':raw,'refined_brackets':brackets,
                     'native_backends':backends,'q_step':step,
                     'actual_coverage':[qmin,qmax],'elapsed_seconds':scan.get('elapsed_seconds')}
    conclusion=summarise_brackets(out)
    result={'schema':'A076-QZOOM-1','per_resolution':out,'summary':conclusion,
            'note':'Interval boundaries only; no continuum value or nonlinear stability implied'}
    (dst/'Q_ZOOM_SUMMARY.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result
