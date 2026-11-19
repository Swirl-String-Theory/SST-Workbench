"""Output path regression for A081-v0.2.3. No GPU required."""
import hashlib,json,zipfile,tempfile,shutil,uuid
from pathlib import Path
import pytest
from src.output_paths import output_base,work_base,new_run_paths,DEFAULT_OUTPUT_BASE
from src.run_report import package,generate
from src import workflow

ST = '20261107T040506123456Z'

@pytest.fixture
def short_work():
    # On Windows pytest's default tmp_path can be too deep for the real GPU
    # report path; test regular output behavior through a genuinely short path.
    base=Path(tempfile.gettempdir())/'a081t'/uuid.uuid4().hex[:8]
    base.mkdir(parents=True)
    yield base
    shutil.rmtree(base,ignore_errors=True)


def test_default_relative_base_is_sibling(monkeypatch,tmp_path):
    monkeypatch.delenv('A081_OUTPUT_BASE',raising=False)
    monkeypatch.delenv('A081_WORK_BASE',raising=False)
    project=tmp_path/'A081-v0.2.3';project.mkdir()
    assert output_base(project)==tmp_path/'A081-v0.2.3_outputs'


def test_relative_base_not_relative_to_cwd(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    project=tmp_path/'work'/'A081-v0.2.3';project.mkdir(parents=True)
    monkeypatch.setenv('A081_OUTPUT_BASE','../A081-v0.2.3_outputs')
    assert output_base(project)==project.parent/'A081-v0.2.3_outputs'


def test_explicit_output_base_precedence(monkeypatch,tmp_path):
    monkeypatch.setenv('A081_OUTPUT_BASE','env-output')
    project=tmp_path/'project';project.mkdir()
    assert output_base(project,'--explicit')==project/'--explicit'


def test_new_paths_and_collision_refusal(tmp_path,short_work):
    root=tmp_path/'version';root.mkdir()
    stage,base,archive=new_run_paths(root,work=short_work,stamp=ST)
    assert base==tmp_path/'A081-v0.2.3_outputs'
    assert stage==short_work/ST
    assert archive==base/f'A081-v0.2.3-{ST}.zip'
    with pytest.raises(FileExistsError):new_run_paths(root,work=short_work,stamp=ST)


def test_archive_format_hash_integrity_and_existing_archives(tmp_path,short_work):
    root=tmp_path/'version';root.mkdir()
    stage,base,target=new_run_paths(root,work=short_work,stamp=ST)
    (stage/'result_ledger.json').write_text(json.dumps({'run_id':ST,'status':'PLAN_ONLY_NOT_EXECUTED','physics_status':'NOT_EVALUATED','gates':{},'scenarios':{}}))
    (stage/'raw.csv').write_text('t,q\n0,0\n')
    package(stage,base,target)
    assert target.is_file()
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert f'{ST}/raw.csv' in z.namelist()
        assert f'{ST}/result_ledger.json' in z.namelist()
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    assert target.with_name(target.name+'.sha256').read_text().split()[0]==digest
    with pytest.raises(FileExistsError):package(stage,base,target)


def test_plan_path_contains_output_artifacts_and_no_solver(monkeypatch,tmp_path,capsys,short_work):
    project=tmp_path/'version';project.mkdir()
    # workflow.BASE contains copied configs, so patch only output path, not source paths
    def short_paths(base,output=None,work=None):
        return new_run_paths(project,output=tmp_path/'finished',work=short_work,stamp=ST)
    monkeypatch.setattr(workflow,'new_run_paths',short_paths)
    def forbidden(*a,**kw): raise AssertionError('Plan must not run solver or GPU')
    monkeypatch.setattr(workflow,'invoke',forbidden)
    monkeypatch.setattr(workflow,'attest_device',forbidden)
    rc=workflow.main(['--plan','--gpu','arc','--suite','smoke'])
    assert rc==0
    target=tmp_path/'finished'/f'A081-v0.2.3-{ST}.zip'
    assert target.exists()
    with zipfile.ZipFile(target) as z:
        ledger=json.loads(z.read(f'{ST}/result_ledger.json'))
        assert ledger['status']=='PLAN_ONLY_NOT_EXECUTED'
        assert ledger['gates']['G1_REFERENCE_PYTHON_EULER']=='NOT_EXECUTED'
        assert ledger['gates']['G2_DEVICE_GPU_EULER']=='NOT_EXECUTED'
        assert any(name.endswith('_FALSIFIER_REPORT.pdf') for name in z.namelist())
    assert 'A081_ARCHIVE=' in capsys.readouterr().out
