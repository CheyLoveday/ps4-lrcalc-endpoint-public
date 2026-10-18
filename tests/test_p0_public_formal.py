"""Portable negative controls: no retrieval, proof execution or production changes."""
import json
import shutil

import pytest

from scripts.release import public_formal as gate


@pytest.mark.parametrize('path', ['/escape', '../escape', 'a/../b', 'a//b', 'a/./b', 'a\\b', ''])
def test_noncanonical_paths_rejected(path):
    with pytest.raises(ValueError):
        gate.safe_path(path)


@pytest.mark.parametrize('path', ['.dev/plans/a.md', 'AGENTS.md', '.env', 'formal/lean/.lake/a.olean',
    'scripts/formal/run_assurance.py', 'tests/formal/test_f5_reproduction.py',
    'artifacts/raw/azphewas/raw.csv', 'artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv',
    'runs/manuscript_derivation/a.npz', 'tool/a.ndjson', 'a.pyc'])
def test_development_restricted_and_compiled_paths_rejected(path):
    with pytest.raises(ValueError, match='prohibited'):
        gate.screen(path, b'')


@pytest.mark.parametrize('content', [b'{"a":NaN}', b'{"a":1,"a":2}', b'{"a":Infinity}'])
def test_nonstandard_or_duplicate_json_rejected(content):
    with pytest.raises(ValueError):
        gate.loads(content)


def test_host_paths_secrets_signed_urls_and_lfs_rejected():
    controls = [b'/' + b'Users/person/repository/a', b'/' + b'private/' + b'tmp/a',
        b'ghp_' + b'X' * 40, b'AKIA' + b'X' * 16,
        b'https://example.org/object?' + b'X-Amz-Signature=hidden',
        b'version https://git-lfs.github.com/spec/v1\n']
    for content in controls:
        with pytest.raises(ValueError):
            gate.screen('receipt.md', content)


def test_safe_provenance_and_relative_paths_allowed():
    gate.screen('note.md', b'formal/lean/CarfProofs.lean; https://github.com/owner/repo')


def test_reader_theorem_reference_closure(repo_root):
    for path in ('formal/lean_module_map.md', 'formal/theorem_index.md', 'formal/claim_status_table.md'):
        assert (repo_root / path).is_file()


def test_symlink_input_rejected(tmp_path):
    (tmp_path / 'real').write_bytes(b'{}')
    (tmp_path / 'linked').symlink_to(tmp_path / 'real')
    with pytest.raises(ValueError, match='symlink'):
        gate.read_bytes(tmp_path, 'linked')


@pytest.fixture
def registry_tree(tmp_path, repo_root):
    shutil.copytree(repo_root / 'formal/lean', tmp_path / 'formal/lean',
        ignore=shutil.ignore_patterns('.lake', '.DS_Store', '__pycache__'))
    for path in ('formal/lean_fingerprint.json', 'formal/declaration-inventory.json',
                 'formal/spec/spec-lock.json', 'formal/spec/root_candidate_error.lean.txt',
                 'formal/spec/beta_binomial.lean.txt'):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo_root / path, target)
    inventory = json.loads((tmp_path / 'formal/declaration-inventory.json').read_text())
    (tmp_path / 'formal/claims.yaml').write_text(json.dumps({'f4_registry': inventory['declarations'],
        'standard_axiom_allowlist': gate.ALLOW}))
    return tmp_path


def test_all_71_source_signatures_and_dependencies_close(registry_tree):
    assert len(gate.check_registry(registry_tree)) == 71


@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'dependency', 'claim-cycle', 'signature', 'axiom'])
def test_inventory_mutations_rejected(registry_tree, mutation):
    inventory_path = registry_tree / 'formal/declaration-inventory.json'
    inv = json.loads(inventory_path.read_text())
    if mutation == 'missing':
        inv['declarations'].pop()
    elif mutation == 'duplicate':
        inv['declarations'][-1] = inv['declarations'][0]
    elif mutation == 'dependency':
        inv['declarations'][0]['project_dependencies'] = ['Missing.target']
    elif mutation == 'claim-cycle':
        inv['declarations'][0]['depends_on_claims'] = [inv['declarations'][0]['claim_id']]
    elif mutation == 'signature':
        inv['declarations'][0]['signature'] += ' changed'
    elif mutation == 'axiom':
        path = registry_tree / 'formal/lean/CarfProofs/Projects/PS4LR/CandidateError.lean'
        path.write_text(path.read_text() + '\naxiom bad : False\n')
    inventory_path.write_text(json.dumps(inv))
    (registry_tree / 'formal/claims.yaml').write_text(json.dumps({'f4_registry': inv['declarations'],
        'standard_axiom_allowlist': gate.ALLOW}))
    with pytest.raises(ValueError):
        gate.check_registry(registry_tree)


def test_unregistered_named_definition_rejected(registry_tree):
    path = registry_tree / 'formal/lean/CarfProofs/Projects/PS4LR/CandidateError.lean'
    path.write_text(path.read_text().replace('end CarfProofs', 'def extra : Nat := 0\n\nend CarfProofs'))
    with pytest.raises(ValueError, match='unregistered'):
        gate.check_registry(registry_tree)


def test_statement_lock_mutation_rejected(registry_tree):
    path = registry_tree / 'formal/spec/beta_binomial.lean.txt'
    path.write_text(path.read_text().replace('(n + 1)', '(n + 2)'))
    with pytest.raises(ValueError, match='locked statement'):
        gate.check_registry(registry_tree)
