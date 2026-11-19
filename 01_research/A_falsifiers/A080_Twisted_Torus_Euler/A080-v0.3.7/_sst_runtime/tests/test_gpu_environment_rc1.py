"""Offline integration tests: never install packages or contact wheel indexes."""
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
import importlib.util
import json
import subprocess
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'tools/gpu_env.py'
spec=importlib.util.spec_from_file_location('sst_gpu_env_rc1',SOURCE)
gpu=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gpu)


def test_offline_plan_is_nonmutating(tmp_path):
    cmd=[sys.executable,str(SOURCE),'plan','--provider','intel','--workbench',str(tmp_path)]
    cp=subprocess.run(cmd,capture_output=True,text=True,timeout=10)
    assert cp.returncode==0
    info=json.loads(cp.stdout)
    assert info['status']=='PLAN_ONLY' and not info['mutated']
    assert 'whl/xpu' in info['wheel_index']
    assert list(tmp_path.iterdir())==[]


def test_auto_provider_is_read_from_frozen_toml(tmp_path):
    (tmp_path/'falsifier.toml').write_text('[gpu]\nprovider="cuda"\nprecision="auto"\n')
    assert gpu.provider_from_instance(tmp_path)=='cuda'
    (tmp_path/'falsifier.toml').write_text('[gpu]\nprovider="potato"\n')
    with pytest.raises(gpu.EnvError):gpu.provider_from_instance(tmp_path)


def test_existing_qualified_environment_is_reused_without_mutation(monkeypatch,tmp_path):
    managed=tmp_path/'.venv-sst-falsifier-intel'
    py=gpu.env_python(managed);py.parent.mkdir(parents=True);py.write_bytes(b'existing')
    monkeypatch.setattr(gpu,'inspect_python',lambda path,provider:{'ok':True,'evidence':{'device_available':True}})
    monkeypatch.setattr(gpu,'create_env',lambda *a,**kw:pytest.fail('should not create a new environment'))
    args=SimpleNamespace(provider='intel',instance=None,workbench=tmp_path,env=None,no_create=False)
    provider,env,exe,details,created=gpu.selected_env(args)
    assert (provider,env,exe,created)==('intel',managed,py,False)
    assert py.read_bytes()==b'existing'


def test_invalid_existing_managed_env_must_not_be_overwritten(monkeypatch,tmp_path):
    managed=tmp_path/'.venv-sst-falsifier-cuda';managed.mkdir()
    monkeypatch.setattr(gpu,'inspect_python',lambda path,provider:{'ok':False,'reason':'not qualified'})
    monkeypatch.setattr(gpu,'create_env',lambda *a,**kw:pytest.fail('must not mutate existing invalid environment'))
    args=SimpleNamespace(provider='cuda',instance=None,workbench=tmp_path,env=None,no_create=False)
    with pytest.raises(gpu.EnvError,match='exists but is not qualified'):
        gpu.selected_env(args)


def test_no_create_stops_without_gpu(monkeypatch,tmp_path):
    monkeypatch.setattr(gpu,'inspect_python',lambda path,provider:{'ok':False})
    monkeypatch.setattr(gpu,'create_env',lambda *a,**kw:pytest.fail('must not create'))
    args=SimpleNamespace(provider='cuda',instance=None,workbench=tmp_path,env=None,no_create=True)
    with pytest.raises(gpu.EnvError,match='No qualified'):
        gpu.selected_env(args)


def test_creation_path_is_called_only_for_missing_env(monkeypatch,tmp_path):
    target=tmp_path/'.venv-sst-falsifier-intel'
    calls=[]
    def fake_inspect(path,provider):
        return {'ok':target.exists(),'evidence':{'device_available':True}}
    def fake_create(provider,directory):
        calls.append((provider,directory));directory.mkdir();return gpu.env_python(directory)
    monkeypatch.setattr(gpu,'inspect_python',fake_inspect)
    monkeypatch.setattr(gpu,'create_env',fake_create)
    args=SimpleNamespace(provider='intel',instance=None,workbench=tmp_path,env=None,no_create=False)
    r=gpu.selected_env(args)
    assert r[4] is True and calls==[('intel',target)]


def test_activation_escapes_and_does_not_claim_science(tmp_path):
    p=tmp_path/'env.cmd'
    executable=Path('C:/Program Files/Python/python.exe')
    gpu.emit_activation(p,executable,'cuda',True)
    receipt=p.read_text(encoding='utf-8')
    # pathlib returns Windows backslashes on Windows, forward slashes on POSIX.
    # Match the native representation rather than assuming one platform.
    assert 'set "SST_PYTHON='+str(executable)+'"' in receipt
    assert 'set "SST_GPU_LANE=cuda"' in receipt
    assert 'set "SST_GPU_ENV_VERIFIED=1"' in receipt
    with pytest.raises(gpu.EnvError,match='Unsafe'):
        gpu.emit_activation(p,Path('C:/bad%PATH%/python.exe'),'cuda',True)


def test_windows_activation_receipt_preserves_spaces_and_backslashes(tmp_path):
    # Force Windows-style paths even when tests run on Linux.
    executable=PureWindowsPath(r'C:\Program Files\Python\python.exe')
    receipt=tmp_path/'intel_activate.cmd'
    gpu.emit_activation(receipt,executable,'intel',True)
    value=receipt.read_text(encoding='utf-8')
    assert 'set "SST_PYTHON='+str(executable)+'"' in value
    assert 'set "SST_GPU_LANE=intel"' in value
    assert 'set "SST_GPU_ENV_VERIFIED=1"' in value


def test_cuda_build_is_multimode_not_mislabelled_dd32():
    src=(ROOT/'sst_falsifier/cuda_dd32.py').read_text()
    assert "'precision':'multi_mode_binary'" in src
    assert "'supported_precision_modes':['dd32-fp32x2','float64']" in src
    assert "'precision':'dd32-fp32x2','supported_precision_modes'" not in src


def test_isolated_gpu_instance_launcher_and_precision(tmp_path):
    from tools.new_falsifier import generate
    dest=tmp_path/'A999-gpu'
    generate('A999','gpu_environment_fixture',dest,profile='gpu')
    run=(dest/'run_all.cmd').read_text()
    assert 'gpu_env_setup.cmd' in run and '"gpu"=="gpu"' in run
    assert (dest/'gpu_env_setup.cmd').exists()
    assert (dest/'_sst_runtime/tools/gpu_env.py').exists()
    manifest=json.loads((dest/'_sst_runtime/RUNTIME_SNAPSHOT_MANIFEST.json').read_text())
    assert any(item['path']=='tools/gpu_env.py' for item in manifest['files'])
