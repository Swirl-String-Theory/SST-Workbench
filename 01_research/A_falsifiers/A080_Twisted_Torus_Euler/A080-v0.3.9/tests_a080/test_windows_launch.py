from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]

def test_windows_launcher_does_not_invoke_gpu_env_for_freeze():
    script=(ROOT/'run_all.cmd').read_text(encoding='utf8')
    assert 'gpu_env_setup.cmd' not in script
    assert 'progress_supervisor.py' in script
    assert 'if /I "%MODE%"=="EULER_CHECK"' in script
    assert 'exit /b %ERRORLEVEL%' not in script[script.index('if /I "%MODE%"=="EULER_CHECK"'):script.index('REM No automatic GPU')]

def test_optional_gpu_environment_has_safe_quoted_workdir():
    script=(ROOT/'gpu_env_setup.cmd').read_text(encoding='utf8')
    assert 'set "A080_INSTANCE=%~dp0."' in script
    assert 'auto "%A080_INSTANCE%"' in script
    assert 'auto "%~dp0"' not in script

def test_generator_path_is_explicit_and_reference_only():
    cfg=json.loads((ROOT/'configs/euler_generator_v0.4.0.json').read_text())
    assert cfg['workbench_root']==r'C:\workspace\projects\SST-Workbench'
    assert cfg['expected_extracted_basename']=='EulerTrajectoryResolutionGenerator_v0.4.0'
    assert cfg['simulation_integrates_generator_api'] is True
    assert 'reference' in cfg['api_scope'].lower()
    assert cfg['explicit_installation_directory']==r'C:\workspace\projects\SST-Workbench\04_tools\A_geometry\4_A004_EulerGenerator\EulerTrajectoryResolutionGenerator_v0.4.0'
