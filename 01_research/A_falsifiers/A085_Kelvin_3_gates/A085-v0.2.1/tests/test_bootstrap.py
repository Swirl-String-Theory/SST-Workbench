import importlib.util
import json
from pathlib import Path

p=Path(__file__).resolve().parents[1]/'tools'/'bootstrap_framework_instance.py'
spec=importlib.util.spec_from_file_location('bootstrap_framework_instance',p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_registry_conflict_exact_id(tmp_path):
    reg=tmp_path/'catalog_index.json'
    reg.write_text(json.dumps({'catalog':{'A081':{},'A082-v0.1.0':{}}}))
    assert m.id_present_in_json(reg,'A081') is True
    assert m.id_present_in_json(reg,'A082') is True
    assert m.id_present_in_json(reg,'A083') is False

def test_registry_fail_if_malformed_json(tmp_path):
    reg=tmp_path/'family_hierarchy.json'
    reg.write_text('not a json')
    try:m.id_present_in_json(reg,'A111')
    except json.JSONDecodeError:pass
    else:assert False
