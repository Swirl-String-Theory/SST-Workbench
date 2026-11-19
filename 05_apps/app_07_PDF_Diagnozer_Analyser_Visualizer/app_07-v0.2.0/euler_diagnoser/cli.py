"""Stable CLI for re-generating detailed Euler3D diagnostics from historical outputs."""
from __future__ import annotations
import argparse,csv,hashlib,json,os,sys,zipfile
from pathlib import Path
import numpy as np
from .ingest import gather,overview,read_field_csvs
from .figures import all_figures
from .latex_report import write_report

ROOT=Path(__file__).resolve().parent.parent
DEFAULT_SEED=ROOT/'seeds'/'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz'

def make_report(sources,output,seed=None,field_csv=(),engine='pdflatex',quiet=False, audit_fields=False, max_field_grid=196, max_field_gib=1.0, max_memory_gib=4.0):
    sources=[str(Path(x).expanduser()) for x in sources]
    if not sources:raise ValueError('At least one --source folder, run ZIP, or REPORT_ONLY.zip is required.')
    out=Path(output).expanduser().resolve()
    if not out.exists():out.mkdir(parents=True)
    if not out.is_dir():raise ValueError('Output must be a directory')
    seed=Path(seed or DEFAULT_SEED).expanduser().resolve()
    if not seed.is_file():raise FileNotFoundError(f'SEED_XYZ_MISSING: {seed}')
    points=np.loadtxt(seed,dtype=np.float64,comments='#')
    if points.ndim!=2 or points.shape[1]<3 or len(points)<24 or not np.isfinite(points).all():raise ValueError('Seed requires >=24 finite XYZ points')
    if points.shape[1]>3:points=points[:,:3]
    if np.linalg.norm(points[-1]-points[0])<1e-10:points=points[:-1]
    if not quiet:print('[01] Read metadata only (no bulk 3D arrays):',len(sources),'source(s)',flush=True)
    runs,errors=gather(sources)
    if not runs:raise ValueError('NO_RUN_METADATA_FOUND: '+('; '.join(errors) or 'no run ledgers or REPORT_ONLY index'))
    pairs,parity,csv_errors=read_field_csvs(field_csv)
    errors.extend(csv_errors)
    recomputed_spatial=[];recomputed_parity=[];field_vis=None
    if audit_fields:
        from .field_audit import audit
        if not quiet:print('[FIELD AUDIT] Read limited matched final 3D fields locally; optional memory guards active...',flush=True)
        recomputed_spatial,recomputed_parity,audit_errors=audit(sources,runs,out,max_member_gib=max_field_gib,max_mem_gib=max_memory_gib,max_grid=max_field_grid)
        pairs.extend(recomputed_spatial)
        parity.extend({'source':x['source'],'box':x['box'],'t':x['t'],'omega':x['omega'],'velocity':x['velocity']} for x in recomputed_parity)
        errors.extend(audit_errors)
    if not quiet:print(f'[02] Found {len(runs)} run entries; rendering figures and source geometry...',flush=True)
    figs=all_figures(runs,points,out/'figures',pairs,parity)
    if audit_fields:
        from .field_audit import visualize_one_field
        field_vis,vis_errors=visualize_one_field(sources,runs,out/'figures',max_member_gib=max_field_gib,max_mem_gib=max_memory_gib,max_grid=max_field_grid)
        errors.extend(vis_errors)
        if field_vis:figs['volumetric']=field_vis
    if not quiet:print('[03] Write LaTeX source and PDF (engine='+engine+') ...',flush=True)
    path,pdf=write_report(out,runs,figs,points,seed,errors,pairs,parity,sources,latex_binary=engine)
    obj=overview(runs)
    public={
        'schema':'SST-EULER-DIAGNOSER-0.1.0','scientific_status':'DEVELOPMENT_NOT_CERTIFIED',
        'run_count':obj['runs'],'completed_count':obj['completed'],
        'duplicates_identical_fingerprint':obj['duplicates'],
        'statuses':obj['statuses'],'backends':obj['backends'],
        'matched_groups':[{'backend':b,'N':[x.n for x in g],
          'box':g[0].box,'sigma':g[0].sigma,'dt_cap':g[0].dt,'final_time':g[0].final}
          for b,g in obj['cohorts']],
        'seed_sha256':hashlib.sha256(seed.read_bytes()).hexdigest(),
        'report_seed':seed.name,'sources':sources,'source_errors':errors,
        'external_field_csvs':list(map(str,field_csv)),
        'full_npz_loaded':bool(audit_fields and (recomputed_spatial or recomputed_parity)),
        'field_diagnostics_recalculated':bool(recomputed_spatial or recomputed_parity),
        'recomputed_spatial_pairs':len(recomputed_spatial),'recomputed_backend_pairs':len(recomputed_parity),
        'actual_field_visualization':str(field_vis['run']) if field_vis else None,
        'claimed_finite_core_stability':False,
        'scientific_gates':{
          'G0_metadata_ingest':'EVALUATED',
          'G1_geometry':'EVALUATED_NOMINAL_SEED',
          'G2_ring_reference':'NOT_EXECUTED',
          'G3_initial_projection':'SCREENING_ONLY',
          'G4_spatial_convergence':'UNRESOLVED_NEEDS_OBSERVED_ORDER' if recomputed_spatial else 'UNRESOLVED',
          'G5_temporal_convergence':'UNRESOLVED',
          'G6_core_box_convergence':'UNRESOLVED',
          'G7_energy_closure':'UNRESOLVED',
          'G8_independent_field_backend':'SCREENING_RECOMPUTED_LOCAL_FIELD_PARITY' if recomputed_parity else 'NOT_EXECUTED_BY_THIS_TOOL',
          'G9_material_topology':'UNRESOLVED',
          'G10_certification':'BLOCKED'}}
    (out/'analysis_summary.json').write_text(json.dumps(public,indent=2,ensure_ascii=False),encoding='utf-8')
    with (out/'run_inventory.csv').open('w',newline='',encoding='utf-8') as f:
        rows=[r.compact_row() for r in runs]
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/'gate_ledger.json').write_text(json.dumps(public['scientific_gates'],indent=2),encoding='utf-8')
    entries=[]
    for p in sorted(out.rglob('*')):
        if p.is_file() and p.name not in ('MANIFEST_SHA256.txt',) and p.suffix not in ('.aux','.log','.out','.toc'):
            entries.append((hashlib.sha256(p.read_bytes()).hexdigest(),p.relative_to(out).as_posix()))
    (out/'MANIFEST_SHA256.txt').write_text(''.join(f'{h}  {p}\n' for h,p in entries),encoding='utf-8')
    # Small evidence ZIP: no full NPZ data, suitable for sharing. Includes TeX and PNG figures.
    light=out.parent/(out.name+'_REPORT_ONLY.zip')
    with zipfile.ZipFile(light,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file() and p.suffix not in ('.aux','.out','.toc','.log'):
                z.write(p,p.relative_to(out))
    (out.parent/(light.name+'.sha256')).write_text(hashlib.sha256(light.read_bytes()).hexdigest()+'  '+light.name+'\n')
    if not quiet:print('[04] PDF:',pdf or 'LaTeX source only');print('[05] Shared evidence package:',light)
    return {'report_pdf':str(pdf) if pdf else None,'report_tex':str(path),'report_only_zip':str(light),
            'summary':str(out/'analysis_summary.json'),'run_count':len(runs),'errors':errors}

def main(argv=None):
    p=argparse.ArgumentParser(prog='euler-diagnoser',description='Extensive post-hoc LaTeX/PDF analysis of Euler3D run outputs (metadata-first, never certifies Euler physics).')
    p.add_argument('--source',nargs='+',action='append',metavar='PATH',help='Repeat or list directories, large run ZIPs and REPORT_ONLY ZIPs')
    p.add_argument('--field-csv',action='append',default=[],metavar='CSV',help='Optional previously independently computed field-pair/parity CSV')
    p.add_argument('--seed',default=str(DEFAULT_SEED),help='Original XYZ centerline; defaults to vetted B0=77/500')
    p.add_argument('--out',default='Euler3D_Detailed_Analysis',help='Output directory for report.pdf, report.tex, figures, ledgers')
    p.add_argument('--engine',choices=('pdflatex','lualatex','none'),default='pdflatex',help='Use none to emit LaTeX + figures without compiling')
    p.add_argument('--audit-fields',action='store_true',help='OPT-IN: locally recompute bounded-memory final field comparisons from raw NPZ snapshots')
    p.add_argument('--max-field-grid',type=int,default=196,help='Largest N considered in local field audits (default 196)')
    p.add_argument('--max-field-gib',type=float,default=1.0,help='Maximum individual nested NPZ archive member size in GiB')
    p.add_argument('--max-memory-gib',type=float,default=4.0,help='Conservative predicted RAM guard for each field comparison')
    p.add_argument('--gui',action='store_true',help='Start the Windows Tkinter file-picker GUI')
    a=p.parse_args(argv)
    if a.gui:
        from .gui import launch
        launch();return 0
    try:
        res=make_report([x for li in (a.source or []) for x in li],a.out,a.seed,a.field_csv,a.engine, audit_fields=a.audit_fields,max_field_grid=a.max_field_grid,max_field_gib=a.max_field_gib,max_memory_gib=a.max_memory_gib)
        if res['errors']:print('[WARN] Sources:',*res['errors'],sep='\n  ',file=sys.stderr)
        return 0
    except Exception as exc:
        print('[ERROR] '+str(exc),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
