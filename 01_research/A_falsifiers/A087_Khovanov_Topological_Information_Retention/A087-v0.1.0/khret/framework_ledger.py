"""Use actual canonical framework GateLedger, in an isolated subprocess.
This is the external-tool diagnostic adapter, not official FREEZE/CERTIFY.
"""
import argparse, importlib, json, sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--etg',type=Path,required=True);p.add_argument('--results',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    root=a.etg.resolve();sys.path.insert(0,str(root));bootstrap=importlib.import_module('framework_bootstrap')
    if Path(bootstrap.__file__).resolve()!=root/'framework_bootstrap.py':raise RuntimeError('wrong ETG bootstrap')
    runtime=bootstrap.load_framework()
    from sst_falsifier.gates import GateDefinition,GateLedger
    r=json.loads(a.results.read_text(encoding='utf-8')); gates=r['gates']
    # Diagnostic dependencies: public math controls do not depend on GPU availability.
    deps={'G0':(),'G1':('G0',),'G2':('G0','G1'),'G3':('G0',),'G4':('G0',),'G5':('G2',),'G6':('G5',),'G7':('G2','G3','G4'),'G8':('G2',)}
    ledger=GateLedger([GateDefinition(g['id'],g['question'],deps[g['id']]) for g in gates])
    for g in gates:
        st=g['status']; mapped={'BLOCKED':'NOT_RUN_PREREQUISITE','SCREENING':'UNRESOLVED'}.get(st,st)
        execution='NOT_EXECUTED' if st=='BLOCKED' or g['id']=='G4' and st=='UNRESOLVED' else 'EXECUTED'
        ledger.record(g['id'],mapped,reason=g['justification'],metrics={'external_diagnostic_status':st},authority='EXTERNAL_DIAGNOSTIC_ONLY',execution_status=execution)
    if a.output.exists():raise FileExistsError(a.output)
    ledger.write(a.output)
    print('Native GateLedger written; official FREEZE/CERTIFY NOT_EXECUTED:',runtime)
if __name__=='__main__':main()
