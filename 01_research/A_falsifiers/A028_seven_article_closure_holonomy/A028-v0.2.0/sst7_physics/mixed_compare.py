"""Frozen, non-certifying comparison of seven mixed Euler scenarios.

Never infer material-tube survival, perturbation growth, Floquet stability or
leapfrogging from Euler energy, passive tracer paths or unlabelled peaks.
"""
from __future__ import annotations
import argparse,json
from pathlib import Path
from .campaign import jsonwrite
from .mixed_euler import MODES


def summarize(root):
    root=Path(root)
    cases={}
    missing=[]
    for mode in MODES:
        cases[mode]={}
        for backend in ('cpu','xpu'):
            p=root/mode/backend/'RUN_MANIFEST.json'
            if not p.is_file():
                missing.append(str(p));continue
            m=json.loads(p.read_text(encoding='utf8'))
            if m.get('scenario')!=mode or (backend=='xpu' and not m.get('gpu_scientific_executed')):
                cases[mode][backend]={'status':'FAIL_MANIFEST_OR_GPU_EXECUTION'}
                continue
            snapshots=m.get('snapshots',[])
            def rel(key):
                if len(snapshots)<2 or float(snapshots[0][key])==0:return None
                return (float(snapshots[-1][key])-float(snapshots[0][key]))/abs(float(snapshots[0][key]))
            cases[mode][backend]={'status':'NUMERICAL_DIAGNOSTICS_ONLY',
                'source_backend':m.get('backend_actually_executed'),
                'relative_energy_drift':rel('field_energy'),
                'relative_helicity_drift':rel('field_helicity'),
                'relative_enstrophy_change':rel('field_enstrophy'),
                'retained_spectral_core_cells':m.get('retained_spectral_core_cells'),
                'core_adequacy':m.get('core_adequacy'),
                'material_vorticity_identity':'NOT_MEASURED',
                'perturbation_growth_rate':'NOT_MEASURED'}
    return {'version':'v0.2.0','scenarios':cases,'missing':missing,
            'hypothesis':'Stabilization and repeated material-vorticity leapfrogging under coupled incompressible Euler',
            'physical_stability':'UNRESOLVED', 'leapfrog_material_core':'UNRESOLVED',
            'representation_holonomy':'UNRESOLVED',
            'reason':'Energy conservation and 3D vorticity peak motion cannot certify material-core identity or restoration; a perturbation ensemble, material tube trackers and converged multi-axis Euler runs are required.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();v=summarize(a.root);jsonwrite(a.out,v)
    print(json.dumps({'missing':len(v['missing']),'physical_stability':v['physical_stability'],
       'material_leapfrogging':v['leapfrog_material_core']},indent=2))
    if v['missing'] or any(c.get('status')!='NUMERICAL_DIAGNOSTICS_ONLY' for v0 in v['scenarios'].values() for c in v0.values()):
        raise SystemExit(3)
if __name__=='__main__':main()
