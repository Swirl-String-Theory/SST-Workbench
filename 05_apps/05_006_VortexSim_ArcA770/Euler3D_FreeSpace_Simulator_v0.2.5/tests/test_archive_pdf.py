"""No heavy NPZ arrays or external app state required by ARCHIVE report tests."""
import csv
import io
import json
import zipfile

from pypdf import PdfReader

from free_euler.reporting import collect,read_source,write_pdf,write_summary_files


def _run_folder(root, name, n=48, status='COMPLETED_EXPLORATORY'):
    d=root/name
    d.mkdir(parents=True)
    (d/'config.json').write_text(json.dumps({'grid':n,'box':6.,'sigma':.4,'preset':'Ruban T(2,3)',
        'backend':'xpu','dt_cap':.0005,'final_time':.006,'density':1.,'circulation':1.}))
    (d/'provenance.json').write_text(json.dumps({'geometry_sha256':{'seed':'abc'}}))
    (d/'result_ledger.json').write_text(json.dumps({'backend_actual':'xpu','run_status':status,
        'actual_time':.006 if status=='COMPLETED_EXPLORATORY' else .004,
        'initial_projection_relative_change':.04*(48/n)**2}))
    (d/'diagnostics.json').write_text(json.dumps([
        {'time':0,'energy_omega_dot_A':1.0,'energy_u2_inside_box':.98,'boundary_omega_frac':.02},
        {'time':.006,'energy_omega_dot_A':1.0,'energy_u2_inside_box':.980001,'boundary_omega_frac':.019}]))
    return d


def test_report_includes_all_runs_and_flags_incomplete(tmp_path):
    root=tmp_path/'runs';_run_folder(root,'N48',48);_run_folder(root,'N64',64)
    _run_folder(root,'incomplete',96,'MAX_STEPS_REACHED')
    runs,errors=collect([root]);assert len(runs)==3 and not errors
    out=tmp_path/'report.pdf';status=write_pdf(out,runs)
    assert status['n_runs']==3 and status['completed']==2
    txt='\n'.join(page.extract_text() for page in PdfReader(out).pages)
    assert 'MAX_STEPS_REACHED' in txt
    assert 'UNRESOLVED' in txt
    assert '48,64' in txt
    assert 'energy diagnostic mismatch' in txt
    write_summary_files(root,runs,errors)
    assert len((root/'all_runs_summary.csv').read_text().splitlines())==4


def test_read_large_zip_without_decompressing_fields(tmp_path):
    d=_run_folder(tmp_path,'N48')
    z=tmp_path/'large.zip'
    with zipfile.ZipFile(z,'w') as out:
        for name in ('config.json','result_ledger.json','diagnostics.json','provenance.json'):
            out.write(d/name,'folder/'+name)
        out.writestr('folder/field_step_00000.npz',b'STUB_NOT_A_REAL_NPZ')
    records,error=read_source(z)
    assert not error and len(records)==1 and records[0].n==48


def test_report_field_pair_csv_is_labeled_external(tmp_path):
    root=tmp_path/'runs';_run_folder(root,'N48')
    p=tmp_path/'pairs.csv';p.write_text('t,coarse,fine,omega,velocity\n.006,48,64,.008,.01\n.006,64,80,.003,.005\n')
    records,_=collect([root]);pdf=tmp_path/'report.pdf'
    write_pdf(pdf,records,field_csv=p)
    txt=' '.join(page.extract_text() for page in PdfReader(pdf).pages)
    assert 'not independently recomputed by ARCHIVE' in txt.replace('\n',' ')


def test_archiver_marks_missing_ledger_as_unknown(tmp_path):
    root=tmp_path/'runs';d=root/'crashed';d.mkdir(parents=True)
    (d/'config.json').write_text(json.dumps({'grid':128,'backend':'xpu'}))
    (d/'field_step_00000.npz').write_bytes(b'FILE_BODY_MUST_NOT_BE_OPENED')
    found,error=collect([root])
    assert not error and len(found)==1
    assert found[0].status=='UNKNOWN_NO_RESULT_LEDGER'

def test_output_zip_metadata_is_discovered_without_reading_npz(tmp_path):
    d=tmp_path/'broken.zip'
    with zipfile.ZipFile(d,'w') as zz:
        zz.writestr('crashed/field_step_00000.npz',b'corrupt npz permitted for report')
        zz.writestr('crashed/config.json',json.dumps({'grid':256,'backend':'xpu'}))
    runs,err=collect([d]);assert len(runs)==1 and not err
    assert runs[0].status=='UNKNOWN_NO_RESULT_LEDGER'


def test_archive_command_embeds_pdf_and_csv(tmp_path,monkeypatch):
    import free_euler.cli as cli
    root=tmp_path/'Euler3D_FreeSpace_Simulator_v0.2.5';root.mkdir()
    out=root/'Euler3D_FreeSpace_Simulator_v0.2.5-outputs'
    _run_folder(out,'GUI_RUN_001',48)
    monkeypatch.setattr(cli,'ROOT',root)
    monkeypatch.setattr(cli,'OUT',out)
    monkeypatch.setattr(cli,'VERSION','v0.2.5')
    result=cli.archive(include_siblings=False)
    assert result['summary']['n_runs']==1
    target=tmp_path/'Euler3D_FreeSpace_Simulator_v0.2.5-outputs.zip'
    assert target.exists() and (out/'report.pdf').exists()
    with zipfile.ZipFile(target) as z:
        assert any(s.endswith('/report.pdf') for s in z.namelist())
        assert any(s.endswith('/all_runs_summary.json') for s in z.namelist())
    assert target.with_suffix('.zip.sha256').is_file()
    compact=tmp_path/'Euler3D_FreeSpace_Simulator_v0.2.5-REPORT_ONLY.zip'
    with zipfile.ZipFile(compact) as z:
        assert 'report.pdf' in z.namelist()
        assert 'all_runs_metadata.json' in z.namelist()
        assert not any(x.endswith('.npz') for x in z.namelist())
