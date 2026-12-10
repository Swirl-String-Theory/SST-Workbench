"""Orchestrate the real Workbench components in separate processes.
No silent fallback. Only runs a bounded ETG pilot when --execute-euler is supplied.
"""
from pathlib import Path
import argparse, datetime, json, os, subprocess, sys
from .etg import PINS,sha
from .report import write

ETG_REL='04_tools/A_geometry/4_A004_EulerGenerator/EulerTrajectoryResolutionGenerator_v0.4.0'
APP_REL='05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.1'
A075_REL='01_research/A_falsifiers/A075_hydrodynamische_resonante_invanging'

def command(args,cwd,log=None):
    print('>',subprocess.list2cmdline([str(x) for x in args]),flush=True)
    if log is None: return subprocess.run([str(x) for x in args],cwd=cwd).returncode
    with Path(log).open('x',encoding='utf-8') as f:
        p=subprocess.Popen([str(x) for x in args],cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
        for line in p.stdout: print(line,end='',flush=True);f.write(line);f.flush()
        return p.wait()

def source_resolve(wb,explicit):
    if explicit: candidates=[explicit.resolve()]
    else: candidates=[p.parent.parent for p in (wb/A075_REL).rglob('euler3d.py') if p.parent.name=='experiment' and '_sst_runtime' not in p.parts]
    good=[p for p in candidates if all((p/x).is_file() and sha(p/x)==h for x,h in PINS.items())]
    if len(good)!=1: raise RuntimeError(f'Exact source pin matches={len(good)}. Supply --source explicitly. No fallback.')
    return good[0]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workbench',type=Path,default=Path(os.environ.get('SST_WORKBENCH_ROOT',r'C:\workspace\projects\SST-Workbench')));p.add_argument('--source',type=Path);p.add_argument('--etg',type=Path);p.add_argument('--visualizer',type=Path);p.add_argument('--catalog-id',default='PENDING_KHRET');p.add_argument('--execute-euler',action='store_true');p.add_argument('--cpu-run',type=Path);p.add_argument('--xpu-run',type=Path);p.add_argument('--no-pdf',action='store_true');p.add_argument('--cpu-python',default=sys.executable);p.add_argument('--gpu-python',default=sys.executable);p.add_argument('--report-python',default=sys.executable);a=p.parse_args()
    if a.execute_euler and (a.cpu_run or a.xpu_run):p.error('choose fresh pilot or imported runs')
    wb=a.workbench.resolve(); etg=(a.etg or wb/ETG_REL).resolve(); app=(a.visualizer or wb/APP_REL).resolve(); project=Path(__file__).resolve().parents[1]; stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'); session=project.parent/(project.name+'-workbench-runs')/stamp;session.mkdir(parents=True,exist_ok=False)
    paths={'workbench':str(wb),'etg':str(etg),'visualizer':str(app),'session':str(session)}
    write(session/'PATHS.json',paths)
    try:
        # Actual canonical ETG verifier, no mutation or substitute runtime.
        rc=command([a.cpu_python,etg/'framework_preflight.py'],etg,session/'framework_preflight.log')
        if rc:raise RuntimeError('Canonical framework source preflight failed')
        fw=json.loads((session/'framework_preflight.log').read_text(encoding='utf-8'))
        if fw.get('runtime')!='1.1.2' or fw.get('canonical_freeze_source_status')!='CANONICAL_FROZEN' or fw.get('source_files_verified')!=163:raise RuntimeError('framework attestation mismatch')
        fw['preflight_log_sha256']=sha(session/'framework_preflight.log');fw['attestation_sha256']=sha(etg/'FRAMEWORK_CANONICAL_FREEZE.json');write(session/'FRAMEWORK_EVIDENCE.json',fw)
        cpu=a.cpu_run;xpu=a.xpu_run;source=source_resolve(wb,a.source) if (a.execute_euler or cpu or xpu) else None
        errors=[]
        if a.execute_euler:
            # Fixed pilot; this is not a converged campaign. Identical grid, T, dt, markers, seed, core and box.
            args=['--provider','a075','--source',source,'--geometry','ruban','--grid','48','--time','.02','--dt','.002','--markers','64','--trials','1','--seed','77075','--core','.42','--core-factor','1','--box-length','10','--perturb','0','--cfl-limit','.16','--output-parent',session/'etg']
            for lane,python,module,extra in [('cpu',a.cpu_python,'resolver.run',[]),('xpu',a.gpu_python,'resolver.gpu_run',['--device','xpu','--precision','dd32-tracer','--execute'])]:
                before=set((session/'etg').rglob('RUN_MANIFEST.json')) if (session/'etg').exists() else set()
                rc=command([python,'-m',module,*args,*extra],etg,session/(lane+'.log'))
                after=set((session/'etg').rglob('RUN_MANIFEST.json'))-before
                if rc or len(after)!=1:errors.append({'lane':lane,'status':'BLOCKED','exit':rc,'reason':'ETG run incomplete or output ambiguous'});continue
                if lane=='cpu':cpu=next(iter(after)).parent
                else:xpu=next(iter(after)).parent
        write(session/'ETG_LAUNCH_STATUS.json',errors)
        args=[sys.executable,'-m','khret.main','--output-parent',session,'--catalog-id',a.catalog_id,'--framework-evidence',session/'FRAMEWORK_EVIDENCE.json','--launch-status',session/'ETG_LAUNCH_STATUS.json']
        if source:args+=['--source',source]
        if cpu:args+=['--cpu-run',cpu.resolve()]
        if xpu:args+=['--xpu-run',xpu.resolve()]
        rc=command(args,project,session/'khret.log')
        contracts=list(session.glob('*-outputs/*/report_contract.json'))
        if len(contracts)!=1:raise RuntimeError('no unique output report contract')
        c=contracts[0]; out=c.parent
        if command([a.cpu_python,project/'khret/framework_ledger.py','--etg',etg,'--results',out/'results.json','--output',session/'FRAMEWORK_DIAGNOSTIC_GATE_LEDGER.json'],project,session/'framework_ledger.log')!=0:raise RuntimeError('native framework diagnostic ledger failed')
        if not a.no_pdf:
            # Official app_07 API; renderer owns no scientific decision.
            if not (app/'app07/schemas/report_contract_v1.schema.json').is_file():raise RuntimeError('PDF Visualizer schema missing')
            if command([a.report_python,'-m','app07','validate','--contract',c],app,session/'app07_validate.log')!=0:raise RuntimeError('app07 contract validation failed')
            report_out=session/'PDF_VISUALIZER_OUTPUT'
            request=session/'report_request.json'; response=session/'report_response.json'
            write(request,{'api_version':'1.0.0','action':'render','contract_path':str(c),'output_directory':str(report_out),'engine':'pdflatex'})
            if command([a.report_python,'-m','app07','request','--json',request,'--response',response],app,session/'app07_render.log')!=0:raise RuntimeError('app07 PDF render failed; contract retained')
            result=json.loads(response.read_text(encoding='utf-8'))
            if result.get('status')!='PASS' or result.get('scientific_certification') is not False or result.get('contract_sha256')!=sha(c):raise RuntimeError('app07 response mismatch')
            required=['report.pdf','contract.pdf','REPORT_RESULT.json'];
            if not all((report_out/x).is_file() for x in required):raise RuntimeError('app07 PDF artifacts missing')
            write(session/'PDF_EVIDENCE.json',{'contract_sha256':sha(c),'app_schema_sha256':sha(app/'app07/schemas/report_contract_v1.schema.json'),'artifacts':{x:sha(report_out/x) for x in required},'authority':'REPORT_ONLY_NO_SCIENCE_PROMOTION'})
        write(session/'SESSION_MANIFEST.json',{'schema':'KHRET-SESSION-SHA256-1','files':{x.relative_to(session).as_posix():sha(x) for x in sorted(session.rglob('*')) if x.is_file()}})
        print('SESSION:',session,'OUTPUT:',out,flush=True)
        return 2 if errors or rc==2 else rc
    except Exception as e:
        write(session/'WORKBENCH_BLOCKER.json',{'status':'BLOCKED','reason':str(e)});print('BLOCKED:',e,'SESSION:',session,file=sys.stderr,flush=True);return 2
if __name__=='__main__':sys.exit(main())
