"""SYNTHETIC fixtures only. Test behavior, never independent experimental evidence."""
from pathlib import Path
import json, csv, math, pytest
import numpy as np
from experiment.experimental_validation import (ROOT,calibrate,predict,score,AdmissionError,sha)
from experiment.magnetostatics import config_objects,field_numpy

def _w(p,columns,rr):
    with Path(p).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows(rr)

def synthetic_sources(tmp):
    x=tmp/'metrology';x.mkdir()
    keys=['ambient_K','density_kg_m3','side_x_m','side_y_m','thickness_m','heat_capacity_J_kgK','conductivity_parallel_W_mK','h_loss_W_m2K','damping_translation_N_s_m','damping_rotation_N_m_s_rad','laser_spot_radius_m','laser_power_W']
    vals=[293.15,2200,.002,.002,5e-5,710.,80.,450.,1e-5,1e-10,.00032,.008]
    meta={'schema':'A083-METROLOGY-1','evidence_class':'independent_experiment',
          'specimen_id':'SYNTHETIC_TEST_SPECIMEN','calibration_family_id':'synthetic_calibration_generator',
          'measurements':{k:{'value':v,'sigma':v*.001,'source_id':'synthetic_only_'+k,'method':'algorithmic fixture'} for k,v in zip(keys,vals)}}
    (x/'metrology.json').write_text(json.dumps(meta))
    cc=[]
    for temp in [285,290,295,300,305]:
        cc.append({'temperature_K':temp,'chi_parallel':-8.5e-5+3e-7*(temp-293.15),
                  'chi_perpendicular':-4.5e-4+2.2e-6*(temp-293.15),'sigma_parallel':1e-7,'sigma_perpendicular':1e-7,
                  'specimen_id':meta['specimen_id'],'run_id':f'synthetic_{temp}'})
    _w(x/'chi_vs_temperature.csv',cc[0].keys(),cc)
    oo=[]
    for i,P in enumerate([.006,.007,.008,.009]):
        oo.append(dict(incident_W=P,reflected_W=P*.25,transmitted_W=P*.10,sigma_incident_W=1e-5,
                       sigma_reflected_W=1e-5,sigma_transmitted_W=1e-5,specimen_id=meta['specimen_id'],run_id='synthetic'+str(i)))
    _w(x/'optical_power.csv',oo[0].keys(),oo)
    base=json.loads((ROOT/'configs/baseline.json').read_text());base['magnet']['remanence_T']=1.0
    mag,_=config_objects(base)
    pts=np.array([[i*.00034-.0017, ((i*7)%20)*.00034-.0017, .0007+.00007*(i%5)] for i in range(25)])
    B=field_numpy(pts,mag,order=20)*1.2
    ff=[]
    for i,(p,b) in enumerate(zip(pts,B)):
        ff.append(dict(zip(['x_m','y_m','z_m'],p))|dict(zip(['Bx_T','By_T','Bz_T'],b))|
                 dict(sigma_B_T=.0001,split='fit' if i<15 else 'validation',measurement_id=f'synthetic_{i}'))
    _w(x/'field_map.csv',ff[0].keys(),ff)
    return x

def test_missing_measurements_block(tmp_path):
    x=tmp_path/'none';x.mkdir()
    with pytest.raises(AdmissionError,match='Missing metrology'):
        calibrate(ROOT,x,tmp_path/'out')

def test_calibrated_synthetic_input_and_integrity(tmp_path):
    x=synthetic_sources(tmp_path)
    c=calibrate(ROOT,x,tmp_path/'out')
    assert math.isclose(c['field']['remanence_T'],1.2,rel_tol=1e-11)
    assert math.isclose(c['optical']['absorptance'],.65,abs_tol=1e-12)
    assert math.isclose(c['chi']['perpendicular']['slope_K_inv'],2.2e-6,rel_tol=1e-10)
    assert (tmp_path/'out/CALIBRATION_RECEIPT.json').exists()
    with pytest.raises(AdmissionError,match='Immutable'):
        calibrate(ROOT,x,tmp_path/'out')

def test_fail_bad_optical_calibration(tmp_path):
    x=synthetic_sources(tmp_path)
    f=x/'optical_power.csv';text=f.read_text();f.write_text(text.replace('0.0015','0.0999'))
    with pytest.raises(AdmissionError):calibrate(ROOT,x,tmp_path/'out')

def test_fail_mismatched_specimen(tmp_path):
    x=synthetic_sources(tmp_path);f=x/'chi_vs_temperature.csv';s=f.read_text().replace('SYNTHETIC_TEST_SPECIMEN','OTHER');f.write_text(s)
    with pytest.raises(AdmissionError,match='specimen mismatch'):calibrate(ROOT,x,tmp_path/'out')

def test_blank_template_not_admitted(tmp_path):
    with pytest.raises(AdmissionError):calibrate(ROOT,ROOT/'experimental/intake',tmp_path/'out')

def test_seal_predictions_and_no_unwitnessed_scoring(tmp_path):
    x=synthetic_sources(tmp_path);calibrate(ROOT,x,tmp_path/'cal')
    design=[]
    for condition in ('laser','dark_sham','fan_sham'):
        for i in range(3):
            design.append(dict(trial_id=f'{condition}_{i}',condition=condition,laser_power_W=.008 if condition=='laser' else 0,
                laser_x_m=.00044,laser_y_m=.00018,on_s=.002,off_s=.055,randomization_block=i))
    d=tmp_path/'trial_design.csv';_w(d,design[0].keys(),design)
    predict(ROOT,tmp_path/'cal/CALIBRATION.json',d,tmp_path/'prediction')
    pp=tmp_path/'prediction/PREDICTIONS.json';cc=tmp_path/'prediction/PREDICTION_COMMITMENT.json'
    assert json.loads(cc.read_text())['prediction_sha256']==sha(pp)
    # No held-out file can enter and no unverifiable local timestamp can close the physical gate.
    study=tmp_path/'study.json';study.write_text(json.dumps({'evidence_class':'independent_experiment','specimen_id':'SYNTHETIC_TEST_SPECIMEN','calibration_family_id':'synthetic_calibration_generator',
    'trajectory_family_id':'synthetic_heldout','blind_before_scoring':True,'randomized':True,'independent_timestamp_witness_verified':False}))
    with pytest.raises(AdmissionError,match='witness'):
        score(ROOT,tmp_path/'cal/CALIBRATION.json',d,pp,cc,tmp_path/'missing.csv',study,tmp_path/'score')
    pred=json.loads(pp.read_text());pred['predictions']['laser_0']['points'][0]['x_m']+=1
    pp.write_text(json.dumps(pred))
    with pytest.raises(AdmissionError,match='commitment'):
        score(ROOT,tmp_path/'cal/CALIBRATION.json',d,pp,cc,tmp_path/'missing.csv',study,tmp_path/'score')
