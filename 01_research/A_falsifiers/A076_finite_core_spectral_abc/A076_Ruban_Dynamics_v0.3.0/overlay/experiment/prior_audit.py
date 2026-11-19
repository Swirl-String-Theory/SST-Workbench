"""Read-only v0.2.0 FULL audit. Never rewrites the original BLIND evidence.

Corrects invalid A-positive caused by v0.2.0 events_of() checking fields
'equilibrium_gate_ok' and 'mode_overlap_prev' which the candidate schema lacks.
"""
from __future__ import annotations
import json,zipfile
from pathlib import Path
from .dynamics_engine import sha,PRIOR_SHA

REQUIRED=[64,96,128,160,192]

def inspect_prior(root):
    root=Path(root);f=root/'input'/'A076_v0.2.0_FULL_BLIND.zip'
    if sha(f)!=PRIOR_SHA:raise RuntimeError('PRIOR FULL archive SHA256 mismatch')
    events={}
    with zipfile.ZipFile(f) as z:
        if z.testzip() is not None:raise RuntimeError('Prior FULL corrupt ZIP entry')
        verdict=json.loads(z.read('abc_science/ABC_VERDICT.json'))
        summary=json.loads(z.read('RUN_SUMMARY.json'))
        if summary.get('mode')!='FULL':raise RuntimeError('Prior run not FULL')
        if summary.get('backend_2of3')!='EXECUTION_CONTRACT_PASS':raise RuntimeError('Prior backend evidence incomplete')
        for n in REQUIRED:
            data=json.loads(z.read(f'abc_science/case_resolution_N{n}.json'))
            rows=data['result'].get('rows',[])
            if not rows or any(not x.get('fourier_quality_gate_ok') for x in rows):
                raise RuntimeError(f'Prior FULL missing qualified rows for N={n}')
            ev=[]
            for v in data['result'].get('candidates',[]):
                if v.get('kind')!='fourier_sector_growth_transition' or v.get('dominant_abs_m')!=2:continue
                if not v.get('quality_gate'):continue
                bracket=v.get('q_bracket')
                if not isinstance(bracket,list) or len(bracket)!=2 or bracket[0]>=bracket[1]:continue
                if float(v.get('growth_abs_a',0))<=float(v.get('growth_rate_floor',1e-8)) and float(v.get('growth_abs_b',0))<=float(v.get('growth_rate_floor',1e-8)):
                    continue
                ev.append({'q_bracket':bracket,'branch':v.get('branch'),
                           'branches':v.get('canonical_branches',[]),
                           'weight':v.get('dominant_abs_m_weight'),
                           'overlap':v.get('overlap'),'transition_direction':v.get('transition_direction')})
            events[str(n)]=ev
        zoom=json.loads(z.read('abc_science/Q_ZOOM_SUMMARY.json'))
        rubric=json.loads(z.read('abc_science/RUBAN_BRIDGE.json'))
    false_positive=verdict.get('A')=='A_SUPPORTED_WITHIN_GRID_SCOPE' and bool(events['160']) and bool(events['192'])
    return {
      'schema':'A076-PRIOR-FULL-RECHECK-1','prior_zip_sha256':PRIOR_SHA,
      'source_mode':'FULL','original_classification':{k:verdict.get(k) for k in ('A','B','C')},
      'raw_m2_growth_events':events,
      'retraction':{'incorrect_A_positive':false_positive,
        'reason':'Original helper filters absent candidate keys equilibrium_gate_ok/mode_overlap_prev; high-N raw resolved events exist.'},
      'corrected_A':'UNRESOLVED' if false_positive else verdict.get('A','UNRESOLVED'),
      'corrected_B':'UNRESOLVED' if zoom.get('summary',{}).get('status')!='CONVERGENT_BRACKET_DIAGNOSTIC_ONLY' else verdict.get('B'),
      'corrected_C':'C_NOT_EVALUATED',
      'zoom':zoom.get('summary',{}),
      'ruban_analytic_seed_only':rubric.get('geometry_status'),
      'note':'No target matching, no extrapolated roots from duplicated events; this is retrospective validity repair.'
    }
