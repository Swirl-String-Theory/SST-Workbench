"""Fail-closed reuse of independently executed A081-v0.2.2 solver evidence.

Reuse is not a new solver execution.  The previous archive must have a matching
SHA-256 sidecar, matching source pins, identical scenario and backend choices,
and internally verifiable trajectory/output manifests.  Never blindly reuse a
previous status string or a non-PASS backend.
"""
from __future__ import annotations
import hashlib
import json
import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath
import numpy as np
from .analysis import verify_provider_run, InvalidEvidence

PRIOR_SCHEMAS = {'SST-A081-V0.2.2-EVIDENCE-1', 'SST-A081-V0.2.3-EVIDENCE-1', 'SST-A081-V0.2.4-EVIDENCE-1'}


def digest_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for buf in iter(lambda:f.read(2**20),b''):
            h.update(buf)
    return h.hexdigest()


def read_verified_prior(archive):
    path=Path(archive).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError('RESUME_ARCHIVE_MISSING '+str(path))
    sidecar=path.with_name(path.name+'.sha256')
    if not sidecar.is_file():
        raise InvalidEvidence('RESUME_SIDECAR_REQUIRED '+str(sidecar))
    fields=sidecar.read_text(encoding='utf8').strip().split()
    if not fields or len(fields[0])!=64 or any(c not in '0123456789abcdefABCDEF' for c in fields[0]):
        raise InvalidEvidence('INVALID_RESUME_SIDECAR')
    actual=digest_file(path)
    if actual.lower()!=fields[0].lower():
        raise InvalidEvidence('RESUME_ARCHIVE_HASH_MISMATCH')
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise InvalidEvidence('BAD_RESUME_ARCHIVE_CRC')
        roots=[n for n in z.namelist() if n.endswith('/result_ledger.json') and n.count('/')==1]
        if len(roots)!=1:
            raise InvalidEvidence('RESUME_LEDGER_COUNT_'+str(len(roots)))
        old_id=roots[0].split('/')[0]
        old=json.loads(z.read(roots[0]))
    if old.get('run_id')!=old_id or old.get('schema') not in PRIOR_SCHEMAS:
        raise InvalidEvidence('RESUME_RUN_SCHEMA_MISMATCH')
    return path, actual, old_id, old


def _same_sources(old, current):
    for family in ('generator','a075'):
        if old.get(family)!=current.get(family):
            return False
    a,b=old.get('framework') or {},current.get('framework') or {}
    if (a.get('version'),a.get('verified_files'),a.get('package_manifest_sha256')) != \
       (b.get('version'),b.get('verified_files'),b.get('package_manifest_sha256')):
        return False
    aa,bb=old.get('ruban_seed') or {},current.get('ruban_seed') or {}
    return aa.get('sha256')==bb.get('sha256') and aa.get('points')==bb.get('points')


def validate_prior_contract(old, sources, suite, gpu, scenarios):
    if old.get('suite')!=suite or old.get('gpu_requested')!=gpu:
        raise InvalidEvidence('RESUME_SUITE_OR_GPU_MISMATCH')
    if not _same_sources(old.get('source') or {}, sources):
        raise InvalidEvidence('RESUME_PINNED_SOURCE_MISMATCH')
    expected={s.id:s.to_dict() for s in scenarios}
    requested={x['id']:x for x in old.get('scenarios_requested',[])}
    if not set(expected).issubset(requested):
        raise InvalidEvidence('RESUME_MISSING_REQUESTED_SCENARIOS')
    for ident, config in expected.items():
        if requested[ident]!=config:
            raise InvalidEvidence('RESUME_SCENARIO_CONFIG_MISMATCH '+ident)
    for ident,rec in old.get('scenarios',{}).items():
        if ident in expected and rec.get('scenario')!=expected[ident]:
            raise InvalidEvidence('RESUME_EXECUTED_CONFIG_MISMATCH '+ident)


def _safe_extract(z, prefix, destination):
    """Extract ONLY the specified backend subtree into its new location."""
    selected=[info for info in z.infolist() if info.filename.startswith(prefix)]
    if not selected:raise InvalidEvidence('RESUME_BACKEND_FILES_MISSING '+prefix)
    if len(selected)>20000 or sum(info.file_size for info in selected)>30*(2**30):
        raise InvalidEvidence('RESUME_EXTRACTION_LIMIT_EXCEEDED')
    dest=Path(destination)
    for info in selected:
        rel=info.filename[len(prefix):]
        if not rel:continue
        pos=PurePosixPath(rel)
        if pos.is_absolute() or any(v in ('..','.') for v in pos.parts) or '\\' in rel or ':' in rel:
            raise InvalidEvidence('UNSAFE_RESUME_ZIP_PATH '+rel)
        unix_mode=(info.external_attr>>16)
        if stat.S_ISLNK(unix_mode):raise InvalidEvidence('RESUME_SYMLINK_REJECTED')
        target=dest.joinpath(*pos.parts)
        if info.is_dir():target.mkdir(parents=True,exist_ok=True);continue
        target.parent.mkdir(parents=True,exist_ok=True)
        with z.open(info) as src,target.open('xb') as dst:
            shutil.copyfileobj(src,dst,2**20)


def _scenario_manifest_matches(manifest,sc,backend,sources):
    grid=manifest.get('grid',manifest.get('n'))
    if grid!=sc.grid:return False
    dims=[('t_final',sc.final_time),('dt',sc.dt)]
    for key,val in dims:
        if not np.isclose(manifest.get(key,float('nan')),val,atol=1e-12,rtol=0):return False
    if backend=='backend_py':
        if manifest.get('seed')!=sc.seed or manifest.get('box_override')!=sc.box_length:return False
        observed=manifest.get('source_sha256')
    else:
        if (manifest.get('random_seed')!=sc.seed or manifest.get('box_length')!=sc.box_length
            or manifest.get('n_tracers')!=sc.markers):return False
        observed=manifest.get('source_hashes')
        if manifest.get('framework_runtime_version')!='1.1.2':return False
    return observed==sources['a075']


def reuse_from_archive(path,actual_sha,old_id,old,sources,suite,gpu,scenarios,root):
    """Return {(scenario,backend): verified trajectory evidence}.

    Every reusable artifact is verified BEFORE launching any new expensive
    solver.  A malformed PASS claim blocks the entire resume transaction.
    """
    validate_prior_contract(old,sources,suite,gpu,scenarios)
    reused={}
    with zipfile.ZipFile(path) as z:
        for sc in scenarios:
            previous=(old.get('scenarios') or {}).get(sc.id,{})
            for backend in ('backend_py','backend_gpu'):
                rec=previous.get(backend) or {}
                if rec.get('status')!='PASS':continue
                if rec.get('execution') not in ('ACTUAL_EULER_SOLVE','REUSED_VERIFIED_PREVIOUS_SOLVE'):
                    raise InvalidEvidence('RESUME_NOT_AN_ACTUAL_PRIOR_SOLVE '+sc.id+'_'+backend)
                folder=Path(root)/sc.id/backend
                folder.mkdir(parents=True,exist_ok=False)
                prefix=f'{old_id}/{sc.id}/{backend}/'
                _safe_extract(z,prefix,folder)
                manifests=list(folder.rglob('RUN_MANIFEST.json'))
                if len(manifests)!=1:
                    raise InvalidEvidence('RESUME_EXPECTED_ONE_RUN_MANIFEST '+sc.id+'_'+backend)
                path_run=manifests[0].parent
                mode='py' if backend=='backend_py' else gpu
                trace=verify_provider_run(path_run,mode)
                if not _scenario_manifest_matches(trace['manifest'],sc,backend,sources):
                    raise InvalidEvidence('RESUME_PROVIDER_SCENARIO_MISMATCH '+sc.id+'_'+backend)
                expected=sc.to_dict()
                if (len(trace['t'])!=expected['samples'] or trace['x'].shape[1]!=sc.markers
                    or not np.isclose(trace['t'][-1],sc.final_time,atol=1e-9,rtol=0)):
                    raise InvalidEvidence('RESUME_TRAJECTORY_DIMENSIONS_MISMATCH '+sc.id+'_'+backend)
                digest=rec.get('diagnostics',{}).get('raw_trajectory_sha256')
                if digest!=trace['sha256']:
                    raise InvalidEvidence('RESUME_LEDGER_TRAJECTORY_SHA_MISMATCH '+sc.id+'_'+backend)
                reused[(sc.id,backend)]={'trace':trace,'path':path_run,
                    'origin':{'prior_version':old.get('version'),'prior_run_id':old_id,
                              'prior_status':old.get('status'),'prior_archive_sha256':actual_sha,
                              'prior_archive':str(path),'prior_backend':backend,
                              'prior_trajectory_sha256':trace['sha256']}}
    return reused
