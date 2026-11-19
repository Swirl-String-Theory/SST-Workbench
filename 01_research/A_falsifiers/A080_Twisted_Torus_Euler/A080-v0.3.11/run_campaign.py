"""Automated, create-only refinement campaign. Remains UNRESOLVED until independent
Euler implementation, twist-field-line reconstruction, and topology gates exist.
"""
from __future__ import annotations
import argparse,hashlib,json,math,datetime,zipfile
from pathlib import Path
from experiment.euler_cpp import execute

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--config',default='configs/full_protocol.json')
    ap.add_argument('--mode',choices=['SPATIAL','TEMPORAL','PERTURB','FULL'],default='SPATIAL')
    ap.add_argument('--output-parent',default='..')
    a=ap.parse_args();root=Path(__file__).resolve().parent
    base=json.loads((root/a.config).read_text(encoding='utf-8'))
    pplan=json.loads((root/'configs/verification_plan.json').read_text())
    modes=[]
    if a.mode in ('SPATIAL','FULL'):
        modes += [(f'spatial_N{N}',{'N':N}) for N in pplan['spatial_levels']]
    if a.mode in ('TEMPORAL','FULL'):
        modes += [(f'temporal_x{fac}',{'N':base['N'],'dt_max':base['dt_max']*fac}) for fac in pplan['temporal_halving']]
    if a.mode in ('PERTURB','FULL'):
        modes += [(f'pert_{mode}_e{amp:g}',{'perturbation_mode':mode,'epsilon':amp}) for mode in ('k1','k2') for amp in pplan['perturbation_amplitudes']]
    timestamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    parent=Path(a.output_parent).resolve();parent.mkdir(parents=True,exist_ok=True)
    name=f'A080_Twisted_Torus_Euler_Growth_v0.3.8_{a.mode.lower()}_{timestamp}_outputs'
    out=parent/name;out.mkdir(exist_ok=False)
    checks=[];errors=[];results={}
    for idx,(name,change) in enumerate(modes,1):
        cfg={**base,**change}
        print(f'[{idx}/{len(modes)}] {name} N={cfg["N"]} dt_max={cfg["dt_max"]}',flush=True)
        try:
            data=execute(cfg,case_dir=out/(name+'_cpp_cases'))
            file=out/(name+'.json')
            file.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
            results[name]={c['n']:c['delta_sigma'] for c in data['results']}
            quality={'core_cells':data['geometry']['core_cells'],
                     'nonlocal_gap':data['geometry']['min_nonlocal_centerline_gap'],
                     'core_overlap':data['geometry']['nominal_core_overlap'],
                     'max_energy_drift':max(abs(c['energy_drift_relative']) for c in data['results']),
                     'max_helicity_drift':max(abs(c['helicity_drift_relative']) for c in data['results']),
                     'steps':{str(c['n']):c['steps'] for c in data['results']},
                     'max_relative_circulation_shift':max((abs(v-1.) for v in data['circulation_consistency'].values()),default=None)}
            checks.append({'case':name,'config':cfg,'data_file':file.name,'data_sha256':digest(file),'quality':quality})
        except Exception as e:
            errors.append({'case':name,'error_type':type(e).__name__,'message':str(e)})
            (out/(name+'.error.txt')).write_text(f'{type(e).__name__}: {e}\n')
            print(f'[ERROR] {name} {e}',flush=True)
    tol={'abs_floor':0.002,'spatial_rel':0.10,'temporal_rel':0.05}
    base_gates=[]
    for x in checks:
        q=x['quality'];base_gates.append({'case':x['case'],'core_resolved':q['core_cells']>=pplan['minimum_core_cells'],
           'core_separated':not q['core_overlap'],
           'circulation_matched_to_1pct':(q['max_relative_circulation_shift'] is not None and q['max_relative_circulation_shift']<=0.01),
           'energy_conserved':q['max_energy_drift']<=pplan['max_relative_energy_drift'],
           'helicity_conserved':q['max_helicity_drift']<=pplan['max_relative_helicity_drift_nonzero']})
    comparisons={}
    for label,ordered,rel in [
         ('spatial',[f'spatial_N{n}' for n in pplan['spatial_levels']],tol['spatial_rel']),
         ('temporal',[f'temporal_x{fac}' for fac in pplan['temporal_halving']],tol['temporal_rel'])]:
        if all(x in results for x in ordered) and all(all(v is not None for v in results[x].values()) for x in ordered):
            n_vals=[n for n in base['n_values'] if n!=0]
            delta={str(n):[results[k][n] for k in ordered] for n in n_vals}
            comparisons[label]={'candidate_differences':delta,'pairwise_gate':{
              str(n): all(abs(v[j]-v[j+1])<=max(rel*abs(v[j+1]),tol['abs_floor']) for j in range(len(v)-1))
                for n,v in ((n,delta[str(n)]) for n in n_vals)}}
            if label=='temporal':
                st=[next(x['quality']['steps']['0'] for x in checks if x['case']==k) for k in ordered]
                comparisons[label]['n0_step_counts']=st
                comparisons[label]['actual_dt_refined']=st[0]<st[1]<st[2]
        else:comparisons[label]={'status':'NOT_COMPLETED_OR_GROWTH_FIT_UNQUALIFIED'}
    status='UNRESOLVED_DIAGNOSTIC_ONLY'
    report={'schema':'A080-REFINEMENT-CAMPAIGN-1','scientific_status':status,
      'reason':'Native C++ Euler is implemented, but held-out physics, convergence, measured winding, topology and production admission remain UNRESOLVED.',
      'mode':a.mode,'tests_completed':len(checks),'tests_planned':len(modes),'errors':errors,
      'quality_gates':base_gates,'comparisons':comparisons,
      'source_sha256':digest(root/'native/cpp/native.cpp'),
      'verification_plan_sha256':digest(root/'configs/verification_plan.json')}
    (out/'CAMPAIGN_SUMMARY.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    files={p.name:digest(p) for p in out.iterdir() if p.is_file()}
    (out/'FILE_MANIFEST.json').write_text(json.dumps(files,indent=2,sort_keys=True)+'\n')
    archive=parent/(out.name+'.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(out.iterdir()):z.write(p,p.relative_to(parent))
    (parent/(archive.name+'.sha256')).write_text(digest(archive)+'  '+archive.name+'\n')
    print(json.dumps({'result':'UNRESOLVED_DIAGNOSTIC_ONLY','cases':len(checks),'errors':len(errors),'outputs':str(out),'archive':str(archive)},indent=2))

if __name__=='__main__':main()
