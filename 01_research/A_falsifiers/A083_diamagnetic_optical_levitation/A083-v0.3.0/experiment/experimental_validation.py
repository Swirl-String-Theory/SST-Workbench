"""A083-v0.3.0: independent metrology, sealed predictions and held-out trajectory scoring.

No measured data are bundled. Every real-data gate fails CLOSED on absent or unqualified data.
The v0.2.0 Maxwell/material equations are imported without editing those kernels.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, sys
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
from scipy.stats import chi2 as chi2_dist
from experiment.magnetostatics import config_objects, field_numpy
from experiment.photothermal import linearized_mechanics, simulate_coupled

ROOT = Path(__file__).resolve().parents[1]
KEYS = ('x_m','y_m','z_m','roll_rad','pitch_rad','yaw_rad')
SIGMAS = tuple('sigma_'+k for k in KEYS)

class AdmissionError(ValueError): pass

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def emit(path, obj):
    p=Path(path);p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists(): raise AdmissionError(f'Immutable output exists; use new study/run ID: {p}')
    p.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf8')
    return p

def rows(path,fields,min_rows=1):
    p=Path(path)
    if not p.is_file():raise AdmissionError(f'Missing independent evidence: {p.name}')
    with p.open(newline='',encoding='utf-8-sig') as f:
        rd=csv.DictReader(f)
        if not rd.fieldnames or not set(fields)<=set(rd.fieldnames):
            raise AdmissionError(f'{p.name}: required columns {sorted(fields)}')
        a=list(rd)
    if len(a)<min_rows:raise AdmissionError(f'{p.name}: requires >={min_rows} rows, found {len(a)}')
    return a

def number(row,key,positive=False):
    try:n=float(row[key]);assert math.isfinite(n)
    except (ValueError,KeyError,TypeError,AssertionError):raise AdmissionError(f'Invalid {key}: {row.get(key)}')
    if positive and not n>0:raise AdmissionError(f'{key} must be positive')
    return n

def metrology_field(meta,key):
    entry=meta.get('measurements',{}).get(key)
    if not isinstance(entry,dict) or 'value' not in entry or not entry.get('source_id') or not entry.get('method'):
        raise AdmissionError(f'Missing independently measured metrology entry {key}')
    value=number(entry,'value',True);sigma=number(entry,'sigma',True)
    return value,sigma

def weighted_line(t,y,sigma,t0):
    d=np.asarray(t,float)-t0; y=np.asarray(y,float);sig=np.asarray(sigma,float)
    A=np.column_stack([np.ones(len(d)),d]); normal=A.T@((1/sig**2)[:,None]*A)
    if np.linalg.cond(normal)>1e12:raise AdmissionError('Chi fit ill-conditioned')
    cov=np.linalg.inv(normal); b=cov@(A.T@(y/sig**2))
    chisq=float(np.sum(((y-A@b)/sig)**2)); df=len(y)-2
    return {'intercept':float(b[0]),'slope_K_inv':float(b[1]),'covariance':cov.tolist(),
            'reduced_chisq':chisq/df,'n':len(y),'temperature_span_K':float(np.ptp(t))}

def calibrate(root,source,out):
    root=Path(root);source=Path(source);out=Path(out)
    meta_path=source/'metrology.json'
    if not meta_path.exists():raise AdmissionError('Missing metrology.json; no numeric placeholders accepted')
    meta=json.loads(meta_path.read_text(encoding='utf8'))
    if meta.get('evidence_class')!='independent_experiment' or not meta.get('specimen_id') or not meta.get('calibration_family_id'):
        raise AdmissionError('Metrology must identify independent real measurements and calibration family')
    t0, sig_t0=metrology_field(meta,'ambient_K')
    material={}
    for k in ('density_kg_m3','side_x_m','side_y_m','thickness_m','heat_capacity_J_kgK',
              'conductivity_parallel_W_mK','h_loss_W_m2K','damping_translation_N_s_m',
              'damping_rotation_N_m_s_rad','laser_spot_radius_m','laser_power_W'):
        material[k]={'value':metrology_field(meta,k)[0],'sigma':metrology_field(meta,k)[1]}
    chi_rows=rows(source/'chi_vs_temperature.csv', ['temperature_K','chi_parallel','chi_perpendicular','sigma_parallel','sigma_perpendicular','specimen_id'],4)
    if any(r['specimen_id']!=meta['specimen_id'] for r in chi_rows):raise AdmissionError('Chi specimen mismatch')
    T=[number(r,'temperature_K',True) for r in chi_rows]
    if np.ptp(T)<6:raise AdmissionError('Independent chi(T) temperature span must be >=6 K')
    fits={}
    for k in ('parallel','perpendicular'):
        fit=weighted_line(T,[number(r,'chi_'+k) for r in chi_rows],[number(r,'sigma_'+k,True) for r in chi_rows],t0)
        if fit['intercept']>=0 or abs(fit['intercept'])>1e-2 or fit['reduced_chisq']>4:
            raise AdmissionError('Unphysical/poorly fitted diamagnetic chi_'+k)
        fits[k]=fit
    optical=rows(source/'optical_power.csv', ['incident_W','reflected_W','transmitted_W','sigma_incident_W','sigma_reflected_W','sigma_transmitted_W','specimen_id'],3)
    fr=[]; uncert=[]
    for r in optical:
        if r['specimen_id']!=meta['specimen_id']:raise AdmissionError('Optical specimen mismatch')
        I=number(r,'incident_W',True);R=number(r,'reflected_W');P=number(r,'transmitted_W')
        if R<0 or P<0 or R+P>I:raise AdmissionError('Invalid independent optical power balance')
        sI=number(r,'sigma_incident_W',True);sR=number(r,'sigma_reflected_W',True);sP=number(r,'sigma_transmitted_W',True)
        A=1-(R+P)/I
        sA=math.sqrt((sR/I)**2+(sP/I)**2+((R+P)*sI/I**2)**2)
        fr.append(A);uncert.append(sA)
    ww=1/np.square(uncert); absorp=float(np.dot(ww,fr)/sum(ww));sig_abs=float(1/math.sqrt(sum(ww)))
    if not 0<absorp<1 or np.ptp(fr)>0.08:raise AdmissionError('Optical calibration inconsistent')
    fm=rows(source/'field_map.csv',['x_m','y_m','z_m','Bx_T','By_T','Bz_T','sigma_B_T','split'],20)
    ss=[r for r in fm if r['split']=='fit'];hh=[r for r in fm if r['split']=='validation']
    if len(ss)<12 or len(hh)<8:raise AdmissionError('Field survey requires >=12 fit and >=8 held-out locations')
    baseline=json.loads((root/'configs/baseline.json').read_text());baseline['magnet']['remanence_T']=1.0
    magnet,graphite=config_objects(baseline)
    def compare(rr):
        pts=np.array([[number(r,k) for k in ('x_m','y_m','z_m')] for r in rr]);
        if np.any(pts[:,2]<=0):raise AdmissionError('Field survey points must be above top magnet faces')
        b_meas=np.array([[number(r,k) for k in ('Bx_T','By_T','Bz_T')] for r in rr]);
        sig=np.array([number(r,'sigma_B_T',True) for r in rr])[:,None]
        pred=field_numpy(pts,magnet,order=20)
        return pred,b_meas,np.broadcast_to(sig,pred.shape)
    P,Y,S=compare(ss);w=1/S**2
    br=float(np.sum(w*P*Y)/np.sum(w*P*P));sig_br=math.sqrt(1/float(np.sum(w*P*P)))
    if not 0<br<2.5:raise AdmissionError('Field fitted remanence not physically admissible')
    P2,Y2,S2=compare(hh);rr=(br*P2-Y2)/S2
    reduced=float(np.mean(rr**2));maxnorm=float(np.max(np.abs(rr)))
    if reduced>9 or maxnorm>6:raise AdmissionError(f'Independent field validation fails: reduced={reduced:.3g}, max_sigma={maxnorm:.3g}')
    source_hashes={f.name:sha(f) for f in [meta_path,source/'chi_vs_temperature.csv',source/'optical_power.csv',source/'field_map.csv']}
    data={'schema':'A083-INDEPENDENT-CALIBRATION-1','evidence_class':'independent_experiment',
      'specimen_id':meta['specimen_id'],'calibration_family_id':meta['calibration_family_id'],
      'ambient_K':t0,'ambient_sigma_K':sig_t0,'chi':fits,
      'optical':{'absorptance':absorp,'sigma':sig_abs,'n':len(fr),'spread':float(np.ptp(fr))},
      'field':{'remanence_T':br,'sigma_T':sig_br,'fit_points':len(ss),'validation_points':len(hh),
               'heldout_mean_normalized_error_sq':reduced,'heldout_max_abs_zscore':maxnorm},
      'material':material,'input_sha256':source_hashes,
      'limitations':['weak induced magnetization','linear chi over fitted temperature interval','no trajectory fitting'],
      'data_origin':'USER_PROVIDED_INDEPENDENT_MEASUREMENTS_NOT_VERIFIED_BY_ASSISTANT'}
    f=emit(out/'CALIBRATION.json',data)
    emit(out/'CALIBRATION_RECEIPT.json',{'schema':'A083-CALIBRATION-RECEIPT-1','calibration_sha256':sha(f),'input_sha256':source_hashes,'status':'CALIBRATED_NOT_VALIDATED_AGAINST_TRAJECTORIES'})
    return data

def model_parameters(root,cal):
    base=json.loads((Path(root)/'configs/baseline.json').read_text());th=json.loads((Path(root)/'configs/photothermal.json').read_text())
    mat=cal['material']; g=base['graphite']
    for k in ('density_kg_m3','side_x_m','side_y_m','thickness_m'):g[k]=mat[k]['value']
    g['chi_parallel']=cal['chi']['parallel']['intercept'];g['chi_perpendicular']=cal['chi']['perpendicular']['intercept']
    base['magnet']['remanence_T']=cal['field']['remanence_T']
    heat=th['heat'];heat['ambient_K']=cal['ambient_K'];heat['c_p_J_kgK']=mat['heat_capacity_J_kgK']['value']
    heat['k_inplane_W_mK']=mat['conductivity_parallel_W_mK']['value'];heat['h_loss_W_m2K']=mat['h_loss_W_m2K']['value']
    th['susceptibility']['dchi_parallel_dT_per_K']=cal['chi']['parallel']['slope_K_inv']
    th['susceptibility']['dchi_perpendicular_dT_per_K']=cal['chi']['perpendicular']['slope_K_inv']
    th['mechanics']['damping_translation_N_s_m']=mat['damping_translation_N_s_m']['value']
    th['mechanics']['damping_rotation_N_m_s_rad']=mat['damping_rotation_N_m_s_rad']['value']
    th['laser']['absorptance']=cal['optical']['absorptance']
    th['laser']['spot_1e2_radius_m']=mat['laser_spot_radius_m']['value']
    return base,th

def _trial_predictions(root,cal,design):
    base,thermal=model_parameters(root,cal); mag,g=config_objects(base)
    mech=linearized_mechanics(mag,g,thermal); z_eq=float(mech['equilibrium_m']) if 'equilibrium_m' in mech else None
    result={}
    cache={}
    for d in design:
        kind=d['condition'];power=number(d,'laser_power_W')
        if kind in ('dark_sham','fan_sham') and power!=0:raise AdmissionError('Sham laser power must be zero')
        if kind=='laser' and power<=0:raise AdmissionError('Laser trial requires positive power')
        th=json.loads(json.dumps(thermal));ll=th['laser']
        ll['power_W']=power;ll['center_x_m']=number(d,'laser_x_m');ll['center_y_m']=number(d,'laser_y_m')
        ll['turn_on_s']=number(d,'on_s');ll['turn_off_s']=number(d,'off_s')
        if not 0<=ll['turn_on_s']<ll['turn_off_s']<=th['heat']['final_time_s']:
            raise AdmissionError('Laser window outside solver domain')
        key=(kind,power,ll['center_x_m'],ll['center_y_m'],ll['turn_on_s'],ll['turn_off_s'])
        if key not in cache:cache[key]=simulate_coupled(mag,g,th,mech)
        out=cache[key]
        if out.get('rotation_stability')=='STABLE' and False:pass
        if abs(out.get('energy_balance_relative',0))>1e-8:raise AdmissionError('Thermal energy failed')
        check=[]
        for row in out['checkpoints']:
            vals=list(row['displacement_m'])+list(row['rotation_rad'])
            if any(not np.isfinite(v) for v in vals):raise AdmissionError('Nonfinite trajectory')
            check.append({'time_s':float(row['time_s']),**dict(zip(KEYS,vals))})
        result[d['trial_id']]={'condition':kind,'points':check,'equilibrium_height_m':out['equilibrium_m'],
           'linearization_validity':'SHORT_TIME_ONLY_UNSTABLE_YAW'}
    return result

def predict(root,calibration_path,design_path,out):
    calibration_path=Path(calibration_path);design_path=Path(design_path)
    cal=json.loads(calibration_path.read_text('utf8'))
    if cal.get('schema')!='A083-INDEPENDENT-CALIBRATION-1':raise AdmissionError('No independently admitted calibration')
    design=rows(design_path,['trial_id','condition','laser_power_W','laser_x_m','laser_y_m','on_s','off_s','randomization_block'],9)
    ids=[r['trial_id'] for r in design]
    if len(set(ids))!=len(ids) or any(not x.strip() for x in ids):raise AdmissionError('Duplicate/empty trial ids')
    for k in ('laser','dark_sham','fan_sham'):
        if sum(d['condition']==k for d in design)<3:raise AdmissionError('Require >=3 independent replicates each: laser, dark_sham, fan_sham')
    samples=_trial_predictions(root,cal,design)
    out=Path(out);outfile=emit(out/'PREDICTIONS.json',{'schema':'A083-PREDICTION-1','evidence_class':'model_prediction',
       'model':'H0_MAXWELL_MATERIAL_ONLY','study_version':'v0.3.0',
       'calibration_sha256':sha(calibration_path),'trial_design_sha256':sha(design_path),
       'source_sha256':sha(Path(root)/'experiment/experimental_validation.py'),
       'specimen_id':cal['specimen_id'],'calibration_family_id':cal['calibration_family_id'],
       'units':{'translation':'m','angle':'rad','time':'s'},'predictions':samples,
       'physics_limits':['linearly unstable yaw','plate-fixed laser spot','uncalibrated airflow dynamics excluded']})
    return emit(out/'PREDICTION_COMMITMENT.json',{'schema':'A083-PREDICTION-COMMITMENT-1',
      'prediction_sha256':sha(outfile),'calibration_sha256':sha(calibration_path),
      'trial_design_sha256':sha(design_path),'protocol_sha256':sha(Path(root)/'science_contract.json'),
      'source_sha256':sha(Path(root)/'experiment/experimental_validation.py'),
      'created_utc':datetime.now(timezone.utc).isoformat(),'status':'LOCAL_COMMITMENT_REQUIRES_INDEPENDENT_TIMESTAMP_WITNESS',
      'forbidden_inputs':['heldout_trajectories.csv','unblinding_key.json']})

def score(root,calibration_path,design_path,prediction_path,commit_path,heldout_path,study_manifest_path,out):
    prediction_path=Path(prediction_path);commit_path=Path(commit_path)
    comm=json.loads(commit_path.read_text('utf8'));pred=json.loads(prediction_path.read_text('utf8'))
    if comm.get('prediction_sha256')!=sha(prediction_path):raise AdmissionError('Prediction commitment mismatch')
    if comm.get('trial_design_sha256')!=sha(design_path) or comm.get('calibration_sha256')!=sha(calibration_path):raise AdmissionError('Input commitment mismatch')
    if comm.get('protocol_sha256')!=sha(Path(root)/'science_contract.json'):raise AdmissionError('Frozen protocol changed')
    study=json.loads(Path(study_manifest_path).read_text('utf8')); cal=json.loads(Path(calibration_path).read_text('utf8'))
    if study.get('evidence_class')!='independent_experiment' or study.get('calibration_family_id')!=cal['calibration_family_id'] or study.get('trajectory_family_id') in ('',None,cal['calibration_family_id']):raise AdmissionError('Missing independently separated calibration/trajectory provenance families')
    if study.get('specimen_id')!=cal['specimen_id']:raise AdmissionError('Specimen identity differs')
    if study.get('blind_before_scoring') is not True or study.get('randomized') is not True:
        raise AdmissionError('No blinded, randomized study certification')
    if study.get('independent_timestamp_witness_verified') is not True:
        raise AdmissionError('Independent timestamped prediction witness not verified (not enough for blind validation)')
    obs=rows(heldout_path,['trial_id','time_s',*KEYS,*SIGMAS,'air_speed_m_s'],36)
    lookup={}
    for r in obs:
        trial=r['trial_id'];t=number(r,'time_s',True)
        if (trial,t) in lookup:raise AdmissionError('Duplicate trajectory observation')
        lookup[(trial,round(t,9))]=r
    P=pred['predictions']; q=0.; n=0;condition_res={'laser':[],'dark_sham':[],'fan_sham':[]}
    floors=study.get('independent_model_sigma_floor',{})
    rho=study.get('camera_AR1_correlation',None)
    if not isinstance(rho,(float,int)) or not 0<=rho<.95:
        raise AdmissionError('Missing independent camera AR1 covariance estimate')
    for k in KEYS:
        if k not in floors or number(floors,k,True)<=0:raise AdmissionError('Missing independently determined model uncertainty floor for '+k)
    if not isinstance(study.get('calibration_uncertainty_propagated'),bool) or not study['calibration_uncertainty_propagated']:
        raise AdmissionError('Calibration uncertainty propagation not independently validated; G3 remains unresolved')
    for trial,data in P.items():
        pts=data['points'];timestamps=[round(x['time_s'],9) for x in pts]
        conditions=data['condition'];condition_res[conditions].append(trial)
        for k in KEYS:
            residual=[];stdev=[]
            for pt in pts:
                row=lookup.get((trial,round(pt['time_s'],9)))
                if row is None:raise AdmissionError('Missing held-out measurement for '+trial+' @ '+str(pt['time_s']))
                r=number(row,k)-float(pt[k]);sigma=math.hypot(number(row,'sigma_'+k,True),float(floors[k]))
                residual.append(r);stdev.append(sigma)
                if conditions in ('laser','dark_sham') and number(row,'air_speed_m_s')>number(study,'max_admitted_air_speed_m_s',True):
                    raise AdmissionError('Airflow contamination of primary trial')
            residual=np.asarray(residual);ss=np.asarray(stdev)
            corr=rho**np.abs(np.subtract.outer(np.arange(len(pts)),np.arange(len(pts))))
            cov=np.outer(ss,ss)*corr
            q+=float(residual@np.linalg.solve(cov,residual));n+=len(pts)
    if set(trial for trial,_ in lookup)!=set(P):raise AdmissionError('Unexpected held-out trial')
    critical=float(chi2_dist.ppf(.99,n));full_pass=q<=critical
    # Fan control is a confound diagnostic: any excess beyond independently defined threshold blocks physical claims.
    fan_displ=max(abs(number(lookup[(trial,round(pt['time_s'],9))],k)) for trial in condition_res['fan_sham'] for pt in P[trial]['points'] for k in ('x_m','y_m'))
    fan_threshold=number(study,'max_fan_sham_displacement_m',True)
    confounded=bool(fan_displ>fan_threshold)
    decision='CONFOUNDED' if confounded else ('H0_NOT_REJECTED' if full_pass else 'H0_REJECTED')
    artifact={'schema':'A083-HELDOUT-SCORING-1','evidence_class':'independent_experiment_self_attested',
      'decision':decision,'chi_square':q,'chi_square_99pct_cutoff':critical,'dof':n,
      'max_fan_sham_displacement_m':fan_displ,'fan_control_limit_m':fan_threshold,
      'calibration_family_id':cal['calibration_family_id'],'trajectory_family_id':study['trajectory_family_id'],
      'heldout_sha256':sha(heldout_path),'witness_declared_verified':True,
      'limits':['H0 only: no SST force law','self-attested instrument provenance','model-floor uncertainty must include calibration propagation'],
      'framework_G3_recommendation':'UNRESOLVED_PENDING_INDEPENDENT_EVIDENCE_AUDIT'}
    return emit(Path(out)/'HELDOUT_SCORE.json',artifact)

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('calibrate');a.add_argument('--data',required=True);a.add_argument('--out',required=True)
    a=sub.add_parser('predict');a.add_argument('--calibration',required=True);a.add_argument('--design',required=True);a.add_argument('--out',required=True)
    a=sub.add_parser('score');a.add_argument('--calibration',required=True);a.add_argument('--design',required=True);a.add_argument('--predictions',required=True);a.add_argument('--commitment',required=True);a.add_argument('--heldout',required=True);a.add_argument('--study-manifest',required=True);a.add_argument('--out',required=True)
    args=ap.parse_args(argv)
    try:
        if args.cmd=='calibrate':p=calibrate(ROOT,args.data,args.out)
        elif args.cmd=='predict':p=predict(ROOT,args.calibration,args.design,args.out)
        else:p=score(ROOT,args.calibration,args.design,args.predictions,args.commitment,args.heldout,args.study_manifest,args.out)
        print(json.dumps({'command':args.cmd,'status':'OUTPUT_WRITTEN','path':str(p) if isinstance(p,Path) else str(Path(args.out))}))
        return 0
    except (AdmissionError,ValueError,FileNotFoundError,RuntimeError) as e:
        print(json.dumps({'command':args.cmd,'status':'BLOCKED','reason':str(e)}),file=sys.stderr)
        return 3

if __name__=='__main__':raise SystemExit(main())
