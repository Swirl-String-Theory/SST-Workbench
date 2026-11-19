"""User-facing Windows workflow. Reference and GPU lanes never backfill each other."""
from __future__ import annotations
import argparse,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kelvin3g.bridge import preflight,verify_seeds

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='stage',required=True)
    for name in ['SELFTEST','SEEDS','PREFLIGHT','CONTROLS']:sub.add_parser(name)
    for name in ['RUN_REFERENCE','RUN_ARC']:
        s=sub.add_parser(name);s.add_argument('--grid',type=int,default=32);s.add_argument('--time',type=float,default=.004);s.add_argument('--dt',type=float,default=.001)
        s.add_argument('--box',type=float,default=10.);s.add_argument('--core',type=float,default=.42);s.add_argument('--cutoff-k',type=float,default=4.0)
        s.add_argument('--output-parent',default='outputs');s.add_argument('--allow-large',action='store_true')
    s=sub.add_parser('ANALYZE');s.add_argument('--reference',required=True);s.add_argument('--arc',required=True);s.add_argument('--out',required=True);s.add_argument('--forces-csv')
    s=sub.add_parser('CONTRACT');s.add_argument('--analysis',required=True);s.add_argument('--out',required=True);s.add_argument('--preflight')
    s=sub.add_parser('REPORT');s.add_argument('--contract',required=True);s.add_argument('--out',required=True);s.add_argument('--engine',default='pdflatex')
    s=sub.add_parser('BOOTSTRAP');s.add_argument('remainder',nargs=argparse.REMAINDER)
    a=p.parse_args(argv)
    if a.stage=='SELFTEST':cmd=[sys.executable,'-m','pytest','-q',str(ROOT/'tests')]
    elif a.stage=='SEEDS':
        print(json.dumps(verify_seeds(),indent=2));return 0
    elif a.stage=='PREFLIGHT':
        summary=preflight();print(json.dumps(summary,indent=2))
        return 0 if summary['status']=='READY_FOR_DIAGNOSTIC_RUN' else 3
    elif a.stage=='CONTROLS':cmd=[sys.executable,'-m','kelvin3g','controls']
    elif a.stage in ('RUN_REFERENCE','RUN_ARC'):
        cmd=[sys.executable,'-m','kelvin3g.real_run','--backend','reference' if a.stage=='RUN_REFERENCE' else 'arc',
         '--grid',str(a.grid),'--time',str(a.time),'--dt',str(a.dt),'--box',str(a.box),'--core',str(a.core),
         '--cutoff-k',str(a.cutoff_k),'--output-parent',a.output_parent]
        if a.allow_large:cmd.append('--allow-large')
    elif a.stage=='ANALYZE':
        cmd=[sys.executable,'-m','kelvin3g.analyze_v2','--reference',a.reference,'--arc',a.arc,'--out',a.out]
        if a.forces_csv:cmd+=['--forces-csv',a.forces_csv]
    elif a.stage=='CONTRACT':
        cmd=[sys.executable,'-m','kelvin3g.pdf_service','contract','--analysis',a.analysis,'--out',a.out]
        if a.preflight:cmd+=['--preflight',a.preflight]
    elif a.stage=='REPORT':cmd=[sys.executable,'-m','kelvin3g.pdf_service','render','--contract',a.contract,'--out',a.out,'--engine',a.engine]
    else:cmd=[sys.executable,str(ROOT/'tools/bootstrap_framework_instance.py')]+a.remainder
    return subprocess.run(cmd,cwd=str(ROOT)).returncode
if __name__=='__main__':raise SystemExit(main())
