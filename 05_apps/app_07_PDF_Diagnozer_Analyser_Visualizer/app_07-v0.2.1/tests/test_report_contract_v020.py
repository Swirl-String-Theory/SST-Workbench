from __future__ import annotations
import copy,json,hashlib,subprocess,sys,zipfile
from pathlib import Path
import pytest
from app07.api import ContractError,validate_contract,render_contract,SCHEMA
from app07.cli import dispatch_request
from app07.plugins.a081 import build_contract
from app07.plugins.euler3d import build_contract as build_euler

BASE=Path(__file__).resolve().parents[1]
LEDGER=BASE/'examples'/'A081_source_result_ledger.json'

@pytest.fixture
def valid(tmp_path):
    p=build_contract(LEDGER,tmp_path/'c.json')
    return json.loads(p.read_text(encoding='utf-8'))

def test_contract_version_validation(valid):
    assert validate_contract(valid)['gates']==9
    assert valid['conclusion']['scientific_status']=='NOT_EVALUATED'

def test_no_fake_gpu_pass(valid):
    g=next(x for x in valid['gates'] if x['id']=='G2_ACTUAL_GPU_EULER')
    assert g['status']=='BLOCKED'
    assert valid['runs'][1]['status']=='BLOCKED'

def test_wrong_version_rejected(valid):
    valid['contract_version']='2.0.0'
    with pytest.raises(ContractError,match='SCHEMA_INVALID'):validate_contract(valid)

def test_pass_requires_evidence(valid):
    g=next(x for x in valid['gates'] if x['status']=='PASS');g['evidence_refs']=[]
    with pytest.raises(ContractError,match='PASS_REQUIRES_EVIDENCE'):validate_contract(valid)

def test_unknown_evidence_rejected(valid):
    valid['gates'][0]['evidence_refs']=['nonexistent_evidence']
    with pytest.raises(ContractError,match='UNKNOWN_EVIDENCE_REFERENCE'):validate_contract(valid)

def test_certification_not_promoted(valid):
    valid['conclusion']['scientific_status']='CERTIFIED'
    with pytest.raises(ContractError,match='CERTIFIED_REQUIRES'):validate_contract(valid)

def test_missing_series_no_invention(valid):
    assert valid['series']==[]

def test_evidence_hash_matches_source(valid):
    assert valid['evidence'][0]['sha256']==hashlib.sha256(LEDGER.read_bytes()).hexdigest()

def test_invalid_latex_equation_rejected_at_render(valid,tmp_path):
    valid['methods'][0]['equations'][0]['latex']=r'\input{privatefile}'
    p=tmp_path/'c.json';p.write_text(json.dumps(valid))
    with pytest.raises(ContractError,match='UNSAFE_LATEX_EQUATION'):
        render_contract(p,tmp_path/'out',engine='none',report_only=False)

def test_render_latex_only_has_exact_original_contract(valid,tmp_path):
    p=tmp_path/'c.json';raw=json.dumps(valid,ensure_ascii=False).encode();p.write_bytes(raw)
    r=render_contract(p,tmp_path/'out',engine='none',report_only=False)
    assert (tmp_path/'out'/'report_contract.json').read_bytes()==raw
    assert (tmp_path/'out'/'report.tex').is_file()
    assert r['result']['scientific_status_unchanged']=='NOT_EVALUATED'
    assert r['result']['physics_computation_performed'] is False
    assert r['report_pdf'] is None

def test_output_not_overwritten(valid,tmp_path):
    p=tmp_path/'c.json';p.write_text(json.dumps(valid))
    out=tmp_path/'out';out.mkdir();(out/'prior.txt').write_text('original')
    with pytest.raises(ContractError,match='NOT_EMPTY_OR_IMMUTABLE'):render_contract(p,out,engine='none')
    assert (out/'prior.txt').read_text()=='original'

def test_offline_request_generates_response_and_no_science_claim(valid,tmp_path):
    p=tmp_path/'c.json';p.write_text(json.dumps(valid))
    q=tmp_path/'req.json';q.write_text(json.dumps({'api_version':'1.0.0','action':'render','contract_path':str(p),
                                                   'output_directory':str(tmp_path/'out'),'engine':'none'}))
    response=tmp_path/'response.json'
    assert dispatch_request(q,response)==0
    r=json.loads(response.read_text())
    assert r['status']=='LATEX_ONLY' and r['scientific_certification'] is False

def test_bad_request_failure_response(valid,tmp_path):
    p=tmp_path/'req.json';p.write_text(json.dumps({'api_version':'2.0.0','action':'render'}))
    response=tmp_path/'res.json'
    assert dispatch_request(p,response)==2
    assert json.loads(response.read_text())['status']=='FAIL'

def test_from_euler_summary_conversion(tmp_path):
    s={'schema':'SST-EULER-DIAGNOSER-0.1.0','scientific_gates':{'G4_spatial_convergence':'UNRESOLVED'},
       'run_count':18,'completed_count':14}
    p=tmp_path/'summary.json';p.write_text(json.dumps(s))
    o=build_euler(p,tmp_path/'contract.json');c=json.loads(o.read_text())
    assert c['family']['plugin']=='euler3d'
    assert c['conclusion']['scientific_status']=='UNRESOLVED'

def test_raw_contract_pdf_includes_gate_and_hash(tmp_path):
    import shutil
    if not shutil.which('pdflatex'):pytest.skip('pdflatex not installed')
    p=build_contract(LEDGER,tmp_path/'c.json')
    out=tmp_path/'output'
    r=render_contract(p,out,engine='pdflatex')
    assert Path(r['report_pdf']).stat().st_size>20_000
    assert Path(r['contract_pdf']).stat().st_size>20_000
    assert 'report_contract.json' in zipfile.ZipFile(r['result']['report_only_zip']).namelist()
    assert hashlib.sha256((out/'report_contract.json').read_bytes()).hexdigest()==r['contract_sha256']
