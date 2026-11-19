from pathlib import Path
import json
from verify_euler_generator import locate

def test_generator_missing_is_not_invented(tmp_path):
    v=locate(workbench_root=str(tmp_path))
    assert v['status']=='NOT_FOUND'

def test_generator_exact_version_local_detection(tmp_path):
    folder=tmp_path/'arbitrary_catalog'/'EulerTrajectoryResolutionGenerator_v0.4.0'
    folder.mkdir(parents=True)
    (folder/'README.md').write_text('Euler Trajectory Resolution Generator version v0.4.0')
    v=locate(workbench_root=str(tmp_path))
    assert v['status']=='FOUND_PATH_ONLY'
    assert v['api_integration']=='NOT_IMPLEMENTED'
    assert Path(v['path'])==folder

def test_wrong_version_not_accepted(tmp_path):
    folder=tmp_path/'EulerTrajectoryResolutionGenerator_v0.3.0'
    folder.mkdir()
    (folder/'README.md').write_text('v0.3.0')
    v=locate(workbench_root=str(tmp_path))
    assert v['status']=='NOT_FOUND'

def test_exact_full_path_override(tmp_path):
    folder=tmp_path/'EulerTrajectoryResolutionGenerator_v0.4.0'
    folder.mkdir()
    (folder/'pyproject.toml').write_text('[project]\nversion="0.4.0"')
    v=locate(explicit=str(folder),workbench_root=str(tmp_path))
    assert v['status']=='FOUND_PATH_ONLY'

def test_directory_without_source_evidence_does_not_pass(tmp_path):
    (tmp_path/'EulerTrajectoryResolutionGenerator_v0.4.0').mkdir()
    assert locate(workbench_root=str(tmp_path))['status']=='UNQUALIFIED'
