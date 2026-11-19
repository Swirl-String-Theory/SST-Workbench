"""A081-v0.2.2 final artifact locations and short-path solver staging.

Output archive: <A081_OUTPUT_BASE>/A081-v0.2.2-<UTC_RUN_ID>.zip
Short-lived numerical workspace: <A081_WORK_BASE>/<UTC_RUN_ID>/
Relative output-base paths are resolved against the A081 version directory,
never against the caller's current working directory.
"""
from __future__ import annotations
import os, tempfile, datetime
from pathlib import Path

ARCHIVE_PREFIX = 'A081-v0.2.2'
DEFAULT_OUTPUT_BASE = '../A081-v0.2.2_outputs'


def output_base(project_root, specified=None):
    raw = specified if specified is not None else os.environ.get('A081_OUTPUT_BASE', DEFAULT_OUTPUT_BASE)
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(project_root) / path
    return path.resolve()


def work_base(specified=None):
    raw = specified if specified is not None else os.environ.get('A081_WORK_BASE')
    return (Path(raw).expanduser() if raw else Path(tempfile.gettempdir())/'a081w').resolve()


def new_run_paths(project_root, *, output=None, work=None, stamp=None):
    stamp = stamp or datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    if not stamp.isascii() or any(ch not in '0123456789TZ' for ch in stamp):
        raise ValueError('INVALID_RUN_ID')
    final_base = output_base(project_root, output)
    staging = work_base(work)/stamp
    archive = final_base/f'{ARCHIVE_PREFIX}-{stamp}.zip'
    # Guard the external GPU provider's long appended output/report path.
    # Windows' legacy MAX_PATH is 260, but leave a margin for internal files.
    estimated_report = staging/'spatial_512'/ 'backend_gpu'/ 'EulerTrajectoryResolutionGenerator_v0.2.0-outputs'/ f'a075_ruban_n512_{stamp}'/'report'/'FALSIFIER_REPORT.tex'
    if os.name == 'nt' and len(str(estimated_report)) >= 240:
        raise ValueError('A081_WORK_BASE_TOO_LONG: choose e.g. C:\\workspace\\_a081_short ; estimated path='+str(estimated_report))
    if staging.exists():
        raise FileExistsError('RUN_WORK_DIR_ALREADY_EXISTS '+str(staging))
    if archive.exists() or archive.with_name(archive.name+'.sha256').exists():
        raise FileExistsError('RUN_ARCHIVE_ALREADY_EXISTS '+str(archive))
    staging.mkdir(parents=True,exist_ok=False)
    final_base.mkdir(parents=True,exist_ok=True)
    return staging, final_base, archive
