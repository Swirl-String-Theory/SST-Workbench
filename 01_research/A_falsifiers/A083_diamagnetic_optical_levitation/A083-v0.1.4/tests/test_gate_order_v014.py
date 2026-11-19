"""Unit-only gate logic: fixtures never constitute hardware execution."""
import numpy as np
from pathlib import Path
from experiment.gate_parity import eval_cpp_gate, eval_intel_gate
CONFIG={'auto_backends':{'numeric_tolerance_cpp':1e-10,'numeric_tolerance_gpu':2e-5},'gpu':{'provider':'intel'}}
def _fixture(cpp=True,gpu=True):
    ref=np.linspace(.1,1.5,150)
    rec={'py':{'scientific_execution':True,'observable':ref.tolist(),'input_sha256':'a'*64,'actual_backend':'python'}}
    for name,enabled,impl in [('cpp',cpp,'pybind11'),('gpu',gpu,'sycl-native-dd32')]:
        rec[name]={'scientific_execution':enabled,'actual_backend':impl,'observable':(ref*(1+1e-12)).tolist() if enabled else [],'input_sha256':'a'*64,'status':'EXECUTED' if enabled else 'BLOCKED'}
    return {'scientific':rec,'same_input_and_time':True,'status':'EXECUTION_CONTRACT_PASS' if cpp or gpu else 'EXECUTION_CONTRACT_BLOCKED'}
def test_missing_gpu_unresolved(): assert eval_intel_gate(_fixture(gpu=False),CONFIG)['status']=='UNRESOLVED'
def test_missing_cpp_unresolved(): assert eval_cpp_gate(_fixture(cpp=False),CONFIG)['status']=='UNRESOLVED'
def test_logic_positive_without_hardware_claim():
    assert eval_cpp_gate(_fixture(),CONFIG)['status']=='PASS'
    assert eval_intel_gate(_fixture(),CONFIG)['status']=='PASS'
def test_logic_large_error_fails():
    m=_fixture();m['scientific']['gpu']['observable']=(np.array(m['scientific']['gpu']['observable'])*1.01).tolist()
    assert eval_intel_gate(m,CONFIG)['status']=='FAIL'
def test_wrong_backend_identity_blocks():
    m=_fixture();m['scientific']['gpu']['actual_backend']='numpy.cpu'
    assert eval_intel_gate(m,CONFIG)['status']=='UNRESOLVED'
def test_different_input_blocks():
    m=_fixture();m['same_input_and_time']=False
    assert eval_cpp_gate(m,CONFIG)['status']=='UNRESOLVED'
def test_g10_deferred_by_instance_pipeline():
    t=(Path(__file__).parents[1]/'experiment/pipeline.py').read_text()
    executable='\n'.join(line for line in t.splitlines() if not line.lstrip().startswith('#'))
    assert 'ledger.run_evaluators(' not in executable
    assert "ledger.record('G10'" not in executable

def test_intel_runner_bootstrap():
    r=Path(__file__).parents[1]
    assert '_sst_runtime' in (r/'run_a083_intel_arc.cmd').read_text()
    assert 'ROOT/"_sst_runtime"' in (r/'tools/run_a083_intel.py').read_text()
