from pathlib import Path
import json
from sst_falsifier.gates import validate_gate_plan,load_gate_plan
from sst_falsifier.science_contract import validate_science_contract,load_science_contract
from sst_falsifier.report import validate_report
from experiment.pipeline import EXPECTED_E010_INDEX
ROOT=Path(__file__).resolve().parents[1]
def test_science_contract_is_complete():
    assert validate_science_contract(load_science_contract(ROOT/'science_contract.json'))==[]
    assert validate_report(ROOT/'report'/'FALSIFIER_REPORT.tex')==[]
    assert validate_gate_plan(ROOT/'gate_plan.json')==[]
def test_repaired_gate_dependencies():
    defs={d.gate_id:d for d in load_gate_plan(ROOT/'gate_plan.json')}
    assert defs['G4'].enabled and defs['G6'].enabled and defs['G7'].enabled
    assert 'G4' not in defs['G5'].requires
    assert 'G1' not in defs['G3'].requires
    assert {'G4','G5','G6','G7'}<=set(defs['G8'].requires)
def test_e010_source_pointer_and_pin():
    src=json.loads((ROOT/'source_contract.json').read_text())['sources'][0]
    assert src['relative_path'].endswith('E010-v0.4.0/project.json')
    assert len(EXPECTED_E010_INDEX)==64
    assert 'zip' not in src['relative_path'].lower()
