"""Verify an archived snapshot or compare a fresh provider capture, offline.

Python standard library only. No downloads, analysis, extraction or overwrites.
Run on the machine holding the data, including Windows with Python 3.11+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


def safe_path(root, value):
    if not isinstance(value, str) or '\\' in value or '\x00' in value:
        raise ValueError('invalid relative path')
    path = PurePosixPath(value)
    if not value or path.is_absolute() or path.as_posix() != value or ':' in value or any(p in {'', '.', '..'} for p in value.split('/')):
        raise ValueError('unsafe snapshot path')
    target = root
    for part in path.parts:
        target = target / part
        if target.is_symlink() or getattr(target, 'is_junction', lambda: False)():
            raise ValueError('snapshot path contains a symlink or junction')
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError('snapshot path resolves outside its data root')
    return target


def load_records(manifest):
    data = json.loads(manifest.read_text(encoding='utf-8'))
    records = data['files']
    seen = set()
    for row in records:
        safe_path(Path('.'), row['path'])
        if row['path'] in seen or not re.fullmatch('[0-9a-f]{64}', str(row.get('sha256', ''))) or type(row.get('bytes')) is not int or row['bytes'] < 0:
            raise ValueError('duplicate/invalid snapshot record')
        seen.add(row['path'])
    if not records:
        raise ValueError('empty snapshot inventory')
    return records


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def verify(root, records, *, provider_capture=False):
    results = []
    for row in records:
        path = safe_path(root, row['path'])
        if not path.is_file():
            state, observed = 'MISSING', None
        elif path.stat().st_size != row['bytes']:
            state, observed = 'DIFFERENT_SOURCE_VERSION' if provider_capture else 'SIZE_MISMATCH', None
        else:
            observed = digest(path)
            state = 'MATCH' if observed == row['sha256'] else ('DIFFERENT_SOURCE_VERSION' if provider_capture else 'HASH_MISMATCH')
        results.append({'path': row['path'], 'status': state, 'expected_sha256': row['sha256'], 'observed_sha256': observed})
    ok = all(row['status'] == 'MATCH' for row in results)
    return {'schema_id': 'ps4lr_offline_source_verification_v1',
            'status': 'PASS' if ok else 'FAIL', 'provider_capture': provider_capture,
            'file_count': len(records), 'matched': sum(r['status'] == 'MATCH' for r in results),
            'scientific_recomputation': False, 'records': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--provider-capture', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir() or args.report.exists() or args.report.is_symlink():
        raise ValueError('data root must exist and report must be a new path')
    # Validate all paths and records before reading data or writing a report.
    records = load_records(args.manifest)
    protected = {safe_path(root, r['path']).resolve() for r in records}
    if args.report.resolve() in protected or args.report.resolve() == args.manifest.resolve():
        raise ValueError('report overlaps protected input')
    report = verify(root, records, provider_capture=args.provider_capture)
    report['manifest_sha256'] = digest(args.manifest)
    with args.report.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'file_count', 'matched', 'provider_capture')}))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
