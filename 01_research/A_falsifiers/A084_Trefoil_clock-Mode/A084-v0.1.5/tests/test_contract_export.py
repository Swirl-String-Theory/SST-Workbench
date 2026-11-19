import importlib.util,json
from pathlib import Path

def test_embedded_app07_report_schema_contract():
 root=Path(__file__).resolve().parents[1]
 schema=json.loads((root/'docs/report_contract_v1.schema.json').read_text())
 assert schema['properties']['contract_version']['const']=='1.0.0'
 assert 'gates' in schema['required']
 assert schema['properties']['gates']['minItems']==1

def test_gate_failure_not_promoted():
 root=Path(__file__).resolve().parents[1]
 import sys
 sys.path.insert(0,str(root/'scripts'))
 from audit_and_report import build_contract
 record={'id':'qualification_gpu','source_path':'qualification_gpu/run.json','sha256':'a'*64,'series':[],
   'json':{'backend':'xpu_fp32_torch_real_gpu','configuration':{'numerics':{'energy_tol':1e-3,'div_rms_tol':1e-8}},
     'provenance':{'upstream_verified':True,'a075_verified':True},'resolution':{'preflight_qualified':True},
     'numerical_gates':{'max_energy_relative_drift':1e-4,'max_divergence_rms':2.9e-5}}}
 c=build_contract([record],None)
 assert {x['id']:x['status'] for x in c['gates']}['G2']=='FAIL'
 assert c['conclusion']['scientific_status']=='UNRESOLVED'
