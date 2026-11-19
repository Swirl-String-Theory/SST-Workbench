import json,sys
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kelvin3g.bridge import verify_seeds,preflight,verify_euler_sources
from kelvin3g.pdf_service import contract_for_analysis
from tools.extract_core_profile import sample_periodic
import numpy as np

def test_three_upstream_seed_hashes_and_torus():
    d=verify_seeds();assert d['status']=='PASS';assert len(d['records'])==3
    assert all(q['torus_residual_max']<1e-14 for q in d['records'])

def test_invalid_seed_changed_fails(tmp_path):
    import shutil
    shutil.copy(ROOT/'seeds/SEED_MANIFEST.json',tmp_path/'SEED_MANIFEST.json')
    for q in json.loads((tmp_path/'SEED_MANIFEST.json').read_text())['files']:
        shutil.copy(ROOT/'seeds'/q['filename'],tmp_path/q['filename'])
    with (tmp_path/'RUBAN_T23_B0_0p154_N2048_EQUAL_ARCLENGTH.xyz').open('a') as f:f.write('0 0 0\n')
    with pytest.raises(ValueError,match='HASH_MISMATCH'):verify_seeds(tmp_path)

def test_missing_original_source_never_passes():
    d=preflight({'SST_WORKBENCH_ROOT':'/definitely-not-a-user-workbench',
                 'SST_EULER_GENERATOR':'/definitely-missing-euler'})
    assert d['status']=='BLOCKED';assert d['checks']['ruban_seeds']['status']=='PASS'
    assert d['checks']['framework']['status']=='BLOCKED';assert d['claims']['framework_technical']=='NOT_VERIFIED'

def test_user_source_requires_exact_source_files(tmp_path):
    (tmp_path/'resolver').mkdir();(tmp_path/'resolver/run.py').write_text('# fake')
    with pytest.raises((FileNotFoundError,ValueError)):verify_euler_sources(tmp_path)

def test_app07_v020_contract_schema_strict():
    a={'schema':'KELVIN-THREE-GATES-MATCHED-DIAGNOSTIC-2','K01':{'status':'BLOCKED','reason':'no encounters'},
       'K02':{'status':'UNRESOLVED','reason':'no material core'},'K03':{'status':'BLOCKED','reason':'no physical force'}}
    obj=contract_for_analysis(a)
    schema=json.loads((ROOT/'reference_attestations/app07_report_contract_v1.schema.json').read_text())
    errors=list(Draft202012Validator(schema).iter_errors(obj))
    assert errors==[],str([x.message for x in errors]);assert len(obj['gates'])==4
    assert all(g['status']!='PASS' for g in obj['gates'])
    assert obj['framework']['reporter_role']=='RENDER_ONLY_NO_SCIENCE_PROMOTION'

def test_centered_cell_origin_exact_grid_sample():
    N=16;L=4.;field=np.zeros((N,N,N,3),float)
    x=np.arange(N)*L/N-L/2+L/(2*N)
    field[...,0]=x[:,None,None]
    out=sample_periodic(field,np.array([[x[5],x[5],x[5]]]),L,'centered_cell')
    assert abs(out[0,0]-x[5])<1e-14
