#!/usr/bin/env python3
"""Explicit GPU precision campaigns, separate from frozen Framework native workers.

Use run_gpu_dd32.cmd or run_gpu_cuda_fp64.cmd. No device fallback.
Creates create-only per-run result folder and checksummed diagnostic ZIP, including
all completed n cases if an exception aborts subsequent cases.
"""
from __future__ import annotations
import argparse,datetime,hashlib,json,os,sys,traceback,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PREFIX='A080_Twisted_Torus_Euler_Growth_v0.3.12'

def sha(data):return hashlib.sha256(data).hexdigest()
def dump(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,sort_keys=True,indent=2,default=str)+'\n',encoding='utf-8')

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--provider',required=True,choices=('intel','cuda'))
    ap.add_argument('--precision',required=True,choices=('dd32','float64'))
    ap.add_argument('--N',type=int,default=16)
    ap.add_argument('--n-values',default='0,+2',help='Comma-separated n values; zero required')
    ap.add_argument('--t-end',type=float,default=0.035)
    ap.add_argument('--dt-max',type=float,default=None)
    ap.add_argument('--steps-cap',type=int,default=200)
    ap.add_argument('--samples',type=int,default=None)
    ap.add_argument('--chirality',choices=('original','mirror'),default='original')
    ap.add_argument('--box',type=float,default=None)
    ap.add_argument('--core',type=float,default=None)
    ap.add_argument('--epsilon',type=float,default=None)
    ap.add_argument('--allow-expensive',action='store_true')
    ap.add_argument('--preflight-only',action='store_true')
    args=ap.parse_args(argv)
    if (args.provider,args.precision) not in [('intel','dd32'),('cuda','float64')]:
        ap.error('precision/provider combination unsupported: intel/dd32 or cuda/float64')
    from experiment.gpu_precision_lanes import execute_precision_lane
    from experiment.euler_gpu import require_gpu
    import torch
    if args.preflight_only:
        torch,dev,name,sync=require_gpu(args.provider)
        detail={'actual_device':str(dev),'device_name':name,'torch_version':str(torch.__version__),
                'requested_precision':args.precision,'scientific_execution':False,
                'native_framework_worker_evidence':False,'status':'DEVICE_ONLY'}
        if args.provider=='cuda':
            detail['compute_capability']=torch.cuda.get_device_capability(0)
            z=torch.fft.fftn(torch.ones((8,8,8),device=dev,dtype=torch.float64));sync()
            detail['fp64_fft_probe']=float(z[0,0,0].real.item())
            detail['fp64_complex128']=bool(z.dtype==torch.complex128 and abs(detail['fp64_fft_probe']-512.)<1e-10)
            if not detail['fp64_complex128']:detail['status']='BLOCKED'
        else:
            from experiment.dd32_torch import DD32FFT,DS,CDS
            a=DS.make(torch.ones((8,8,8),dtype=torch.float32,device=dev),torch,dev)
            z=DD32FFT(torch,dev).fftn(CDS.real(a));sync()
            detail['dd32_fft_probe']=z.r.h[0,0,0].item()+z.r.l[0,0,0].item()
            detail['dd32_fft_on_device']=z.r.h.device.type=='xpu' and abs(detail['dd32_fft_probe']-512.)<1e-3
            if not detail['dd32_fft_on_device']:detail['status']='BLOCKED'
        print(json.dumps(detail,indent=2))
        return 0 if detail['status']=='DEVICE_ONLY' else 3
    if args.N<16 or args.N&(args.N-1):ap.error('N must be a power of two >= 16')
    if args.provider=='intel' and args.N>32 and not args.allow_expensive:
        ap.error('DD32 FFT is extremely expensive for N>32; use --allow-expensive only after matching parity at N=16/32')
    if args.provider=='cuda' and args.N>64 and not args.allow_expensive:
        ap.error('GTX 1060 6GB: start with N<=64. Use --allow-expensive after checking VRAM.')
    ns=[int(t.strip()) for t in args.n_values.split(',')]
    if not ns or len(set(ns))!=len(ns) or 0 not in ns or any(abs(n)>3 for n in ns):ap.error('unique n with 0, within [-3,3], required')
    cfg=json.loads((ROOT/'configs'/'full_protocol.json').read_text(encoding='utf-8'))
    cfg.update(N=args.N,n_values=ns,t_end=args.t_end,steps_cap=args.steps_cap,chirality=args.chirality,
               samples=args.samples or (256 if args.N<=32 else 1024),
               dt_max=args.dt_max or (0.007 if args.t_end<=0.035 else 0.0025))
    if args.N<=32:cfg.update(box=5.0,core=0.25,epsilon=1e-4)
    for key in ('box','core','epsilon'):
        override=getattr(args,key)
        if override is not None:
            if not __import__('math').isfinite(override) or override<=0:ap.error(key+' must be finite and positive')
            cfg[key]=override
    if args.samples is not None and args.samples<24:ap.error('samples must be >=24')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    name=f'{PREFIX}_{args.provider}_{args.precision}_{stamp}'
    dest=ROOT.parent/(name+'-outputs')
    dest.mkdir(parents=False,exist_ok=False)
    dump(dest/'CAMPAIGN_CONFIG.json',cfg)
    provenance={'schema':'A080-PRECISION-LANE-PROVENANCE-1','version':'v0.3.12',
                'provider':args.provider,'precision':args.precision,'python':sys.version,
                'launcher_sha256':sha(Path(__file__).read_bytes()),
                'kernel_sha256':sha((ROOT/'experiment'/'gpu_precision_lanes.py').read_bytes()),
                'chirality_sign_gate_source_sha256':sha((ROOT/'experiment'/'chirality_sign_gate.py').read_bytes()),
                'dd32_fft_source_sha256':sha((ROOT/'experiment'/'dd32_torch.py').read_bytes()),
                'growth_fit_source_sha256':sha((ROOT/'experiment'/'growth_fit_v037.py').read_bytes()),
                'precision_report_source_sha256':sha((ROOT/'precision_report.py').read_bytes()),
                'euler_core_source_sha256':sha((ROOT/'experiment'/'euler_gpu.py').read_bytes()),
                'framework_version':'1.1.2','framework_runtime_modified':False,
                'framework_native_worker_executed':False,
                'growth_fit_contract_sha256':__import__('experiment.growth_fit_v037',fromlist=['CONTRACT_SHA256']).CONTRACT_SHA256,
                'observation_clock_contract':'A080-GROWTH-FIT-3; six real solver timestamps; no primary interpolation',
                'framework_native_worker_backend_qualification':'NOT_CLAIMED',
                'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY'}
    dump(dest/'PROVENANCE.json',provenance)
    err=None
    try:
        # Same host gate for both independent GPU precision lanes. It cannot
        # promote either lane to Framework-native science certification.
        from experiment.chirality_sign_gate import check_chirality_sign
        gate=check_chirality_sign(N=16,box=cfg['box'],core=cfg['core'],
            samples=min(cfg['samples'],256),b=cfg['b'],
            perturbation_mode=cfg.get('perturbation_mode','k1'))
        gate['gate_source_sha256']=sha((ROOT/'experiment/chirality_sign_gate.py').read_bytes())
        dump(dest/'CHIRALITY_SIGN_GATE.json',gate)
        if gate['status']!='PASS_SIGN_CONSISTENCY_ONLY':
            raise RuntimeError('CHIRALITY_SIGN_GATE_FAILED_NO_GPU_SCIENCE')
        result=execute_precision_lane(cfg,args.provider,args.precision,case_dir=dest/'cases')
        dump(dest/'GPU_EXECUTION.json',result)
        print(json.dumps({'status':'EXECUTED_DIAGNOSTIC_ONLY','device':result['device_name'],
                          'precision':result['precision'],'cases':len(result['results']),
                          'best_n_diagnostic':result['best_n_diagnostic']},indent=2))
    except Exception as ex:
        err={'status':'FAILED_NO_GPU_SCIENCE_PASS','type':type(ex).__name__,
             'error':str(ex),'traceback':traceback.format_exc()}
        dump(dest/'FAILURE.json',err)
        print(traceback.format_exc(),file=sys.stderr)
    # Publish the framework-source research PDF *before* packaging the immutable ZIP.
    # PDF rendering does not assert native Framework worker execution or science PASS.
    pdf_error=None
    try:
        from precision_report import publish_precision_report
        published=publish_precision_report(ROOT,dest)
        print('FALSIFIER_REPORT_PDF:',ROOT.parent/published['external_sidecar_pdf'],flush=True)
        print('REPORT_STATUS:',published['status'],flush=True)
    except Exception as exc:
        pdf_error=f'{type(exc).__name__}: {exc}'
        dump(dest/'REPORT_PUBLISH_FAILURE.json',{'status':'REPORT_PUBLISH_FAILED',
            'reason':pdf_error,'traceback':traceback.format_exc(),
            'scientific_status':'UNRESOLVED_DIAGNOSTIC_ONLY'})
        print('FALSIFIER REPORT FAILED:',pdf_error,file=sys.stderr,flush=True)
    # Immutable manifest covers all report and scientific files without self-reference.
    listed=[{'path':file.relative_to(dest).as_posix(),
             'size':file.stat().st_size,'sha256':sha(file.read_bytes())}
            for file in sorted(dest.rglob('*')) if file.is_file()]
    dump(dest/'OUTPUT_MANIFEST.json',{'schema':'A080-PRECISION-OUTPUT-MANIFEST-1',
         'files':listed,'report_publication_status':
         ('FAILED' if pdf_error else 'PUBLISHED_DIAGNOSTIC_ONLY')})
    # Include intermediate n cases even after failure; write archive outside output root.
    archive=ROOT.parent/(name+'-outputs_DIAGNOSTIC.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(dest).as_posix())
    digest=sha(archive.read_bytes());archive.with_suffix(archive.suffix+'.sha256').write_text(f'{digest}  {archive.name}\n')
    print('OUTDIR:',dest,'\nZIP:',archive,'\nSHA256:',digest,flush=True)
    return 3 if err else (5 if pdf_error else 0)

if __name__=='__main__':raise SystemExit(main())
