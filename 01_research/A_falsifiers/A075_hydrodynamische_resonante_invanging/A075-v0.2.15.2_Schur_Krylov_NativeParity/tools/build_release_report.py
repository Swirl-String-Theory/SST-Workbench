"""Make a truthful app_07 report of v0.2.15.1 *source migration*, not a new scientific run."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def obj(p):return json.loads(Path(p).read_text(encoding='utf8'))
def make_contract():
    from canonical_basis import status
    st=status();prov=ROOT/'provenance'
    summ=obj(prov/'PARENT_N1280_SCIENTIFIC_ASSESSMENT.json')
    trials=obj(prov/'PARENT_N1280_LINEAR_SOLVER_TRIALS.json')
    base=obj(ROOT/'STANDARD_BASIS.json')
    ev=[]
    exact_evidence_paths={}
    def add(id,path,kind):
        path=ROOT/path
        exact_evidence_paths[id]=str(path.relative_to(ROOT))
        ev.append({'id':id,'kind':kind,'origin':'SOURCE_'+id.upper(),
                   'sha256':sha(path),'verification':'VERIFIED_LOCAL_SHA256',
                   'note':'Local source-byte hash only, no independent scientific validation.'})
    for id,path,kind in [
       ('canonical_archive','vendor/SST_Falsifier_Framework_v1.1.2-CANONICAL_FROZEN.zip','framework_original_archive'),
       ('canonical_freeze','vendor/FRAMEWORK_CANONICAL_FREEZE.json','source_release_attestation'),
       ('euler_manifest','provenance/EULER_GENERATOR_v0.4.0_SOURCE_FILE_MANIFEST.json','pinned_generator_manifest_only'),
       ('seed','inputs/a007/RUBAN_T23_B0_0p154_N2048_EQUAL_ARCLENGTH.xyz','original_A007_seed'),
       ('original_eq9','source_evidence/A075_v029_ruban_filament.py','parent_source_evidence'),
       ('parent_assessment','provenance/PARENT_N1280_SCIENTIFIC_ASSESSMENT.json','previous_release_not_new_run'),
       ('parent_gmres','provenance/PARENT_N1280_LINEAR_RESIDUAL_SERIES.csv','previous_release_not_new_run'),
       ('parent_jvp','provenance/PARENT_N1280_JVP_HOLDOUT.json','previous_release_not_new_run'),
       ('parent_singulars','provenance/PARENT_N1280_RESTRICTED_SINGULAR_VALUES.json','previous_release_not_new_run')]:add(id,path,kind)
    gat=[]
    def g(id,question,s,ref,just):gat.append({'id':id,'question':question,'status':s,'evidence_refs':ref,'justification':just})
    g('G0_CANONICAL_SOURCE','Exact source manifest integrity','PASS',['canonical_archive','canonical_freeze'],f"163/163 files SHA-256 verified; external attestation; canonical source version 1.1.2. No device execution")
    g('G1_SEED_SOURCE','Exact A007 and Eq9 provenance','PASS',['seed','original_eq9'],'2048 equal-arclength Ruban trefoil, SHA-256 and original Eq.9 source hash both verified')
    g('G2_EULER_SOURCE_MANIFEST','Euler generator v0.4.0 pin','PASS',['euler_manifest'],'Only the 208-entry release manifest is pinned; installed generator runtime NOT VERIFIED')
    g('G3_EULER_LOCAL_EXECUTION','Euler 3D physical trajectory computation','NOT_EXECUTED',['euler_manifest'],'Requires local generator v0.4.0 and separate physical dynamics run')
    g('G4_PY_SCIENCE','Python FP64 science in THIS PATCH','NOT_EXECUTED',['parent_assessment'],'The displayed N1280 pilot was measured in parent v0.2.15, not rerun in v0.2.15.1')
    g('G5_CPP_SCIENCE','Independent C++ FP64 A075 solver','NOT_EXECUTED',[],'No actual A075 C++ GL4 Jacobian/Newton implementation executed')
    g('G6_INTEL_DD32_SCIENCE','Independent Intel Arc native DD32 A075 solver','NOT_EXECUTED',[],'DD32 A075 solver kernel absent; generic framework GPU probe is not sufficient')
    g('G7_NVIDIA_CUDA_SCIENCE','Independent NVIDIA CUDA native FP64 A075 solver','NOT_EXECUTED',[],'Only an optional parity executable has been implemented; not run and not whole solver')
    g('G8_TWO_LANES','Scientific reference + GPU validation','BLOCKED',['parent_assessment'],'No real newly executed independent GPU science lane, so cannot satisfy required dual validation')
    g('G9_FRAMEWORK_FREEZE_FULL','Official v1.1.2 FREEZE/FULL/CERTIFY','NOT_EXECUTED',['canonical_archive'],'Generator staging is not an official scientific framework execution')
    g('G10_EQUILIBRIUM','Exact qualified relative equilibrium','UNRESOLVED',['parent_assessment'],'Inherited parent GMRES true linear r ~0.97356 > 0.02; epsilon ~5.96e-7 > 1e-8')
    g('G11_SPECTRUM','Gauge-corrected linear stability spectrum','BLOCKED',['parent_assessment'],'No three independent qualified base equilibria')
    series=[]
    rows=list(csv.DictReader((prov/'PARENT_N1280_LINEAR_RESIDUAL_SERIES.csv').open(encoding='utf8')))
    for trial in sorted({r['trial'] for r in rows}):
        sub=[r for r in rows if r['trial']==trial]
        if len(sub)>1:
            series.append({'name':'Inherited v0.2.15 GMRES callback diagnostic - '+trial,
             'x':[float(row['krylov_index']) for row in sub],
             'y':[float(row['relative_linear_residual_callback']) for row in sub],
             'x_label':'Krylov iteration','y_label':'Recorded relative callback residual',
             'source_evidence':'parent_gmres','note':'Parent run only; this is callback residual, NOT a new true original-system residual. Final true r is separately in parent solver trials.'})
    jv=obj(prov/'PARENT_N1280_JVP_HOLDOUT.json')[-1]['results']
    series.append({'name':'Inherited v0.2.15 Jv versus central finite differences','x':[float(r['step_scale']) for r in jv],
                   'y':[float(r['central_fd_rel_jvp_error']) for r in jv],
                   'x_label':'Central difference step','y_label':'Relative Jv error','source_evidence':'parent_jvp',
                   'note':'Historical pilot, no new Newton iteration in patch release.'})
    spec=obj(prov/'PARENT_N1280_RESTRICTED_SINGULAR_VALUES.json')
    series.append({'name':'Inherited restricted JQ singular values (NOT full J)','x':list(range(1,len(spec['restricted_singular_values_JQ'])+1)),
      'y':list(map(float,spec['restricted_singular_values_JQ'])),'x_label':'Restricted index','y_label':'Singular value',
      'source_evidence':'parent_singulars','note':'Restricted 12-dimensional subspace only; cannot establish full Jacobian nullity.'})
    return {'contract_version':'1.0.0','report_id':'A075_v02151_CANONICAL_SOURCE_MIGRATION',
       'family':{'catalog_id':'A075','version':'v0.2.15.1','title':'Ruban T(2,3) Jacobian--Krylov canonical basis migration','plugin':'generic','source_path':'A075-v0.2.15.1_Canonical_Frozen_Basis'},
       'framework':{'name':'SST Falsifier Framework','version':'1.1.2-CANONICAL_FROZEN','verification_status':'SOURCE_VERIFIED; SCIENCE_NOT_RUN','reporter_role':'RENDER_ONLY_NO_SCIENCE_PROMOTION','manifest_sha256':base['framework']['source_manifest_sha256']},
       'research':{'question':'Can the verified Ruban T(2,3) Jacobian-Krylov falsifier be migrated non-destructively onto Framework 1.1.2 Canonical Frozen and Euler Generator 0.4.0, preserving strict dual-lane scientific evidence requirements?',
         'hypothesis':'Source pinning and production software provenance are necessary, but cannot establish a converged equilibrium or stability in absence of independent scientific backend execution.',
         'falsification_criterion':'Refuse promotion whenever any pinned SHA, required generator source, real reference and GPU science lane, true linear residual or equilibrium gate is missing.',
         'scope':'Software source migration only. Parent numerical results are inherited evidence, not current-release measurements. Ruban regularized filament is not 3D Euler.'},
       'methods':[{'name':'Source and origin identity','description':'Verify 163 exact Canonical Frozen framework sources, external freeze attestation, 208-entry Euler v0.4.0 source manifest, exact A007 seed, and historical Eq.9 source.',
        'equations':[{'latex':r'\mathrm{SHA256}(f_i)=h_i\quad\forall i\in\mathrm{FrozenManifest}','status':'DEFINED','caption':'Cryptographic source-inventory equality, not a physical test.'}]},
       {'name':'Two distinct scientific backend validation paths','description':'Mandatory Python FP64 or independently executed C++ reference lane AND Intel Arc DD32 or NVIDIA CUDA native FP64 lane. GPU and CPU must operate on same physical input and demonstrate independent kernel parity.',
       'equations':[{'latex':r'\epsilon_{\mathrm{GPU/ref}}=\frac{\|F_{\mathrm{GPU}}-F_{\mathrm{ref}}\|_2}{\max(\|F_{\mathrm{ref}}\|_2,\epsilon_0)}','status':'DEFINED','caption':'Pairwise parity is a necessary but insufficient condition for physical validation.'}]},
       {'name':'Original Newton-Krylov criteria','description':'Parent v0.2.15 uses the genuine Gauss-Legendre GL4 normal-form equation; numerical benchmark is inherited only.',
        'equations':[{'latex':r'J(y)\Delta y=-F(y),\qquad r_{\mathrm{lin}}=\frac{\|J\Delta y+F\|_2}{\|F\|_2}\leq 0.02','status':'STANDARD','caption':'True unpreconditioned original-system linear residual.'}]}],
       'evidence':ev,
       'runs':[{'id':'PARENT_PY_N1280','backend':'Python FP64 (v0.2.15 historical)','status':'COMPLETED_EXPLORATORY','evidence_refs':['parent_assessment','parent_gmres'],'note':'Inherited exact previous-run evidence; not executed for v0.2.15.1'},
               {'id':'PATCH_PY_REFERENCE','backend':'Python FP64','status':'NOT_EXECUTED','evidence_refs':[]},
               {'id':'PATCH_CPP_REFERENCE','backend':'C++ FP64','status':'NOT_EXECUTED','evidence_refs':[]},
               {'id':'PATCH_INTEL_ARC_DD32','backend':'Intel Arc native DD32','status':'NOT_EXECUTED','evidence_refs':[]},
               {'id':'PATCH_NVIDIA_CUDA_FP64','backend':'NVIDIA CUDA native FP64','status':'NOT_EXECUTED','evidence_refs':[]},
               {'id':'PATCH_EULER_040','backend':'Euler Trajectory Generator v0.4.0','status':'NOT_EXECUTED','evidence_refs':[]}],
       'gates':gat,
       'conclusion':{'scientific_status':'UNRESOLVED','observed':'A075 v0.2.15.1 has exact canonical 1.1.2 source (163/163), pinned v0.4.0 generator manifest (208 sources), and SHA-verified A007 Ruban centerline. No new scientific experiment was executed in this patch.',
                     'unresolved':'Local Euler generator verification; independent GPU A075 science implementation; A075 full Framework FREEZE/FULL/CERTIFY; true Newton linear convergence; qualified continuum equilibrium.',
                     'next_experiment':'On Windows verify complete E010 v0.4.0 source, then run a real Python-FP64 and CUDA-FP64 or Intel-DD32 physical operator parity; re-evaluate full N1280 Newton/Krylov gates without reusing parent execution claims.',
                     'limitations':['Release metadata attests technical Canonical Frozen; source attestation does not prove actual Windows GPU computation in this patch.',
                                    'The original framework generator only supports vX.Y.Z; the patch scientific version remains separately recorded as v0.2.15.1.',
                                    'GL4 GPU CUDA prototype is field-parity only and has not been run on NVIDIA hardware.',
                                    'Ruban filament and 3D Euler Generator are distinct models; cannot be silently interchanged.']},
       'references':[{'key':'Ruban2018','citation':'V. P. Ruban (2018), Long-lived quantum vortex knots, JETP Letters 107, 307-311. DOI: https://doi.org/10.1134/S0021364018050120'},
                     {'key':'SaadSchultz1986','citation':'Y. Saad and M. H. Schultz (1986), GMRES: A generalized minimal residual algorithm for solving nonsymmetric linear systems, SIAM Journal on Scientific and Statistical Computing 7(3), 856-869. DOI: https://doi.org/10.1137/0907058'}],
       'series':series,
       'raw_source':{'standard_basis':base,'exact_evidence_paths':exact_evidence_paths,'source_verification':st,'parent_assessment':summ,'parent_linear_true_residual':trials[-1].get('unpreconditioned_relative_linear_residual')},
       'report_options':{'include_contract_appendix':True,'language':'nl','title':'A075-v0.2.15.1 / Canonical Frozen Basis -- Source Migration Report'}}

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--app07-root',default=os.environ.get('SST_APP07_ROOT'))
    p.add_argument('--render-dir');p.add_argument('--engine',default='pdflatex');a=p.parse_args()
    outfile=Path(a.out).resolve()
    if outfile.exists():raise FileExistsError('IMMUTABLE_CONTRACT_EXISTS')
    c=make_contract()
    if a.app07_root:
        sys.path.insert(0,str(Path(a.app07_root).resolve()))
        from app07 import validate_contract
        print('app07 validation:',validate_contract(c))
    outfile.parent.mkdir(parents=True,exist_ok=True);outfile.write_text(json.dumps(c,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
    if a.render_dir:
        if not a.app07_root:raise RuntimeError('Explicit --app07-root required to render with real app07')
        from app07 import render_contract
        r=render_contract(outfile,a.render_dir,engine=a.engine)
        print(json.dumps(r['result'],indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
