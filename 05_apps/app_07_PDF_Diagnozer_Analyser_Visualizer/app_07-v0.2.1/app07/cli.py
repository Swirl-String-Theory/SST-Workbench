from __future__ import annotations
import argparse,json,sys
from pathlib import Path
from .api import render_contract,validate_contract,ContractError,canonical_json,SCHEMA
from .plugins.a081 import build_contract as build_a081
from .plugins.euler3d import build_contract as build_euler
from .plugins.formal_lean import build_contract as build_formal

API_VERSION='1.0.0'

def dispatch_request(request_path,response_path):
    """Offline JSON request/response API for the *proposed* Framework v1.2.0.
    Caller checks both process exit code and response.status; never reads a
    missing PDF as success. No server and no external app permissions.
    """
    out=Path(response_path).expanduser().resolve()
    try:
        q=json.loads(Path(request_path).expanduser().read_text(encoding='utf-8'))
        if set(q)!={'api_version','action','contract_path','output_directory','engine'}:
            raise ContractError('REQUEST_FIELDS_MISMATCH')
        if q['api_version']!=API_VERSION or q['action']!='render':
            raise ContractError('UNSUPPORTED_REPORT_API_VERSION_OR_ACTION')
        r=render_contract(q['contract_path'],q['output_directory'],q['engine'])
        data={'api_version':API_VERSION,'status':'PASS' if r['report_pdf'] else 'LATEX_ONLY',
              'report_pdf':r['report_pdf'],'contract_pdf':r['contract_pdf'],
              'contract_sha256':r['contract_sha256'],'scientific_certification':False,
              'result_manifest':str(Path(r['output_dir'])/'REPORT_RESULT.json')}
        code=0
    except Exception as exc:
        data={'api_version':API_VERSION,'status':'FAIL','error_code':type(exc).__name__,
              'detail':str(exc),'scientific_certification':False};code=2
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(canonical_json(data),encoding='utf-8')
    return code

def main(args=None):
    p=argparse.ArgumentParser(description='app_07 v0.2.1: independent science report PDF service, never executes falsifiers')
    sub=p.add_subparsers(dest='command',required=True)
    x=sub.add_parser('render',help='Validate and render mandatory report_contract.json')
    x.add_argument('--contract',required=True);x.add_argument('--out',required=True)
    x.add_argument('--engine',choices=['pdflatex','lualatex','none'],default='pdflatex')
    x=sub.add_parser('from-a081',help='Convert A081 result_ledger.json to a truthful report contract')
    x.add_argument('--ledger',required=True);x.add_argument('--contract',required=True)
    x=sub.add_parser('from-euler',help='Convert existing Euler v0.1.0 analysis_summary.json to report contract')
    x.add_argument('--summary',required=True);x.add_argument('--contract',required=True)
    x=sub.add_parser('from-formal',help='Convert SST Formal Verification stage manifest to report contract')
    x.add_argument('--manifest',required=True);x.add_argument('--contract',required=True)
    x=sub.add_parser('validate',help='Validate contract structure and gate provenance')
    x.add_argument('--contract',required=True)
    x=sub.add_parser('request',help='Offline framework JSON request => JSON response')
    x.add_argument('--json',required=True);x.add_argument('--response',required=True)
    sub.add_parser('schema',help='Print path to frozen reporting schema')
    sub.add_parser('gui',help='GUI report launcher')
    a=p.parse_args(args)
    try:
        if a.command=='request':return dispatch_request(a.json,a.response)
        if a.command=='from-a081':
            print(build_a081(a.ledger,a.contract));return 0
        if a.command=='from-euler':
            print(build_euler(a.summary,a.contract));return 0
        if a.command=='from-formal':
            print(build_formal(a.manifest,a.contract));return 0
        if a.command=='validate':
            print(canonical_json(validate_contract(json.loads(Path(a.contract).read_text(encoding='utf-8')))));return 0
        if a.command=='render':
            r=render_contract(a.contract,a.out,a.engine)
            print(canonical_json({'report_pdf':r['report_pdf'],'contract_pdf':r['contract_pdf'],
                                  'report_only_zip':r['result'].get('report_only_zip'),'status':r['result']['status']}));return 0
        if a.command=='schema':print(SCHEMA);return 0
        if a.command=='gui':
            from .gui import main as launch
            launch();return 0
    except Exception as exc:
        print('[FAIL] '+str(exc),file=sys.stderr);return 2
    return 2
