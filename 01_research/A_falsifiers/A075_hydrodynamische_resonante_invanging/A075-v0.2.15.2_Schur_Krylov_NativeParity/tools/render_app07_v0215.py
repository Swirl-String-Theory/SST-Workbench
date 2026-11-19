"""Launch genuine user-installed app_07 v0.2.0, with fail-closed JSON schema pinning."""
import argparse,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True);p.add_argument('--app07-root');a=p.parse_args()
 d=Path(a.run_dir).resolve()
 wb=Path(os.getenv('SST_WORKBENCH_ROOT',r'C:\workspace\projects\SST-Workbench'))
 ap=Path(a.app07_root or os.getenv('SST_APP07_ROOT','') or (wb/'05_apps'/'app_07_PDF_Diagnozer_Analyser_Visualizer'/'app_07-v0.2.0')).resolve()
 if not (ap/'app07'/'api.py').is_file():raise SystemExit('APP07_MISSING_OR_WRONG_ROOT: '+str(ap))
 schema=ap/'app07'/'schemas'/'report_contract_v1.schema.json'
 reference=ROOT/'reporting'/'report_contract_v1.schema.json'
 if not schema.is_file() or hashlib.sha256(schema.read_bytes()).digest()!=hashlib.sha256(reference.read_bytes()).digest():
  raise SystemExit('APP07_SCHEMA_VERSION_MISMATCH: do not silently use a different contract')
 sys.path.insert(0,str(ap))
 from app07 import render_contract,validate_contract
 contract=d/'report_contract.json'
 if not contract.is_file():raise SystemExit('RUN tools/build_app07_contract.py first')
 validate_contract(json.loads(contract.read_text(encoding='utf8')))
 result=render_contract(contract,d/'app07_report',engine='pdflatex')
 if not result.get('report_pdf') or not result.get('contract_pdf'):raise SystemExit('APP07_PDF_NOT_CREATED')
 print(json.dumps({'report_pdf':result['report_pdf'],'contract_pdf':result['contract_pdf'],
                   'reporting_only':True,'framework_certified':False},indent=2))
 return 0
if __name__=='__main__':raise SystemExit(main())
