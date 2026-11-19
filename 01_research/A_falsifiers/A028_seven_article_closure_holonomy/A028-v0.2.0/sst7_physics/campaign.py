"""Preregistered, case-label-blind model screening; true CPU/GPU evidence separate.
The reveal mapping stays outside blind archive. All files hashed after writing.
"""
from __future__ import annotations
import argparse,hashlib,hmac,json,secrets,sys,zipfile
from pathlib import Path
import numpy as np
from .seeds import case_specs,seed_report
from .filament import from_npz,simulate,State

VERSION='v0.2.0'
OUTPUT_PREFIX='SST_7Article_Closure_Holonomy_Blind_Falsifier'

def hashfile(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def jsonwrite(path,content):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes((json.dumps(content,sort_keys=True,indent=2,allow_nan=False,default=str)+'\n').encode('utf8'))

def configs(profile):
    if profile=='smoke':return {'n':32,'ruban_final_time':.0002,'ruban_dt_max':.0001,'ring_final_time':.01,'ring_dt_max':.005,'max_steps':10}
    if profile=='pilot':return {'n':48,'ruban_final_time':.01,'ruban_dt_max':.0005,'ring_final_time':.5,'ring_dt_max':.01,'max_steps':1000}
    if profile=='extended':return {'n':96,'ruban_final_time':.05,'ruban_dt_max':.0005,'ring_final_time':4.,'ring_dt_max':.005,'max_steps':3000}
    raise ValueError(profile)

def prepare(out:Path,profile='smoke',key_hex=None):
    if out.exists() and any(out.iterdir()):raise FileExistsError('FROZEN_OR_EXISTING_OUTPUT: use new output folder')
    out.mkdir(parents=True,exist_ok=True)
    cfg=configs(profile);seed_specs=case_specs(cfg['n'])
    secret=bytes.fromhex(key_hex) if key_hex else secrets.token_bytes(32)
    mapping={};public=[]
    for name,spec in seed_specs.items():
        tag=hmac.new(secret,name.encode('utf8'),hashlib.sha256).hexdigest()[:16].upper()
        cid='C'+tag
        p=out/'blind'/'cases'/(cid+'.npz');p.parent.mkdir(parents=True,exist_ok=True)
        parts=spec['parts'];pts=np.concatenate([x['x'] for x in parts]);offs=np.cumsum([0]+[len(x['x']) for x in parts])
        np.savez_compressed(p,points=pts,offsets=np.asarray(offs,dtype=np.int32),
            gamma=np.array([x['gamma'] for x in parts]),core=np.array([x['core'] for x in parts]),
            lia=np.array([x['lia'] for x in parts]))
        mapping[cid]={'label':name,'units':spec['length_unit'],'hypothesis':spec['hypothesis'],
                      'parts':len(parts),'source_hash':hashfile(p)}
        public.append({'case_id':cid,'n_parts':len(parts),'source_sha256':hashfile(p),
                       'label_omitted':True,'split':'UNASSIGNED'})
    public.sort(key=lambda x:x['case_id'])
    # Stratified by opaque ID only: 2/7 holdout, fixed before scoring.
    k_holdout=max(1,round(len(public)*.30))
    for i,item in enumerate(public):item['split']='holdout' if i<k_holdout else 'train'
    reg={'version':VERSION,'profile':profile,'source_kind':'ANALYTIC_UNKNOT_AND_RUBAN_RECONSTRUCTION',
         'not_original_ruban_vertices':True,'blindness':'OPAQUE_LABELS_BUT_GEOMETRY_RECOGNIZABLE',
         'gates_frozen_before_score':{
           'G0_source_geometry':'finite vertices, 1+ components, source hash exact',
           'G1_numeric':'no nonfinite, no solver stop; impulse drift <5% and mesh ratio <25 are model diagnostics only',
           'G2_leapfrog':'4 axial order reversals + 2 radial reversals, full Euler material tube still missing',
           'G3_coupling':'growth ratio against isolated Ruban (requires revealed interpretation); >2 dt/grid settings',
           'G4_full_Euler':'independent CPU FP64 AND actually executed Intel XPU FP32; matched time, seeded inputs',
           'G5_field_pressure':'pressure/enstrophy/strain closure from genuine time-dependent fields, not geometry',
           'G6_dynamic_topology':'material vortex persistence + separation + 3D core convergence',
           'G7_clock':'phase eigenmode, operational clock, holonomy not inferred from coordinate crossings'},
         'config':cfg,'cases':public,'raw_source_provenance':seed_report(cfg['n']),
         'preregistration_SHA256':None}
    digest=hashlib.sha256(json.dumps({k:v for k,v in reg.items() if k!='preregistration_SHA256'},sort_keys=True).encode()).hexdigest()
    reg['preregistration_SHA256']=digest
    jsonwrite(out/'blind'/'preregistration.json',reg)
    jsonwrite(out/'private'/'REVEAL_MAPPING.json',{'secret_hex':secret.hex(),'mapping':mapping,'preregistration_SHA256':digest})
    return reg

def score(out:Path):
    out=Path(out)
    frozen=out/'blind/preregistration.json'
    if not frozen.is_file():raise FileNotFoundError('prepare first')
    reg=json.loads(frozen.read_text())
    dest=out/'blind'/'results';dest.mkdir(parents=True,exist_ok=False)
    cfg=reg['config'];rows=[]
    for c in reg['cases']:
        cid=c['case_id'];source=out/'blind'/'cases'/(cid+'.npz')
        if hashfile(source)!=c['source_sha256']:raise RuntimeError(f'FROZEN_INPUT_CHANGED {cid}')
        with np.load(source,allow_pickle=False) as data:s=from_npz(data)
        # Classify by source SI scale, not hidden mapping or case label.
        typical_core=float(np.median(s.core))
        is_si=typical_core<.01
        t=cfg['ring_final_time'] if is_si else cfg['ruban_final_time']
        dt=cfg['ring_dt_max'] if is_si else cfg['ruban_dt_max']
        d=dest/cid;d.mkdir()
        try:
            result=simulate(s,t,dt,cfg['max_steps'])
            series=result.pop('series');snapshots=result.pop('snapshots')
            paths=[np.concatenate(snap) for snap in snapshots]
            np.savez_compressed(d/'raw_history.npz',times=np.array([x['t'] for x in series]),
                points=np.stack(paths),offsets=np.cumsum([0]+[len(x) for x in s.parts]),
                z=np.array([[p['z_center'] for p in r['components']] for r in series]),
                r=np.array([[p['radius_mean'] for p in r['components']] for r in series]),
                shape_growth=np.array([r['shape_growth'] for r in series]))
            imp=float(result['impulse_relative_drift'])
            if result['leapfrog'] is None:leap='NOT_APPLICABLE'
            else:leap='CANDIDATE_SCREEN_ONLY' if result['leapfrog']['preliminary_leapfrog_candidate'] else 'NOT_OBSERVED_IN_WINDOW'
            res={'case_id':cid,'split':c['split'],'numerics':'SCREEN_PASS' if imp<.05 else 'SCREEN_NUMERICAL_WARNING',
                 'leapfrog':leap,'result':result,'scientific_verdict':'INDETERMINATE',
                 'not_a_full_Euler_test':True,'material_vorticity_unobserved':True,
                 'gpu_backend':'NOT_EXECUTED_IN_THIS_MODEL_SCREEN',
                 'raw_history_sha256':hashfile(d/'raw_history.npz')}
        except Exception as ex:
            res={'case_id':cid,'split':c['split'],'numerics':'FAILED_OR_STOPPED','error':str(ex),
                 'scientific_verdict':'INDETERMINATE','gpu_backend':'NOT_EXECUTED_IN_THIS_MODEL_SCREEN'}
        jsonwrite(d/'metrics.json',res)
        rows.append({'case_id':cid,'split':c['split'],'numerics':res['numerics'],
                     'leapfrog':res.get('leapfrog','NOT_EVALUABLE'),'scientific_verdict':'INDETERMINATE',
                     'metrics_sha256':hashfile(d/'metrics.json')})
    jsonwrite(dest/'opaque_scoring.json',{'version':VERSION,'model':'regularized_filament_plus_optional_LIA',
        'results':rows,'physical_euler':'NOT_EXECUTED','GPU':'NOT_EXECUTED',
        'scientific_verdict':'INDETERMINATE_NO_MATERIAL_VORTICITY_GPU_AND_CONVERGENCE'})
    freeze=hashfile(dest/'opaque_scoring.json')
    (out/'blind'/'freeze.sha256').write_bytes((freeze+'  results/opaque_scoring.json\n').encode('ascii'))
    return rows

def reveal(out:Path):
    out=Path(out);f=out/'blind/results/opaque_scoring.json';freeze=(out/'blind/freeze.sha256').read_text().split()[0]
    if hashfile(f)!=freeze:raise RuntimeError('REVEAL_REFUSED_FREEZE_MISMATCH')
    rows=json.loads(f.read_text())['results'];info=json.loads((out/'private/REVEAL_MAPPING.json').read_text())
    exposed=[]
    for row in rows:
        m=info['mapping'].get(row['case_id']);exposed.append({**row,**m})
    manifest={'rows':exposed,'freeze_sha256':freeze,'scientific_verdict':'INDETERMINATE',
              'qualification':'POSTHOC_LABEL_REVEAL_NOT_INDEPENDENT_EULER_FALSIFICATION'}
    jsonwrite(out/'revealed'/'revealed_summary.json',manifest)
    return manifest

def make_archive(out:Path):
    out=Path(out);parent=out.parent
    if not (out/'blind/freeze.sha256').is_file():raise RuntimeError('NO_FROZEN_BLIND_RESULTS')
    archbase=f'{OUTPUT_PREFIX}_{VERSION}_outputs'
    canonical_output=f'{OUTPUT_PREFIX}_{VERSION}-outputs'
    if out.name!=canonical_output:
        import re
        safe=re.sub(r'[^A-Za-z0-9_.-]+','_',out.name)[:88]
        archbase += '_'+safe
    blind=parent/(archbase+'_BLIND.zip');revealed=parent/(archbase+'_REVEALED.zip')
    if blind.exists() or revealed.exists():raise FileExistsError('archives exist: do not overwrite')
    for dest,scope in ((blind,'blind'),(revealed,'revealed')):
        with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            bases=[out/'blind'] if scope=='blind' else [out/'revealed',out/'private']
            for base in bases:
                for p in sorted(base.rglob('*')):
                    if p.is_file():z.write(p,p.relative_to(out))
        (Path(str(dest)+'.sha256')).write_bytes((hashfile(dest)+'  '+dest.name+'\n').encode('ascii'))
    return blind,revealed

def main():
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['prepare','score','reveal','archive','full'])
    p.add_argument('--profile',choices=['smoke','pilot','extended'],default='smoke')
    p.add_argument('--out',default=None)
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    out=Path(a.out).resolve() if a.out else (root.parent/(f'{OUTPUT_PREFIX}_{VERSION}-outputs')).resolve()
    try:
        if a.stage in ('prepare','full'):
            reg=prepare(out,a.profile);print('[SST7] PREREG:',reg['preregistration_SHA256'],flush=True)
        if a.stage in ('score','full'):
            rows=score(out);print('[SST7] MODEL SCREEN:',len(rows),'cases; PHYSICAL EULER NOT EXECUTED',flush=True)
        if a.stage in ('reveal','full'):
            result=reveal(out);print('[SST7] REVEALED:',len(result['rows']),'cases',flush=True)
        if a.stage in ('archive','full'):
            print('[SST7] ARCHIVES:',*[str(v) for v in make_archive(out)],flush=True)
    except Exception as e:
        print('[SST7] STOP:',str(e),file=sys.stderr);raise
if __name__=='__main__':main()
