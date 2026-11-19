#!/usr/bin/env python3
"""A080 v0.3.1 Windows hotfix v2: safe ZIP backup and transactional repair.

Fixes Windows/Python 3.14 shutil.copy2 WinError 2 during the backup phase.
The scientific source, original framework runtime manifest and frozen v0.3.0
remain untouched. This uses ONLY byte-verified files provided in the repair kit.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
MANIFEST_NAME = 'HOTFIX_PAYLOAD_HASHES.json'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stop(message: str) -> None:
    raise SystemExit('REFUSED: ' + message)


def read_bytes(path: Path, role: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        stop(f'cannot read {role}: {path} | {type(exc).__name__}: {exc}')


def atomic_replace(path: Path, data: bytes) -> None:
    """Stage data in the destination directory and atomically replace the file."""
    temp = path.with_name(path.name + '.A080_V031_REPAIR_STAGE')
    if temp.exists():
        raise FileExistsError(f'refusing to overwrite pre-existing staging file: {temp}')
    try:
        with temp.open('xb') as handle:
            handle.write(data)
            handle.flush()
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def make_backup(backup: Path, original: dict[str, bytes]) -> None:
    """Write one short-path ZIP using in-memory bytes; no WinAPI CopyFile2."""
    receipt = {
        'schema': 'A080-V031-PREPATCH-BACKUP-2',
        'warning': 'Contains pre-repair file bytes. Do not overwrite a frozen protocol.',
        'files': [{'path': rel, 'sha256': sha(data), 'size': len(data)}
                  for rel, data in original.items()],
    }
    # Exclusive creation prevents silent replacement of any existing backup.
    with zipfile.ZipFile(backup, mode='x', compression=zipfile.ZIP_DEFLATED) as z:
        for rel, data in original.items():
            z.writestr('original/' + rel, data)
        z.writestr('BACKUP_RECEIPT.json', json.dumps(receipt, indent=2) + '\n')
    # Verify every archived byte before modifying any instance file.
    with zipfile.ZipFile(backup, 'r') as z:
        if z.testzip() is not None:
            stop('pre-patch backup CRC check failed; no file modified')
        for rel, data in original.items():
            if z.read('original/' + rel) != data:
                stop(f'pre-patch backup byte comparison failed for {rel}')


def verify_kit() -> dict:
    mf = HERE / MANIFEST_NAME
    if not mf.is_file():
        stop('missing HOTFIX_PAYLOAD_HASHES.json alongside repair script')
    m = json.loads(read_bytes(mf, 'patch manifest'))
    for name, expected in m['payload_sha256'].items():
        f = HERE / name
        if not f.is_file() or sha(read_bytes(f, 'payload')) != expected:
            stop('repair-kit integrity: ' + name)
    return m


def plan(root: Path, m: dict) -> tuple[list[str], dict[str, tuple[Path, bytes]], dict]:
    if not root.is_dir():
        stop('target directory missing: ' + str(root))
    if (root / 'preregistration' / 'FROZEN_PROTOCOL.json').exists():
        stop('v0.3.1 has a frozen protocol; do not mutate; create a new version')
    pj = root / 'project.json'
    if not pj.is_file():
        stop('project.json absent')
    proj = json.loads(read_bytes(pj, 'project identity'))
    if 'v0.3.1' not in json.dumps(proj) or 'A080' not in json.dumps(proj):
        stop('target identity is not A080-v0.3.1')

    runtime = root / '_sst_runtime'
    rmf = runtime / 'RUNTIME_SNAPSHOT_MANIFEST.json'
    if not rmf.is_file() or sha(read_bytes(rmf, 'runtime manifest')) != m['runtime_manifest_sha256']:
        stop('unexpected runtime manifest; never rehash source snapshot')
    rm = json.loads(rmf.read_text(encoding='utf-8'))
    bad: list[str] = []
    for entry in rm['files']:
        source = runtime / entry['path']
        if not source.is_file() or sha(read_bytes(source, 'runtime file')) != entry['sha256']:
            bad.append(entry['path'])
    if set(bad) - set(m['trusted_runtime_files']):
        stop('other runtime modifications: ' + repr(sorted(set(bad) - set(m['trusted_runtime_files']))))
    for rel in bad:
        trusted = HERE / 'trusted_runtime' / rel
        if sha(read_bytes(trusted, 'trusted restore file')) != m['trusted_runtime_files'][rel]:
            stop('unexpected restore hash: ' + rel)

    sm = root / 'SOURCE_BUNDLE_MANIFEST.json'
    if not sm.is_file():
        stop('source bundle manifest missing')
    sm_sha = sha(read_bytes(sm, 'source bundle manifest'))
    if sm_sha not in (m['input_source_manifest_sha256'], m['output_source_manifest_sha256']):
        stop('unrecognized source manifest; refusing to overwrite locally modified science')
    src = json.loads(sm.read_text(encoding='utf-8'))
    source_bad = []
    for entry in src['files']:
        f = root / entry['path']
        if not f.is_file() or sha(read_bytes(f, 'source file')) != entry['sha256']:
            source_bad.append(entry['path'])
    if source_bad:
        stop('source files modified; refusing: ' + repr(source_bad))
    for name, key in [('run_all.cmd', 'input_run_all_sha256'),
                      ('gpu_env_setup.cmd', 'input_gpu_env_setup_sha256')]:
        f = root / name
        updated = sha(read_bytes(HERE / 'instance_files' / name, 'updated cmd'))
        if not f.is_file() or sha(read_bytes(f, 'current cmd')) not in (m[key], updated):
            stop('unexpected local modification: ' + name)
    replacements: dict[str, tuple[Path, bytes]] = {}
    for rel in bad:
        replacements['_sst_runtime/' + rel] = (runtime / rel, read_bytes(HERE / 'trusted_runtime' / rel, 'restore'))
    for name in ('run_all.cmd', 'gpu_env_setup.cmd', 'SOURCE_BUNDLE_MANIFEST.json'):
        dst = root / name
        desired = read_bytes(HERE / 'instance_files' / name, 'instance replacement')
        if read_bytes(dst, 'instance original') != desired:
            replacements[name] = (dst, desired)
    metadata = {
        'target': str(root),
        'runtime_modified': bad,
        'files_to_change': list(replacements),
        'frozen_protocol': False,
        'scientific_status': 'UNRESOLVED',
        'backup_method': 'ZIP(byte-stream), not shutil.copy2',
    }
    return bad, replacements, metadata


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--target', default='A080-v0.3.1', help='relative or absolute instance path')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    root = Path(args.target).resolve()
    m = verify_kit()
    _, changes, meta = plan(root, m)
    print(json.dumps(meta, indent=2), flush=True)
    if not changes:
        print('ALREADY_REPAIRED; no files changed')
        return 0
    if args.dry_run:
        return 0

    # All original bytes are read before the backup and mutation phase.
    originals = {rel: read_bytes(dst, 'pre-patch original') for rel, (dst, _) in changes.items()}
    backup_name = 'A080-v031-before-fix-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + secrets.token_hex(3) + '.zip'
    backup = root.parent / backup_name
    make_backup(backup, originals)
    print('VERIFIED_PREPATCH_BACKUP:', str(backup), flush=True)

    modified: list[str] = []
    try:
        for rel, (dst, desired) in changes.items():
            print('REPLACE:', rel, flush=True)
            atomic_replace(dst, desired)
            modified.append(rel)
            if sha(read_bytes(dst, 'post-write file')) != sha(desired):
                raise RuntimeError('post-write byte comparison failed: ' + rel)
        result = subprocess.run([sys.executable, str(root / 'verify_selfcontained.py')], cwd=root, check=False)
        if result.returncode:
            raise RuntimeError('post-repair self-contained verification failed')
    except BaseException:
        # Restore only files that this invocation already replaced.
        for rel in reversed(modified):
            dst, _ = changes[rel]
            try:
                atomic_replace(dst, originals[rel])
                print('ROLLED_BACK:', rel, flush=True)
            except Exception as exc:
                print('MANUAL_RESTORE_REQUIRED:', rel, str(exc), file=sys.stderr)
        print('BACKUP_FOR_MANUAL_RECOVERY:', str(backup), file=sys.stderr)
        raise

    print('REPAIR_PASS: original embedded runtime manifest unchanged')
    print('BACKUP:', str(backup))
    print('GPU SCIENCE: NOT_EXECUTED; actual Intel XPU test remains required')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
