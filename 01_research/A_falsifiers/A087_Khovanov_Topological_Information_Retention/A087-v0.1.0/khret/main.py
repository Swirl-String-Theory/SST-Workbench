import argparse, datetime, json, shutil, sys, zipfile
from pathlib import Path
from .controls import run,gate
from .etg import audit_run
from .report import contract,write,digest

def main():
    p=argparse.ArgumentParser();p.add_argument('--output-parent',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--catalog-id',default='PENDING_KHRET');p.add_argument('--framework-evidence',type=Path);p.add_argument('--launch-status',type=Path);p.add_argument('--source',type=Path);p.add_argument('--cpu-run',type=Path);p.add_argument('--xpu-run',type=Path);a=p.parse_args()
    if (a.cpu_run or a.xpu_run) and not a.source: p.error('--source required for ETG run audit')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'); rid='KHRET_'+stamp
    out=a.output_parent/'Khovanov_Topological_Information_Retention_v0.1.0-outputs'/rid;out.mkdir(parents=True,exist_ok=False)
    r=run();r['run_id']=rid;r['catalog_id']=a.catalog_id;r['source_hashes']={str(x.relative_to(Path(__file__).resolve().parents[1])):digest(x) for x in sorted(Path(__file__).resolve().parent.glob('*.py'))}; errors=[]
    for lane,path in [('cpu',a.cpu_run),('xpu',a.xpu_run)]:
        if not path:continue
        try:
            v=audit_run(path,a.source)
            if v['backend']!=lane:raise ValueError('wrong lane')
            r[lane]=v
        except Exception as e:errors.append({'lane':lane,'reason':str(e)})
    r['import_errors']=errors
    if a.framework_evidence: r['framework_source_preflight']=json.loads(a.framework_evidence.read_text(encoding='utf-8'))
    if a.launch_status: r['etg_launch_status']=json.loads(a.launch_status.read_text(encoding='utf-8'))
    vals=[t['sampled_status'] for lane in ('cpu','xpu') if lane in r for t in r[lane]['trials']]
    if vals:
        r['gates'][2]=gate('G2','Euler sampled retention','SCREENING' if all(v=='PASS' for v in vals) else 'UNRESOLVED','Sampled diagram equality only; changes or ambiguity require independent convergence before a physical verdict. Lane-specific observations in results.')
    # Never infer full parity from two matching categorical invariants.
    if 'cpu' in r and 'xpu' in r:
        r['gates'][8]=gate('G8','Independent CPU/XPU Euler parity','UNRESOLVED','Both imports present; independent matched-field, time/core/grid convergence and numerical parity not established.')
    contract(out,r,rid,a.catalog_id)
    write(out/'OUTPUT_MANIFEST.json',{'schema':'SST-OUTPUT-HASHES-1','files':{x.name:digest(x) for x in sorted(out.iterdir()) if x.is_file()}})
    archive=out.parent/(rid+'_outputs.zip')
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for x in sorted(out.iterdir()):z.write(x,x.name)
    Path(str(archive)+'.sha256').write_text(digest(archive)+'  '+archive.name+'\n')
    print('OUTPUT:',out,flush=True)
    return 2 if errors or any(g['status']=='FAIL' for g in r['gates']) else 3 # physical certification unavailable even on clean smoke
if __name__=='__main__':sys.exit(main())
