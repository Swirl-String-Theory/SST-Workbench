from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_windows_launcher_avoids_trailing_backslash_argument():
    raw=(ROOT/'gpu_env_setup.cmd').read_text(encoding='utf-8')
    assert 'auto "%~dp0."' in raw
    assert 'auto "%~dp0"' not in raw
    assert 'falsifier.toml' in raw

def test_no_gpu_bootstrap_during_freeze_or_preflight():
    raw=(ROOT/'run_all.cmd').read_text(encoding='utf-8')
    assert '"%MODE%"=="FREEZE"' in raw
    assert '"%MODE%"=="BACKEND_PREFLIGHT"' in raw
    assert 'A083_GPU_REQUIRED=0' in raw
    assert 'if "%A083_GPU_REQUIRED%"=="1"' in raw

def test_embedded_framework_is_not_modified():
    from framework_bootstrap import resolve_framework_root
    assert resolve_framework_root()==ROOT/'_sst_runtime'
