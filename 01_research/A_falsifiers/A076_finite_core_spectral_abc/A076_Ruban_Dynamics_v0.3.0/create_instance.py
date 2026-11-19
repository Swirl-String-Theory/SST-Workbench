#!/usr/bin/env python3
"""A076-v0.3.0 create-only adapter to authentic local Falsifier Framework v1.1.0 RC2.

Vendors the exact A007 Ruban 1024-point source, previous FULL evidence, adds an
independent C++ Ruban integrator to the framework's native module, and freezes
all scientific sources in a NEW instance. Existing releases are untouched.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,re,shutil,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
OVERLAY=HERE/'overlay'
SEED_HASH='e326ac25afb23a30ef0e70a2bb9f530958c8efd8dab1feca8e5aa30a5ae0c632'
PRIOR_HASH='b9733a47825bc0efaeefe0f2a4ba2efd58299d89da08e21d1788b8034c2292ba'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_gen(fw):
    file=fw/'tools'/'new_falsifier.py'
    if not file.is_file() or not (fw/'instance_template').is_dir():raise FileNotFoundError('Official Framework 1.1.0 generator missing')
    spec=importlib.util.spec_from_file_location('framework_v110_generator',file)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m.generate

def optional_export(dataset,ids):
    if not dataset:return None
    if not ids:raise ValueError('Exact --records mandatory with --dataset')
    from pklsa_bridge import ConsumerDataset
    ds=ConsumerDataset(dataset)
    if ds.verification.get('status')!='PASS_DATASET_INTEGRITY_ONLY':raise RuntimeError('PKLSA export integrity invalid')
    if sorted(ds.list_ids())!=sorted(ids):raise RuntimeError('PKLSA record list differs from requested list')
    for record in ids:ds.load(record)
    return dict(atlas='E010-v0.4.0',adapter='v0.1.0',manifest_sha256=ds.verification['manifest_sha256'],record_ids=ids,
                geometry_is_dynamic_evidence=False)

def patch_native(instance):
    src=instance/'native'/'cpp'/'native.cpp'
    s=src.read_text(encoding='utf8')
    marker='PYBIND11_MODULE(_sst_native,m)'
    if s.count(marker)!=1 or s.count('m.def("backend_info",&backend_info);')!=1:
        raise RuntimeError('Unexpected Framework native.cpp API; stop rather than guess')
    ext=(HERE/'legacy'/'RUBAN_EXTENSION.cpp.inc').read_text(encoding='utf8')
    s=s.replace(marker,ext+'\n'+marker)
    s=s.replace('m.def("backend_info",&backend_info);',
      'm.def("backend_info",&backend_info);'+
      'm.def("ruban_velocity",&ruban_velocity_native,py::arg("points"),py::arg("gamma"),py::arg("delta"),py::arg("lambda"));'+
      'm.def("ruban_evolve",&ruban_evolve_native,py::arg("points"),py::arg("gamma"),py::arg("delta"),py::arg("lambda"),py::arg("t_final"),py::arg("dt"));')
    src.write_text(s,encoding='utf8',newline='\n')

def build(args):
    dst=Path(args.destination).resolve();fw=Path(args.framework).resolve()
    if args.version!='v0.3.0' or args.catalog_id!='A076':raise ValueError('Only A076-v0.3.0 is authorized by this installer')
    if dst.exists():raise FileExistsError(f'CREATE-ONLY: {dst}')
    if sha(HERE/'user_ruban_B0154_paper.xyz')!=SEED_HASH:raise RuntimeError('Seed package hash mismatch')
    if sha(HERE/'PRIOR_A076_v0.2.0_FULL_BLIND.zip')!=PRIOR_HASH:raise RuntimeError('Prior FULL hash mismatch')
    with zipfile.ZipFile(HERE/'PRIOR_A076_v0.2.0_FULL_BLIND.zip') as z:
        if z.testzip() or json.loads(z.read('RUN_SUMMARY.json')).get('mode')!='FULL':
            raise RuntimeError('Invalid prior FULL ZIP')
    if args.dataset and not Path(args.dataset).is_dir():raise ValueError('PKLSA consumer export must be a directory')
    optional_pin=optional_export(args.dataset,args.records)
    generate=load_gen(fw)
    generate('A076','finite_core_spectral_abc',dst,version='v0.3.0',profile=args.profile)
    try:
        for f in sorted(OVERLAY.rglob('*')):
            if f.is_file():
                target=dst/f.relative_to(OVERLAY);target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(f,target)
        patch_native(dst)
        srcdir=dst/'input';srcdir.mkdir(exist_ok=True)
        seed=srcdir/'A007_T23_B0154_PAPER_ORIENTATION_N1024.xyz'
        man=srcdir/'A007_UPSTREAM_GEOMETRY_MANIFEST.json'
        prior=srcdir/'A076_v0.2.0_FULL_BLIND.zip'
        shutil.copy2(HERE/'user_ruban_B0154_paper.xyz',seed)
        shutil.copy2(HERE/'upstream_geometry_manifest.json',man)
        shutil.copy2(HERE/'PRIOR_A076_v0.2.0_FULL_BLIND.zip',prior)
        pin={'schema':'A076-RUBAN-DYNAMICS-INPUT-PIN-1','version':'v0.3.0',
          'source_sha256':SEED_HASH,'upstream_manifest_sha256':sha(man),
          'prior_full_blind_zip_sha256':PRIOR_HASH,'model':'Ruban 2018 finite-core filament with local induction',
          'units':'R0=1, Gamma=2pi, delta=0.05, Lambda=1.4+ln(200)/2',
          'resolution_policy':'Exact indexing subsets of 1024; never pretend resampling independent',
          'physical_stability_not_prequalified':True}
        (srcdir/'DYNAMICS_INPUT_PIN.json').write_text(json.dumps(pin,indent=2,sort_keys=True)+'\n')
        if optional_pin:
            shutil.copytree(args.dataset,srcdir/'e010_export')
            (srcdir/'C_PKLSA_PIN.json').write_text(json.dumps(optional_pin,indent=2)+'\n')
        sources=[]
        for sid,file,role,group in [
            ('A007_RUBAN_1024_SEED',seed,'geometry_reference','A007_T23_ANALYTIC_RECONSTRUCTION'),
            ('A007_UPSTREAM_MANIFEST',man,'geometry_source_metadata','A007_T23_ANALYTIC_RECONSTRUCTION'),
            ('A076_V020_FULL_PRIOR',prior,'prior_blind_results','A076_V020_RING_MODEL')]:
            sources.append({'source_id':sid,'catalog_id':'A007' if sid.startswith('A007') else 'A076',
               'version':'v0.1.1' if sid.startswith('A007') else 'v0.2.0',
               'override_path':str(file),'role':role,'independence_family':group,
               'evidence_class':'simulation','provenance_family':group})
        if optional_pin:
            sources.append({'source_id':'E010_PINNED_EXPORT','catalog_id':'E010','version':'v0.4.0',
                 'override_path':str(srcdir/'e010_export'),'role':'optional_geometry_comparison',
                 'independence_family':'E010_METADATA_NOT_INDEPENDENT_PHYSICS',
                 'evidence_class':'simulation','provenance_family':'E010_E010_ADAPTER_V010'})
        source={'schema':'SST-SOURCE-CONTRACT-2',
          'independent_unit':'A007 original Ruban geometry; prior A076 ring model is separate model but not independent experimental physics',
          'sources':sources,'allow_no_external_sources':False,
          'parser_contract':'Exact source bytes and source manifest SHA256; optional E010 ConsumerDataset exact export verification',
          'translator_contract':'A007 coordinate scale 1/78; same vertex order; decimate only integer strides',
          'replication_policy':{'min_independent_groups':2,'synthetic_controls_may_close_cross_source':False}}
        (dst/'source_contract.json').write_text(json.dumps(source,indent=2,sort_keys=True)+'\n')
        # Enable required independent-source/spectral gates, do not pretend their outcomes PASS.
        cf=dst/'falsifier.toml';t=cf.read_text()
        if 'numeric_tolerance_cpp' not in t:t=t.replace('minimum_science_backends = 2',
            'minimum_science_backends = 2\nnumeric_tolerance_cpp = 1e-8\nnumeric_tolerance_gpu = 3e-3')
        t+='\n[sources]\nmultilibrary_required = true\nindependent_confirmation_required = true\n'+\
          '\n[backends.cpp]\nenabled = true\n\n[backends.sycl]\nenabled = true\n'
        cf.write_text(t,encoding='utf8',newline='\n')
        # Render report placeholders only after all sources fixed.
        report=dst/'report'/'FALSIFIER_REPORT.tex'
        tx=report.read_text(encoding='utf8').replace('@@CATALOG-ID@@','A076').replace('@@VERSION@@','v0.3.0')
        report.write_text(tx,encoding='utf8',newline='\n')
        (dst/'project.json').write_text(json.dumps({'catalog_id':'A076','version':'v0.3.0',
          'family':'A076_finite_core_spectral_abc','status':'DEVELOPMENT_ONLY',
          'parent':'A076-v0.2.0','framework_source':'user-local v1.1.0 RC2 create-only snapshot',
          'scientific_promotion':'NONE','unique_sources':'A007 source seed and prior FULL evidence',
          'gpu':'Intel XPU or NVIDIA CUDA; actual execution required'},indent=2)+'\n')
        sys.path.insert(0,str(fw))
        from sst_falsifier.science_contract import assert_science_contract
        from sst_falsifier.source_registry import assert_source_contract
        from sst_falsifier.gates import assert_gate_plan
        from sst_falsifier.report import assert_report
        assert_science_contract(dst/'science_contract.json')
        assert_source_contract(dst/'source_contract.json')
        assert_gate_plan(dst/'gate_plan.json')
        assert_report(dst/'report'/'FALSIFIER_REPORT.tex',require_complete=True)
        inv={f.relative_to(dst).as_posix():sha(f) for f in sorted((dst/'experiment').rglob('*')) if f.is_file()}
        inv['native/cpp/native.cpp']=sha(dst/'native'/'cpp'/'native.cpp')
        (dst/'ABC_SCIENCE_SOURCES_SHA256.json').write_text(json.dumps(inv,indent=2)+'\n')
        print(json.dumps({'status':'READY_FOR_PREFLIGHT_NOT_CERTIFIED','instance':str(dst),
          'n_science_files':len(inv),'seed_SHA256':SEED_HASH,'prior_SHA256':PRIOR_HASH,
          'E010_export_pinned':bool(optional_pin),'run_order':['run_all.cmd BACKEND_PREFLIGHT',
           'run_all.cmd ATLAS_VERIFY (if E010 configured)','run_all.cmd FREEZE',
           'run_all.cmd BASIC','run_all.cmd FULL'],
          'science_warning':'G10 dynamically runs source-pinned Ruban filament model; no full Euler/topology/C proof'},indent=2))
    except BaseException:
        shutil.rmtree(dst,ignore_errors=True)
        raise

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--framework',required=True)
    ap.add_argument('--catalog-id',default='A076')
    ap.add_argument('--destination',required=True)
    ap.add_argument('--version',default='v0.3.0')
    ap.add_argument('--profile',choices=['cpu','gpu'],default='gpu')
    ap.add_argument('--dataset',help='Optional pinned E010 ConsumerDataset export folder')
    ap.add_argument('--records',nargs='*',default=[],help='ALL exact E010 export record IDs, if used')
    build(ap.parse_args())
