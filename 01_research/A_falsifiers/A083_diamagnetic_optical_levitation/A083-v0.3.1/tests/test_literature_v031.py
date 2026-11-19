"""Literature regression tests: no synthetic records can become G3 proof."""
from pathlib import Path
import json, csv, pytest
from experiment.literature_import import LIT,read_registry,horta_diagnostic,cronin_model,dryad_lvm,audit,ingest,LiteratureError

def test_five_distinct_source_families():
    x=read_registry();assert len(x['sources'])==5
    assert len({s['specimen_id'] for s in x['sources']})==5
    assert all(s['target_G3_qualified'] is False for s in x['sources'])

def test_local_horta_excerpt_converts_4pi_but_does_not_supply_sigma():
    out=horta_diagnostic(LIT/'data/horta_reis_2016_squid_7rows.csv')
    assert out['n_printed_rows']==7
    assert 6<out['temperature_max_K']-out['temperature_min_K']<7
    assert -0.001<out['chi_SI_inferred_at_293_15K']<0
    assert out['sigma_chi_SI'].startswith('NOT_REPORTED')
    assert 'NOT_QUALIFIED' in out['fit_status']

def test_cronin_model_values_are_not_material_measurements():
    out=cronin_model(read_registry())
    assert abs(out['chi_parallel_SI_derived']+5e-6)<1e-15
    assert abs(out['chi_perpendicular_SI_derived']+395e-6)<1e-15
    assert 'NOT_CALIBRATED' in out['status']

def test_audit_output_and_disjoint_specimens(tmp_path):
    out=audit(tmp_path)
    x=json.loads(Path(out).read_text())
    assert x['source_count']==5 and x['G3']=='UNRESOLVED'
    assert x['original_calibrate'].startswith('BLOCKED')
    assert (out.parent/'LITERATURE_RECEIPT.json').exists()

def test_lvm_parser_separately_registers_out_of_plane_raw(tmp_path):
    f=tmp_path/'example.lvm';f.write_text('LabView Measurement\nTime\tTC1\tTC2\tTC3\tTC4\tTC5\tTC6\n0\t19\t20\t21\t22\t23\t24\n0.001\t19.1\t20.1\t21.1\t22.1\t23.1\t24.1\n')
    out=dryad_lvm(f);assert out['rows']==2
    assert out['conductivity_parallel_W_mK'].startswith('NOT_DERIVABLE')
    p=ingest('DRYAD_JOSHI_2025',f,tmp_path/'r');assert p.exists()

def test_rejects_unidentified_source_and_time_reversal(tmp_path):
    f=tmp_path/'test.lvm';f.write_text('0\t19\t20\t21\t22\t23\t24\n-1\t19\t20\t21\t22\t23\t24\n')
    with pytest.raises(LiteratureError,match='Non-increasing'):dryad_lvm(f)
    with pytest.raises(LiteratureError,match='Unknown'):ingest('FAKE_ID',f,tmp_path/'bad')

def test_intake_metrology_remains_unqualified():
    p=LIT.parent/'intake/metrology.json';d=json.loads(p.read_text())
    assert d['evidence_class']=='MISSING_INDEPENDENT_MEASUREMENTS'
    assert d['specimen_id'] is None
    assert all(v['value'] is None for v in d['measurements'].values())

def test_source_excerpt_not_registered_as_real_two_component_chi():
    r=list(csv.DictReader((LIT/'data/horta_reis_2016_squid_7rows.csv').open()))
    assert len(r)==7
    assert all(not x['chi_tensor_orientation'] for x in r)
    assert all(not x['sigma_chi_SI'] for x in r)


def test_optional_horta_pdf_parser_with_testonly_table(tmp_path):
    from reportlab.pdfgen import canvas
    from experiment.literature_import import extract_horta_pdf
    f=tmp_path/'synthetic_horta_table.pdf'
    c=canvas.Canvas(str(f));c.setFont('Courier',9)
    for j in range(7):c.drawString(45,760-20*j,f'1000  {300.01-j:.3f}  -5.691E-02  -5.691E-05')
    c.save()
    a=extract_horta_pdf(f)
    assert a['parsed_rows']==7
    assert a['status'].endswith('NOT_G3')
