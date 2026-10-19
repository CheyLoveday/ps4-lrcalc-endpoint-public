import hashlib
import json
from pathlib import Path

import pytest

from scripts.release.verify_source_snapshot import load_records, safe_path, verify


def record(content=b'original\r\n'):
    return {'path': 'source/one.csv', 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}


def test_exact_bytes_and_newlines(tmp_path):
    p = tmp_path / 'source/one.csv'
    p.parent.mkdir()
    p.write_bytes(b'original\r\n')
    assert verify(tmp_path, [record()])['status'] == 'PASS'
    p.write_bytes(b'original\n')
    assert verify(tmp_path, [record()])['status'] == 'FAIL'


def test_same_size_substitution_is_a_different_provider_version(tmp_path):
    p = tmp_path / 'source/one.csv'
    p.parent.mkdir()
    p.write_bytes(b'modified\r\n')
    result = verify(tmp_path, [record()], provider_capture=True)
    assert result['records'][0]['status'] == 'DIFFERENT_SOURCE_VERSION'
    assert p.read_bytes() == b'modified\r\n'


def test_missing_snapshot_fails(tmp_path):
    assert verify(tmp_path, [record()])['records'][0]['status'] == 'MISSING'


@pytest.mark.parametrize('path', ['../x', '/x', 'a/../x', 'a//x', 'a/./x', 'C:/x', 'a\\x', ''])
def test_unsafe_paths(path):
    with pytest.raises(ValueError):
        safe_path(Path('.'), path)


def test_link_rejected(tmp_path):
    (tmp_path / 'source').symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        verify(tmp_path, [record()])


def test_duplicate_inventory_rejected(tmp_path):
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'files': [record(), record()]}))
    with pytest.raises(ValueError):
        load_records(manifest)


def test_directory_junction_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(type(tmp_path), 'is_junction', lambda p: p.name == 'source', raising=False)
    with pytest.raises(ValueError, match='junction'):
        verify(tmp_path, [record()])
