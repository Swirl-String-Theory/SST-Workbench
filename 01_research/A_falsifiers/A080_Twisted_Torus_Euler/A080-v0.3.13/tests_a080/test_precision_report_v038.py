"""A080-v0.3.8: per-run diagnostics are published without physics-status inflation."""
from __future__ import annotations
import hashlib,json,uuid
from pathlib import Path
import pytest
from precision_report import ROOT,_framework_report_module,_auto_result_tex,publish_precision_report

def put(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n',encoding='utf-8')

def prepared(tmp_path):
    out=tmp_path/('A080_v038_report_test_'+uuid.uuid4().hex)
    out.mkdir()
    put(out/'CAMPAIGN_CONFIG.json',{'N':16,'box':5.,'core':.25,'t_end':.035,'dt_max':.0035,'n_values':[0,2],
                                    'epsilon':1e-4,'samples':256})
    put(out/'PROVENANCE.json',{'version':'v0.3.8','provider':'cuda','precision':'float64'})
    put(out/'GPU_EXECUTION.json',{'executed':True,'device_name':'TEST_DEVICE_NOT_HARDWARE_EVIDENCE',
         'actual_backend':'torch_cuda_fp64','config_sha256':'abcdef',
         'geometry':{'core_cells':.8},'results':[
             {'n':0,'delta_sigma':0.,'steps':10,'energy_drift_relative':1e-13,'fit':{'sigma':.003,'status':'ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID'}},
             {'n':2,'delta_sigma':-.001,'steps':10,'energy_drift_relative':2e-13,'fit':{'sigma':.002,'status':'ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID'}}]})
    return out

def test_scientific_results_are_in_report_fragment(tmp_path):
    out=prepared(tmp_path);md=_framework_report_module(ROOT)
    text=_auto_result_tex(ROOT,out,'v0.3.8',md)
    assert '0.003' in text and '0.002' in text and '-0.001' in text
    assert 'NOT SCIENTIFICALLY QUALIFIED' in text
    assert 'Framework 2/3 execution admission' in text
    assert 'ACTUAL SIX-POINT GRID' in text
    assert 'NOT\\_AVAILABLE' not in text

def test_actual_framework_tex_compiler_or_graceful_fallback(tmp_path):
    out=prepared(tmp_path)
    meta=publish_precision_report(ROOT,out)
    ext=ROOT.parent/meta['external_sidecar_pdf']
    try:
        assert meta['report_qualified'] is False
        assert meta['framework_native_worker_attested'] is False
        assert meta['framework_2of3_science_admission']=='NOT_ASSESSED'
        assert (out/'REPORT.pdf').read_bytes().startswith(b'%PDF-')
        assert ext.read_bytes()==(out/'REPORT.pdf').read_bytes()
        assert meta['pdf_sha256']==hashlib.sha256((out/'REPORT.pdf').read_bytes()).hexdigest()
        assert (out/'report'/'FALSIFIER_REPORT.tex').is_file()
        assert (out/'report'/'AUTO_RESULTS.tex').is_file()
        assert meta['status'] in ('FULL_TEX_RENDER_DIAGNOSTIC_ONLY','DEGRADED_REPORTLAB_DIAGNOSTIC_ONLY')
        with pytest.raises(FileExistsError):publish_precision_report(ROOT,out)
    finally:
        ext.unlink(missing_ok=True)

def test_latex_failure_produces_labeled_pdf_without_false_pass(tmp_path,monkeypatch):
    out=prepared(tmp_path)
    engine=_framework_report_module(ROOT)
    def unavailable(*args,**kwargs):raise RuntimeError('synthetic latex installation missing')
    monkeypatch.setattr(engine,'compile_report_pdf',unavailable)
    meta=publish_precision_report(ROOT,out)
    ext=ROOT.parent/meta['external_sidecar_pdf']
    try:
        assert meta['status']=='DEGRADED_REPORTLAB_DIAGNOSTIC_ONLY'
        assert meta['report_qualified'] is False
        assert meta['renderer']=='reportlab (degraded)'
        assert (out/'REPORT.pdf').read_bytes().startswith(b'%PDF-')
    finally:ext.unlink(missing_ok=True)

def test_fail_closed_missing_original_run_identity(tmp_path):
    out=prepared(tmp_path)
    put(out/'PROVENANCE.json.tmp',{})
    (out/'PROVENANCE.json').write_text('{"provider":"intel"}\n')
    with pytest.raises(ValueError,match='Missing original run version'):
        publish_precision_report(ROOT,out)

def test_cli_packaging_contains_published_report():
    source=(ROOT/'run_precision_gpu.py').read_text(encoding='utf8')
    assert source.index('publish_precision_report(ROOT,dest)') < source.index("zipfile.ZipFile(archive,'x'")
    assert "'REPORT.pdf'" in (ROOT/'precision_report.py').read_text(encoding='utf8')
    assert (ROOT/'_sst_runtime'/'sst_falsifier'/'report.py').is_file()
