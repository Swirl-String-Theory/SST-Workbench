"""Illustrative integration for a FUTURE Falsifier Framework v1.2.0.

This file is not part of the currently installed Framework, and imports no
framework internals. The framework must first author report_contract.json
from its own science_contract.json/gate_plan.json/result_ledger.json.
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path


def handoff(report_contract: Path, output_folder: Path, request_folder: Path, engine='pdflatex') -> Path:
    request_folder.mkdir(parents=True, exist_ok=True)
    request = request_folder/'report_request.json'
    response = request_folder/'report_response.json'
    if response.exists():
        raise RuntimeError('Refusing to overwrite previous report_response.json')
    request.write_text(json.dumps({
        'api_version':'1.0.0',
        'action':'render',
        'contract_path':str(report_contract.resolve()),
        'output_directory':str(output_folder.resolve()),
        'engine':engine},indent=2),encoding='utf-8')
    rc = subprocess.run([sys.executable,'-m','app07','request',
                         '--json',str(request),'--response',str(response)],check=False).returncode
    ans = json.loads(response.read_text(encoding='utf-8'))
    if rc != 0 or ans['status'] != 'PASS':
        raise RuntimeError(f'APP07_REPORT_BLOCKED: {ans}')
    assert not ans['scientific_certification'], 'Report generator may not certify science'
    target=Path(ans['report_pdf'])
    if not target.is_file():raise RuntimeError('APP07_NO_PDF_CREATED')
    return target

if __name__=='__main__':
    raise SystemExit('Import handoff(...) from your future framework adapter; do not run this example without a valid contract.')
