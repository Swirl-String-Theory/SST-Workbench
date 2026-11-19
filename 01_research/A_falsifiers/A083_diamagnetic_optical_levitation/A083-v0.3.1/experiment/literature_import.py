"""A083 v0.3.1 external-literature audit, not physical G3 admission.

Preserves original A083-v0.3.0 calibration rules; never mixes specimen families.
This module runs offline for bundled excerpt and optionally registers external raw files.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, re, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / 'experimental' / 'literature'

class LiteratureError(ValueError):
    pass

def digest(path:Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_registry(path=None):
    data=json.loads(Path(path or LIT/'sources.json').read_text(encoding='utf-8'))
    if data['schema']!='A083-EXTERNAL-LITERATURE-SOURCES-1' or data['version']!='v0.3.1':
        raise LiteratureError('Wrong literature source registry/version')
    src=data['sources']; ids=[s['source_id'] for s in src]
    if len(src)!=5 or len(set(ids))!=5 or len({s['independence_family'] for s in src})!=5:
        raise LiteratureError('Five separate sources/families required')
    for s in src:
        if not s.get('url','').startswith('https://') or s.get('target_G3_qualified') is not False:
            raise LiteratureError('Missing source URL or non-fail-closed G3 status: '+s['source_id'])
    return data

def horta_diagnostic(path):
    """Unweighted local fit to seven published rows, NOT an uncertainty-qualified calibration."""
    path=Path(path)
    with path.open(newline='',encoding='utf-8-sig') as f:
        r=list(csv.DictReader(f))
    if len(r)!=7:raise LiteratureError('Only the seven audited excerpt rows are admitted by this bundled source.')
    T=np.array([float(x['temperature_K']) for x in r])
    H=np.array([float(x['H_Oe']) for x in r]); M=np.array([float(x['M_emu_cm3']) for x in r]); tab=np.array([float(x['chi_volume_cgs_as_tabulated']) for x in r]); SI=np.array([float(x['chi_volume_SI_inferred_4pi']) for x in r])
    if not np.all(H==1000):raise LiteratureError('Unexpected H field in literature excerpt')
    if np.max(np.abs(M/H-tab))>5e-10 or np.max(np.abs(4*math.pi*tab-SI))>7e-10:
        raise LiteratureError('CGS/volume susceptibility transcription or 4pi conversion mismatch')
    if np.ptp(T)<6: raise LiteratureError('Excerpt temperature range too narrow')
    # This is a descriptive linear slope, not an estimate of calibrated standard uncertainty.
    slope,intercept=np.polyfit(T-293.15,SI,1)
    residual=SI-(intercept+slope*(T-293.15))
    return {'source_id':'HORTA_REIS_2016_SQUID','evidence_class':'published_partial_transcription',
            'source_file_sha256':digest(path),'n_printed_rows':len(r),'reported_full_thesis_rows':490,
            'temperature_min_K':float(min(T)),'temperature_max_K':float(max(T)),
            'reference_temperature_K':293.15,'chi_SI_inferred_at_293_15K':float(intercept),
            'dchi_SI_dT_per_K_inferred_local':float(slope),
            'rms_fit_residual_unweighted':float(np.sqrt(np.mean(residual**2))),
            'chi_orientation':'UNKNOWN; tensor not identifiable',
            'sigma_chi_SI':'NOT_REPORTED; residual is not a measurement standard error',
            'conversion_rule':'4*pi inferred from original emu/cm3/Oe column labels; conversion needs metrology confirmation',
            'fit_status':'DESCRIPTIVE_ONLY_NOT_QUALIFIED_CHI_TENSOR',
            'measured_sample_density_kg_m3_as_reported':3004.18,
            'density_note':'Publication sample density differs from ordinary nominal pyrolytic graphite; audit original sample.'}

def cronin_model(reg):
    paper=next(s for s in reg['sources'] if s['source_id']=='CRONIN_BOWTELL_2018')
    p=paper['model_example']; iso=p['chi_I_SI']; a=p['chi_A_SI']
    if abs(p['chi_parallel_SI_derived']-(iso-a/2))>1e-15 or abs(p['chi_perpendicular_SI_derived']-(iso+a))>1e-15:
        raise LiteratureError('Anisotropic tensor algebra does not match source notation')
    return {'source_id':paper['source_id'],'status':'PUBLISHED_SIMULATION_VALUES_NOT_CALIBRATED_CHI_T',
            'chi_I_SI':iso,'chi_A_SI':a,'chi_parallel_SI_derived':iso-a/2,'chi_perpendicular_SI_derived':iso+a,
            'source_specimen_id':paper['specimen_id'],'uncertainties':None,
            'note':'Not a chi(T) series; PGS/polymer form differs from A083 graphite plate.'}

def dryad_lvm(path):
    """Read standalone Dryad .lvm (7 numeric tab-separated columns after metadata); no k fit."""
    path=Path(path); counts=0; first=None; last=None; Tmin=[math.inf]*6;Tmax=[-math.inf]*6
    with path.open(encoding='utf-8-sig',errors='replace') as f:
        for line in f:
            cols=line.rstrip('\n').split('\t')
            if len(cols)<7:continue
            try: nums=[float(x.strip().replace(',','.')) for x in cols[:7]]
            except ValueError:continue
            if not all(math.isfinite(x) for x in nums): continue
            if counts and nums[0]<=last:raise LiteratureError('Non-increasing time in thermocouple series')
            if first is None:first=nums[0]
            last=nums[0];counts+=1
            for j,v in enumerate(nums[1:]):Tmin[j]=min(Tmin[j],v);Tmax[j]=max(Tmax[j],v)
    if counts<2:raise LiteratureError('No valid 7-column thermocouple readings found')
    return {'source_id':'DRYAD_JOSHI_2025','evidence_class':'external_raw_thermocouple_file',
            'raw_file_sha256':digest(path),'rows':counts,'time_start_s':first,'time_end_s':last,
            'temperature_min_C':Tmin,'temperature_max_C':Tmax,
            'material_transport_direction':'THROUGH_PLANE','conductivity_parallel_W_mK':'NOT_DERIVABLE_FROM_FILE_ALONE',
            'method':'Six T-type thermocouples, 1000 Hz nominal; thickness/heat flux/contact geometry required for k.'}

def extract_horta_pdf(path):
    """Parse printed four-column SQUID table from user-downloaded thesis.

    pypdf is text-only: no guessed missing values, no OCR; every line must be audited
    before a full transcription is considered qualified.
    """
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise LiteratureError('Install pypdf from requirements.txt to inspect original thesis PDF') from e
    path=Path(path)
    if path.read_bytes()[:4]!=b'%PDF':raise LiteratureError('Expected original PDF bytes')
    reader=PdfReader(str(path)); found=[]
    import re
    pat=re.compile(r'^\s*(1000(?:[.,]0+)?)\s+([0-9]+[.,][0-9]+)\s+(-?[0-9.,]+[Ee][+-]?[0-9]+)\s+(-?[0-9.,]+[Ee][+-]?[0-9]+)\s*$')
    for page in reader.pages:
        text=page.extract_text(extraction_mode='layout') or ''
        for line in text.splitlines():
            m=pat.match(line.strip())
            if m is None:continue
            try:h,temp,mag,chi=(float(x.replace(',','.')) for x in m.groups())
            except ValueError:continue
            if not (1<=temp<=310 and -1e-2<chi<0 and abs(mag/h-chi)<2e-7):continue
            found.append((h,temp,mag,chi))
    if len(found)<7:raise LiteratureError('PDF parser found fewer than 7 four-column SQUID rows; manual inspection required')
    seen=set(); rows=[]
    for h,t,m,c in found:
        key=(h,t,m,c)
        if key in seen: continue
        seen.add(key)
        rows.append(dict(H_Oe=h,temperature_K=t,M_emu_cm3=m,chi_volume_cgs_as_tabulated=c,
                         chi_volume_SI_inferred_4pi=4*math.pi*c))
    return {'source_id':'HORTA_REIS_2016_SQUID','pdf_sha256':digest(path),
            'parsed_rows':len(rows),'claimed_publication_rows':490,
            'status':'PARSER_EXTRACTION_REQUIRES_MANUAL_ROW_BY_ROW_AUDIT_NOT_G3',
            'data':rows}

def _receipt_out(base, name, content):
    base=Path(base); base.mkdir(parents=True,exist_ok=True)
    p=base/name
    if p.exists():raise LiteratureError('Existing immutable receipt: '+str(p))
    p.write_text(json.dumps(content,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    return p

def unique_run(base):
    return Path(base)/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'-'+uuid.uuid4().hex[:8])

def audit(out):
    reg=read_registry(); diagnostic=horta_diagnostic(LIT/'data/horta_reis_2016_squid_7rows.csv'); tensor=cronin_model(reg)
    cw=json.loads((LIT/'metrology_crosswalk.json').read_text())
    if cw['admission_to_original_calibrate']!='BLOCKED':raise LiteratureError('Literature must not qualify standard calibrate')
    result={'schema':'A083-LITERATURE-AUDIT-1','instance_version':'v0.3.1','run_at_utc':datetime.now(timezone.utc).isoformat(),
            'source_catalog_sha256':digest(LIT/'sources.json'),'crosswalk_sha256':digest(LIT/'metrology_crosswalk.json'),
            'source_count':len(reg['sources']), 'source_statuses':{s['source_id']:s['admissibility'] for s in reg['sources']},
            'horta_2016':diagnostic,'cronin_bowtell_2018':tensor,
            'yee_2021':{'status':'MODEL_STRESS_TEST_RAW_MEASUREMENTS_REQUEST_NEEDED','claim':'uniform-heat chi(T) contrast inadequate for observed optical force','quantified_effect_size':'NOT_IMPORTED'},
            'dryad_2025':{'status':'OPEN_RAW_DATA_AVAILABLE_253_MB_NOT_INCLUDED','direction':'through-plane'},
            'kobayashi_2012':{'status':'SUPPLEMENTAL_VIDEOS_REQUIRE_SPATIAL_TEMPORAL_CALIBRATION'},
            'original_calibrate':'BLOCKED_NO_SINGLE_SPECIMEN_FULL_CALIBRATION',
            'G3':'UNRESOLVED','G8':'NOT_EVALUABLE',
            'not_proven':['anisotropic chi(T) for exact sample','optical power balance for same sample','match 2x2 magnet 3D field map','laser trajectories','SST material force law'],
            'integrity_only':'Externally published excerpts are diagnostic, not independent experiment validation of A083.'}
    out=unique_run(out);f=_receipt_out(out,'LITERATURE_PRIORS.json',result)
    _receipt_out(out,'LITERATURE_RECEIPT.json',{'schema':'A083-LITERATURE-RECEIPT-1','input_source_catalog_sha256':result['source_catalog_sha256'],'literature_priors_sha256':digest(f),'g3':'UNRESOLVED'})
    return f

def ingest(source_id,path,out):
    reg=read_registry();s=next((s for s in reg['sources'] if s['source_id']==source_id),None)
    if s is None:raise LiteratureError('Unknown literature source '+source_id)
    f=Path(path)
    if not f.is_file():raise LiteratureError('Raw source file missing '+str(f))
    size=f.stat().st_size
    if size<=0:raise LiteratureError('Zero-length external file')
    summary=dryad_lvm(f) if source_id=='DRYAD_JOSHI_2025' and f.suffix.lower()=='.lvm' else (extract_horta_pdf(f) if source_id=='HORTA_REIS_2016_SQUID' and f.suffix.lower()=='.pdf' else None)
    info={'schema':'A083-EXTERNAL-RAW-FILE-RECEIPT-1','source_id':source_id,'sha256':digest(f),
          'file_name':f.name,'size_bytes':size,'independence_family':s['independence_family'],
          'status':'REGISTERED_NO_G3_QUALIFICATION','parsed_summary':summary,
          'source_reference_url':s['url'],'registered_at_utc':datetime.now(timezone.utc).isoformat()}
    out=unique_run(out);return _receipt_out(out,'RAW_SOURCE_RECEIPT.json',info)

def fetch(source_id,out,allow_large=False):
    reg=read_registry();s=next((s for s in reg['sources'] if s['source_id']==source_id),None)
    if s is None:raise LiteratureError('Unknown literature source '+source_id)
    if source_id=='YEE_2021_APL_MATERIALS':raise LiteratureError('Yee 2021 raw data available only from author; a landing page is not data.')
    if source_id=='DRYAD_JOSHI_2025' and not allow_large:
        raise LiteratureError('Dryad dataset ~253 MB: require --allow-large and upstream access; not in-plane k.')
    u=s.get('download_url') if source_id=='DRYAD_JOSHI_2025' else s['url']
    suffix='.zip' if source_id=='DRYAD_JOSHI_2025' else ('.pdf' if source_id=='HORTA_REIS_2016_SQUID' else '.source')
    dest=unique_run(out);dest.mkdir(parents=True)
    f=dest/(source_id+suffix)
    maxbytes=(300 if allow_large else 30)*1024*1024
    req=Request(u,headers={'User-Agent':'A083-literature-provenance/0.3.1 (educational research)'})
    try:
        with urlopen(req,timeout=40) as res, f.open('wb') as w:
            n=0
            while True:
                chunk=res.read(1024*1024)
                if not chunk:break
                n+=len(chunk)
                if n>maxbytes:raise LiteratureError('Remote source exceeds download cap, not complete')
                w.write(chunk)
        if not f.stat().st_size:raise LiteratureError('No content downloaded')
        if suffix=='.pdf' and f.read_bytes()[:4]!=b'%PDF':raise LiteratureError('Downloaded source is not a PDF')
        if suffix=='.zip' and f.read_bytes()[:2]!=b'PK':raise LiteratureError('Downloaded source is not ZIP')
        r=ingest(source_id,f,dest/'receipt');return r
    except Exception:
        try:f.unlink()
        except OSError:pass
        raise

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    a=sub.add_parser('audit');a.add_argument('--out',required=True)
    a=sub.add_parser('ingest');a.add_argument('source_id');a.add_argument('file');a.add_argument('--out',required=True)
    a=sub.add_parser('fetch');a.add_argument('source_id');a.add_argument('--out',required=True);a.add_argument('--allow-large',action='store_true')
    args=parser.parse_args(argv)
    try:
        if args.command=='audit':r=audit(args.out)
        elif args.command=='ingest':r=ingest(args.source_id,args.file,args.out)
        else:r=fetch(args.source_id,args.out,args.allow_large)
        print(json.dumps({'command':args.command,'status':'LITERATURE_DIAGNOSTIC_ONLY','report':str(r),'G3':'UNRESOLVED','G8':'NOT_EVALUABLE'}))
        return 0
    except (LiteratureError,ValueError,OSError,RuntimeError) as e:
        print(json.dumps({'command':args.command,'status':'BLOCKED','reason':str(e),'G3':'UNRESOLVED'}),file=sys.stderr)
        return 3

if __name__=='__main__':raise SystemExit(main())
