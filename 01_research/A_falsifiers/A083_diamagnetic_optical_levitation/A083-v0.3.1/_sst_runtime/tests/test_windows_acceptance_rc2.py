"""Offline tests for the cross-provider Windows acceptance orchestrator."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'tools/acceptance_stage.py'
SUMMARY=ROOT/'tools/acceptance_summary.py'

def load_helper(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_stage_stream_and_receipt_integrity(tmp_path):
    log=tmp_path/'01_CUDA_ENV.log'
    command=[sys.executable,str(RUNNER),'--name','01_CUDA_ENV','--log',str(log),
             '--heartbeat','0.02','--',sys.executable,'-c','import time;time.sleep(0.08);print("DEVICE_READY")']
    p=subprocess.run(command,capture_output=True,text=True,timeout=10)
    assert p.returncode==0 and 'DEVICE_READY' in p.stdout
    assert '[HEARTBEAT]' in p.stdout
    receipt=json.loads(log.with_suffix('.receipt.json').read_text())
    assert receipt['exit_code']==0 and receipt['status']=='PASS'
    assert receipt['log_sha256']==hashlib.sha256(log.read_bytes()).hexdigest()

def test_stage_nonzero_propagates(tmp_path):
    log=tmp_path/'failed.log'
    cp=subprocess.run([sys.executable,str(RUNNER),'--name','failed','--log',str(log),'--',
                       sys.executable,'-c','import sys;print("FAILED");sys.exit(17)'],capture_output=True,text=True,timeout=10)
    assert cp.returncode==17
    assert json.loads(log.with_suffix('.receipt.json').read_text())['status']=='FAIL'

def test_stage_cannot_overwrite(tmp_path):
    log=tmp_path/'existing.log';log.write_text('original')
    cp=subprocess.run([sys.executable,str(RUNNER),'--name','x','--log',str(log),'--',sys.executable,'-c','print(1)'],capture_output=True,text=True,timeout=10)
    assert cp.returncode!=0 and log.read_text()=='original'

def test_summary_missing_stage_fail_closed(tmp_path):
    m=load_helper(SUMMARY,'summary_rc2')
    s=m.summary(tmp_path)
    assert s['status']=='NOT_CERTIFIED' and len(s['errors'])==7

def test_windows_sequence_and_provider_switch():
    text=(ROOT/'run_all_windows_acceptance.cmd').read_text()
    for marker in ('01_CUDA_ENV','02_CUDA_TESTS','03_CUDA_FP64','04_CUDA_DD32',
                   '05_INTEL_ENV','06_INTEL_TESTS','07_INTEL_DD32'):
        assert marker in text
    assert text.count('set "SST_PYTHON="')>=2
    assert 'if errorlevel 1 goto ABORT' in text
    assert '--provider cuda' in text and '--provider intel' in text
    assert 'acceptance_summary.py' in text
    assert 'SST_ACCEPTANCE_LOG_ROOT' in text

def test_summary_three_matching_a999_receipts(tmp_path):
    from tools.acceptance_summary import STAGES,A999,summary
    for stage in STAGES:
        log=tmp_path/(stage+'.log')
        details='STAGE OK\n'
        if stage in A999:
            provider,precision=A999[stage]
            instance=tmp_path/('instance_'+stage);instance.mkdir()
            (instance/'falsifier.toml').write_text(f'[gpu]\nprovider="{provider}"\nprecision="{precision}"\n')
            audit={'instance':str(instance),'status':'PASS_TECHNICAL_INTEGRATION_ONLY',
                   'failures':[],'executed_backend_categories':['py','cpp','gpu'],
                   'numerical_verdict':{'status':'PASS'},'physical_certification':'NOT_EVALUATED'}
            ar=tmp_path/(stage+'.acceptance.json')
            ar.write_text(json.dumps(audit))
            details+='[PRECISION] Acceptance: '+str(ar)+'\n'
        log.write_text(details)
        (tmp_path/(stage+'.receipt.json')).write_text(json.dumps({'stage':stage,'exit_code':0,'status':'PASS',
              'log_file':str(log),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()}))
    assert summary(tmp_path)['status']=='PASS_TECHNICAL_INTEGRATION_ONLY'
    # Tamper a frozen precision: receipts still match, A999 proof must fail.
    instance=tmp_path/'instance_07_INTEL_DD32'
    (instance/'falsifier.toml').write_text('[gpu]\nprovider="intel"\nprecision="float32"\n')
    s=summary(tmp_path)
    assert s['status']=='NOT_CERTIFIED' and any('07_INTEL_DD32' in e for e in s['errors'])


def test_summary_rejects_tampered_stage_log(tmp_path):
    from tools.acceptance_summary import summary
    stage='01_CUDA_ENV'; log=tmp_path/(stage+'.log');log.write_text('before')
    (tmp_path/(stage+'.receipt.json')).write_text(json.dumps({'stage':stage,'status':'PASS','exit_code':0,
            'log_file':str(log),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()}))
    log.write_text('after')
    s=summary(tmp_path)
    assert s['status']=='NOT_CERTIFIED' and any('SHA mismatch' in e for e in s['errors'])
