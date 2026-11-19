#!/usr/bin/env python3
"""Read-only A080-v0.3.13 winding receipt comparator, no physics certification.

Modes: spatial (only grid N varies), arclength (only RK4 step fraction varies),
interpolation (only interpolation order varies), mirror (chirality and n sign).
Checks archive SHA-256 sidecars and every internal manifest entry; refuses
missing, partial or mismatched source/physical configuration.
"""
import argparse,hashlib,json,math,zipfile
from pathlib import Path

SCHEMA='A080-WINDING-NUMERICAL-COMPARISON-1'
def sha(b):return hashlib.sha256(b).hexdigest()
def load(path):
    p=Path(path)
    if not p.is_file():raise FileNotFoundError(p)
    sidecar=Path(str(p)+'.sha256')
    if sidecar.is_file():
        s=sidecar.read_text('utf8').split()[0]
        if s!=sha(p.read_bytes()):raise RuntimeError('INVALID_EXTERNAL_SHA256 '+str(p))
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or any(v.startswith('/') or '..' in Path(v).parts for v in names):
            raise RuntimeError('UNSAFE_OR_DUPLICATE_ARCHIVE_ENTRY')
        man=json.loads(z.read('OUTPUT_MANIFEST.json'))
        declared={v['path']:v for v in man['files']}
        actual=set(names)-{'OUTPUT_MANIFEST.json'}
        if set(declared)!=actual:raise RuntimeError('ARCHIVE_FILE_LIST_MISMATCH')
        for name,e in declared.items():
            raw=z.read(name)
            if len(raw)!=e['size'] or sha(raw)!=e['sha256']:
                raise RuntimeError('INTERNAL_FILE_SHA256_OR_LENGTH_MISMATCH '+name)
        result=json.loads(z.read('VORTICITY_WINDING_GATE.json'))
        cfg=json.loads(z.read('CAMPAIGN_CONFIG.json'))
        if result.get('schema')!='A080-PROJECTED-VORTICITY-WINDING-GATE-1':
            raise RuntimeError('WRONG_GATE_SCHEMA')
        if result['evidence_sha256']!=sha(json.dumps({k:v for k,v in result.items() if k!='evidence_sha256'},
                  sort_keys=True,allow_nan=False,separators=(',',':')).encode()):
            raise RuntimeError('WINDING_RECEIPT_TAMPERED')
        if cfg['N']!=result['configuration']['N']:raise RuntimeError('CONFIG_MISMATCH')
        return {'file_sha256':sha(p.read_bytes()),'file':p.name,'result':result,'config':cfg}

def compare(a,b,mode='spatial',tolerance=0.10):
    if mode not in ('spatial','arclength','interpolation','mirror') or not 0<tolerance<1:
        raise ValueError('Invalid mode or tolerance')
    ca=a['result']['configuration'];cb=b['result']['configuration']
    varied={'spatial':{'N'},'arclength':{'step_fraction','step_length'},
            'interpolation':{'interpolation_order'},'mirror':{'chirality'}}[mode]
    for k in set(ca)|set(cb):
        if k in varied or k=='step_length':continue
        if ca.get(k)!=cb.get(k):
            raise ValueError('UNMATCHED_PHYSICAL_OR_TRACER_SETTINGS '+str(k))
    # step_length changes with N in spatial mode, by design.
    changed={'spatial':ca['N']!=cb['N'],
             'arclength':ca['step_fraction']!=cb['step_fraction'],
             'interpolation':ca['interpolation_order']!=cb['interpolation_order'],
             'mirror':ca['chirality']!=cb['chirality']}[mode]
    if not changed:raise ValueError('NO_CONTROLLED_VARIABLE_CHANGE_FOR_'+mode)
    ra=a['result'];rb=b['result']
    if ra['status']!='FINITE_PASS_PROJECTED_VORTICITY_MEASURED' or rb['status']!='FINITE_PASS_PROJECTED_VORTICITY_MEASURED':
        raise ValueError('INCOMPLETE_FIELDLINE_MEASUREMENT')
    fa={r['n']:r for r in ra['fields']};fb={r['n']:r for r in rb['fields']}
    if {(-n if mode=='mirror' else n) for n in fa}!=set(fb):
        raise ValueError('TWIST_SET_MISMATCH')
    rows=[];greatest=0
    for n,row in fa.items():
        pair=-n if mode=='mirror' else n
        r=fb[pair]
        if row['successful_seeds']!=row['total_seeds'] or r['successful_seeds']!=r['total_seeds']:
            raise ValueError('UNQUALIFIED_SEED_COUNT')
        measured_a=row['relative_to_n0'];measured_b=r['relative_to_n0']
        if measured_a is None or measured_b is None:raise ValueError('MISSING_NUMERIC_WINDING')
        deviation=(measured_a+measured_b) if mode=='mirror' else measured_a-measured_b
        greatest=max(greatest,abs(deviation))
        rows.append({'n_a':n,'n_b':pair,'measured_a':measured_a,'measured_b':measured_b,
            'absolute_paired_difference':abs(deviation)})
    return {'schema':SCHEMA,'status':'PASS_NUMERICAL_DIAGNOSTIC_ONLY' if greatest<=tolerance else 'FAIL_NUMERICAL_DIAGNOSTIC',
        'mode':mode,'maximum_absolute_winding_difference_in_turns':greatest,
        'absolute_tolerance_in_turns':tolerance,'rows':rows,
        'run_a_file_sha256':a['file_sha256'],'run_b_file_sha256':b['file_sha256'],
        'science_certified':False,'physical_integer_winding_certified':False,
        'falsifier_status':'UNRESOLVED','note':'Finite-pass rotation convergence only; not invariant topological winding or Euler time persistence.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-a',required=True,type=Path);p.add_argument('--run-b',required=True,type=Path)
    p.add_argument('--mode',choices=('spatial','arclength','interpolation','mirror'),required=True)
    p.add_argument('--tolerance',type=float,default=.10)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    result=compare(load(a.run_a),load(a.run_b),a.mode,a.tolerance)
    if a.output.exists():raise FileExistsError('REFUSE_OVERWRITE_EXISTING_COMPARISON')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n','utf-8')
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result['status']=='PASS_NUMERICAL_DIAGNOSTIC_ONLY' else 3
if __name__=='__main__':raise SystemExit(main())
