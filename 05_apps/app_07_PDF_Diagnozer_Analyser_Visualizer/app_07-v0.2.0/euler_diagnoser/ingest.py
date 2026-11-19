"""Read only small JSON metadata from runs, even inside multi-GB ZIP archives."""
from __future__ import annotations
import csv, hashlib, io, json, math, zipfile
from dataclasses import dataclass, field
from pathlib import Path
from collections import Counter, defaultdict
from typing import Any

JSON_ALLOWED={'config.json','provenance.json','diagnostics.json','result_ledger.json'}
MAX_JSON_MEMBER=24_000_000

def asnum(x):
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except (TypeError,ValueError):return None

def config_quantize(v):
    '''Match cross-backend FP32/FP64 config serialization within a fixed absolute 5e-8-scale tolerance.'''
    x=asnum(v)
    return round(x,7) if x is not None else None

def read_small_json(raw:bytes):
    if len(raw)>MAX_JSON_MEMBER:raise ValueError('JSON_MEMBER_TOO_LARGE')
    obj=json.loads(raw)
    return obj

@dataclass
class Run:
    name:str
    source:str
    config:dict=field(default_factory=dict)
    ledger:dict=field(default_factory=dict)
    provenance:dict=field(default_factory=dict)
    diagnostics:list=field(default_factory=list)
    diagnostics_total:int=0
    metadata_only:bool=False
    fingerprint:str=''
    raw_snapshots:int=0
    def __post_init__(self):
        if not self.diagnostics_total:self.diagnostics_total=len(self.diagnostics)
        if not self.fingerprint:
            obj={'c':self.config,'l':self.ledger,'d':self.diagnostics}
            self.fingerprint=hashlib.sha256(json.dumps(obj,sort_keys=True,default=str).encode()).hexdigest()
    @property
    def n(self):
        try:return int(self.config.get('grid') or self.config.get('n'))
        except (TypeError,ValueError):return None
    @property
    def backend(self):return str(self.ledger.get('backend_actual') or self.config.get('backend') or self.provenance.get('backend') or 'unknown')
    @property
    def status(self):return str(self.ledger.get('run_status') or self.ledger.get('scientific_status') or 'UNKNOWN')
    @property
    def box(self):return asnum(self.config.get('box'))
    @property
    def sigma(self):return asnum(self.config.get('sigma'))
    @property
    def dt(self):return asnum(self.config.get('dt_cap'))
    @property
    def final(self):return asnum(self.config.get('final_time'))
    @property
    def actual(self):
        v=asnum(self.ledger.get('actual_time'))
        return v if v is not None else (asnum(self.diagnostics[-1].get('time')) if self.diagnostics else None)
    @property
    def completed(self):return self.status=='COMPLETED_EXPLORATORY' and (self.final is None or self.actual is not None and self.actual>=self.final-1e-10)
    @property
    def projection(self):
        p=asnum(self.ledger.get('initial_projection_relative_change'))
        if p is None and self.diagnostics:p=asnum(self.diagnostics[0].get('initial_solenoidal_reconstruction_change'))
        return 100*p if p is not None else None
    @property
    def gap(self):
        if not self.diagnostics:return None
        x=asnum(self.diagnostics[0].get('energy_omega_dot_A'));y=asnum(self.diagnostics[0].get('energy_u2_inside_box'))
        return 100*abs(x-y)/max(abs(y),1e-30) if x is not None and y is not None else None
    @property
    def resolution(self):
        return self.sigma*self.n/self.box if self.sigma is not None and self.box and self.n else None
    @property
    def physical_key(self):
        return (self.config.get('preset'),config_quantize(self.box),config_quantize(self.sigma),config_quantize(self.config.get('circulation')),
                config_quantize(self.config.get('density')),config_quantize(self.dt),config_quantize(self.final),
                json.dumps(self.provenance.get('geometry_sha256',{}),sort_keys=True))
    def compact_row(self):return {'run':self.name,'source':self.source,'backend':self.backend,'N':self.n,
       'L':self.box,'sigma':self.sigma,'dt':self.dt,'t_requested':self.final,'t_actual':self.actual,
       'status':self.status,'projection_pct':self.projection,'energy_gap_pct':self.gap,
       'fingerprint':self.fingerprint,'raw_snapshots':self.raw_snapshots,'metadata_only':self.metadata_only}

def _from_metadata(obj,source):
    rows=obj.get('runs',[]) if isinstance(obj,dict) else []
    out=[]
    for item in rows:
        if not isinstance(item,dict):continue
        out.append(Run(str(item.get('name','unnamed')),str(item.get('source',source)),
            item.get('config') or {},item.get('ledger') or {},item.get('provenance') or {},
            item.get('diagnostics_sampled') or [],int(item.get('diagnostics_total') or 0),True,
            str(item.get('fingerprint_sha256') or '')))
    return out

def _parse_members(members,loader,source):
    groups=defaultdict(dict)
    for name in members:
        b=Path(name).name
        parent=name.rsplit('/',1)[0] if '/' in name else '.'
        if b in JSON_ALLOWED:groups[parent][b]=name
        elif b.startswith('field_step_') and b.endswith('.npz'):groups[parent]['__count__']=groups[parent].get('__count__',0)+1
    out=[]
    for parent,found in sorted(groups.items()):
        def get(key,default):
            if key not in found:return default
            raw=loader(found[key]);return read_small_json(raw) if len(raw)<=MAX_JSON_MEMBER else default
        ledger=get('result_ledger.json',{})
        if 'result_ledger.json' not in found:ledger={'run_status':'UNKNOWN_NO_RESULT_LEDGER','scientific_status':'UNASSESSED'}
        config=get('config.json',{});prov=get('provenance.json',{});diag=get('diagnostics.json',[])
        if not isinstance(ledger,dict):ledger={}
        if not isinstance(config,dict):config={}
        if not isinstance(prov,dict):prov={}
        if not isinstance(diag,list):diag=[]
        out.append(Run(Path(parent).name if parent!='.' else Path(source).stem,source,config,ledger,prov,diag,raw_snapshots=found.get('__count__',0)))
    return out

def read_path(path):
    p=Path(path).expanduser()
    if not p.exists():return [],f'MISSING_SOURCE: {p}'
    if p.is_dir():
        # Direct run folders are supported; disallow extracting/loading NPZ fields.
        paths={f.relative_to(p).as_posix():f for f in p.rglob('*') if f.is_file() and (f.name in JSON_ALLOWED or f.name.startswith('field_step_') and f.suffix=='.npz')}
        return _parse_members(paths,lambda key:paths[key].read_bytes(),str(p)),None
    if p.suffix.lower()=='.zip':
        try:
            with zipfile.ZipFile(p,'r') as z:
                bad=z.testzip() if p.stat().st_size<25_000_000 else None # huge archives: no full field streaming during metadata audit
                if bad:return [],f'BAD_ZIP_MEMBER: {bad}'
                if 'all_runs_metadata.json' in z.namelist():
                    inf=z.getinfo('all_runs_metadata.json')
                    if inf.file_size>MAX_JSON_MEMBER:return [],'METADATA_TOO_LARGE'
                    return _from_metadata(read_small_json(z.read(inf)),str(p)),None
                names={x.filename:x for x in z.infolist() if Path(x.filename).name in JSON_ALLOWED or Path(x.filename).name.startswith('field_step_') and x.filename.endswith('.npz')}
                def loader(k):
                    info=names[k]
                    if info.file_size>MAX_JSON_MEMBER:raise ValueError('JSON_MEMBER_TOO_LARGE '+k)
                    return z.read(k)
                return _parse_members(names,loader,str(p)),None
        except (zipfile.BadZipFile,zipfile.LargeZipFile,OSError,ValueError,json.JSONDecodeError) as exc:
            return [],f'CORRUPT_OR_INCOMPATIBLE_SOURCE: {p}: {exc}'
    return [],f'UNSUPPORTED_FORMAT: {p}'

def gather(sources):
    allruns=[];problems=[];origins=defaultdict(list)
    for src in sources:
        rr,err=read_path(src)
        if err:problems.append(err)
        for r in rr:
            k=(r.name,r.fingerprint)
            if k in origins:
                incumbent=allruns[origins[k][0][0]]
                prefer_new=(incumbent.metadata_only and not r.metadata_only) or (incumbent.metadata_only==r.metadata_only and r.diagnostics_total>incumbent.diagnostics_total)
                if not prefer_new:
                    origins[k].append((origins[k][0][0],str(src)))
                    continue
            if k in origins:
                idx=origins[k][0][0];allruns[idx]=r;origins[k].append((idx,str(src)))
            else:
                i=len(allruns);allruns.append(r);origins[k].append((i,str(src)))
    allruns.sort(key=lambda x:(x.name,x.source))
    return allruns,problems

def cohorts(runs):
    groups=defaultdict(list)
    for r in runs:
        if r.completed and r.n:
            groups[(r.physical_key,r.backend)].append(r)
    out=[]
    for (key,backend),group in groups.items():
        if len({x.n for x in group})<2:continue
        byn={}
        for r in sorted(group,key=lambda x:(x.metadata_only,x.name),reverse=True):byn[r.n]=r
        g=sorted(byn.values(),key=lambda x:x.n)
        if len(g)>1:out.append((backend,g))
    return sorted(out,key=lambda x:(-len(x[1]),x[0],x[1][0].n or 0))

def overview(runs):
    good=[r for r in runs if r.completed];counter=Counter(r.status for r in runs)
    backends=Counter(r.backend for r in runs)
    duplicates=len(runs)-len({r.fingerprint for r in runs})
    vals=[r for r in good if r.projection is not None]
    gaps=[r.gap for r in good if r.gap is not None]
    return {'runs':len(runs),'completed':len(good),'statuses':dict(counter),'backends':dict(backends),
            'duplicates':duplicates,'best_projection':min(vals,key=lambda r:r.projection) if vals else None,
            'max_energy_gap':max(gaps) if gaps else None,'cohorts':cohorts(runs)}

def read_field_csvs(paths):
    pairs=[];parity=[];errors=[]
    for p in paths:
        try:
            with open(p,encoding='utf-8-sig',newline='') as f:
                rows=list(csv.DictReader(f))
            if rows and all(k in rows[0] for k in ('coarse','fine','omega','velocity')):
                for r in rows:
                    try:pairs.append({'source':str(p),'t':float(r['t']),'coarse':int(r['coarse']),'fine':int(r['fine']),
                       'omega':float(r['omega']),'velocity':float(r['velocity'])})
                    except (ValueError,TypeError):continue
            elif rows and 'omega_relative_L2' in rows[0]:
                for r in rows:
                    try:parity.append({'source':str(p),'box':float(r.get('box') or 0),'t':float(r.get('time_cpu') or 0),
                        'omega':float(r['omega_relative_L2']),'velocity':float(r['velocity_relative_L2'])})
                    except (ValueError,TypeError):continue
            else:errors.append('UNKNOWN_FIELD_CSV_SCHEMA: '+str(p))
        except (OSError,UnicodeDecodeError) as exc:errors.append(f'FIELD_CSV_UNREADABLE: {p}: {exc}')
    return pairs,parity,errors
