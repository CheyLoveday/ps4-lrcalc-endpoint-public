"""Validate the recorded theorem boundary; never build, restore or release."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import sys

import yaml

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


STANDARD_AXIOMS = frozenset({'propext', 'Classical.choice', 'Quot.sound'})
RECORDED_STATUSES = frozenset({'SPECIFIED', 'LEAN_PROVED', 'AXIOM_AUDITED', 'PAPER_PROVED',
                              'IMPLEMENTATION_MAPPED', 'CHECKER_SOUND'})
PREFIX = 'CarfProofs.Projects.PS4LR.'


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_path(repo: Path, relative: str) -> Path:
    require(isinstance(relative, str) and not Path(relative).is_absolute(), 'expected repository-relative path')
    path = (repo / relative).resolve()
    require(path.is_relative_to(repo.resolve()), 'path escapes repository')
    require(path.is_file(), f'missing source or evidence: {relative}')
    return path


def lean_code(text: str) -> str:
    """Remove nested comments and strings before the conservative token scan."""
    result = []
    i = 0
    depth = 0
    while i < len(text):
        if text.startswith('/-', i):
            depth += 1
            result.extend('  ')
            i += 2
        elif depth and text.startswith('-/', i):
            depth -= 1
            result.extend('  ')
            i += 2
        elif depth:
            result.append('\n' if text[i] == '\n' else ' ')
            i += 1
        elif text.startswith('--', i):
            end = text.find('\n', i)
            end = len(text) if end == -1 else end
            result.extend(' ' * (end - i))
            i = end
        elif text[i] == '"':
            result.append(' ')
            i += 1
            while i < len(text):
                char = text[i]
                result.append('\n' if char == '\n' else ' ')
                i += 1
                if char == '\\' and i < len(text):
                    result.append(' ')
                    i += 1
                elif char == '"':
                    break
        else:
            result.append(text[i])
            i += 1
    require(depth == 0, 'unterminated Lean comment')
    return ''.join(result)


def parse_axioms(text: str) -> dict[str, list[str]]:
    declarations = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"'([^']+)' depends on axioms: \[(.*)\]", line)
        require(match is not None, 'unexpected axiom audit output')
        name, values = match.groups()
        require(name not in declarations, f'duplicate audited declaration: {name}')
        axioms = [value.strip() for value in values.split(',') if value.strip()]
        require(len(axioms) == len(set(axioms)), f'duplicate axiom dependency: {name}')
        require(set(axioms) <= STANDARD_AXIOMS, f'unapproved axiom dependency: {name}')
        declarations[name] = axioms
    require(bool(declarations), 'empty axiom audit')
    return declarations


def import_closure(proof_home: Path, relative: str) -> set[str]:
    visited = set()
    pending = [relative]
    while pending:
        module = pending.pop()
        if module in visited:
            continue
        path = source_path(proof_home, module)
        visited.add(module)
        for name in re.findall(r'^import (CarfProofs(?:\.[\w]+)*)$', lean_code(path.read_text()), re.M):
            pending.append(name.replace('.', '/') + '.lean')
    return visited


def validate_registry(repo: Path, registry: dict | None = None) -> dict:
    repo = repo.resolve()
    registry_path = source_path(repo, 'formal/claims.yaml')
    registry = yaml.safe_load(registry_path.read_text()) if registry is None else registry
    require(registry.get('schema_id') == 'ps4lr_formal_claim_registry_v2', 'unsupported registry schema')
    require(registry.get('canonical_proof_home') == 'formal/lean', 'canonical proof home must remain formal/lean')
    proof_home = repo / 'formal/lean'
    policy = source_path(repo, registry['policy'])
    require(sha256(policy) == registry['policy_sha256'], 'policy hash differs')
    require(set(registry['standard_axiom_allowlist']) == STANDARD_AXIOMS, 'standard axiom policy differs')
    require((proof_home / 'lean-toolchain').read_text().strip() == registry['lean_toolchain'], 'toolchain differs')
    manifest = json.loads((proof_home / 'lake-manifest.json').read_text())
    mathlib = [p for p in manifest['packages'] if p['name'] == 'mathlib']
    require(len(mathlib) == 1 and mathlib[0]['rev'] == registry['mathlib_revision'], 'mathlib lock differs')
    for path in (repo / 'formal').rglob('lakefile.*'):
        if '.lake' not in path.parts:
            require(path.parent == proof_home, 'second active formal package')

    inventory = {}
    source_files = [p for p in proof_home.rglob('*.lean') if '.lake' not in p.parts]
    for path in source_files:
        code = lean_code(path.read_text())
        require(not re.search(r'\b(sorry|admit|axiom|unsafe|native_decide|opaque)\b', code),
                f'placeholder, axiom or unreviewed execution token: {path.relative_to(repo)}')
        names = re.findall(r'^theorem ([\w]+)\b', code, re.M)
        if names:
            require(re.findall(r'^namespace (\S+)$', code, re.M) == [PREFIX.rstrip('.')], 'unexpected theorem namespace')
        for name in names:
            qualified = PREFIX + name
            require(qualified not in inventory, f'duplicate declaration: {qualified}')
            inventory[qualified] = path.relative_to(repo).as_posix()

    publication = registry['publication_theorem_module']
    root_closure = import_closure(proof_home, 'CarfProofs.lean')
    require(publication in root_closure, 'publication module absent from root imports')
    publication_closure = import_closure(proof_home, publication)
    ids = set()
    declared = []
    for claim in registry['claims']:
        cid = claim['id']
        require(re.fullmatch(r'PS4LR-[A-Z-]+-\d{3}', cid) is not None and cid not in ids, 'invalid or duplicate claim ID')
        ids.add(cid)
        require(claim['layer'] == 'mathematical_theorem', f'unsupported theorem layer: {cid}')
        statuses = claim['assurance']
        require(set(statuses) <= RECORDED_STATUSES and len(statuses) == len(set(statuses)),
                f'unsupported assurance promotion: {cid}')
        require('CHECKER_SOUND' not in statuses or cid == 'PS4LR-ROOT-CERT-001',
                f'unsupported assurance promotion: {cid}')
        require({'SPECIFIED', 'LEAN_PROVED'} <= set(claim['assurance']), f'missing theorem evidence status: {cid}')
        human = claim['human_proof']
        require(human['status'] == 'REVIEWED_COMPLETE' and human['reviewed_complete_proof'] is True,
                f'complete human proof is not recorded: {cid}')
        human_path = source_path(repo, human['path'])
        require(sha256(human_path) == human['sha256'], f'stale human proof: {cid}')
        review = json.loads(source_path(repo, human['review']).read_text())
        require(review['schema_id'] == 'ps4lr_complete_proof_review_v1' and
                review['unresolved_registered_propositions'] == [] and review['author_approval'] is False,
                f'incomplete or unsupported proof review: {cid}')
        require(review['appendix'] == {'path': human['path'], 'sha256': human['sha256']} and
                review['reviewer'] == human['reviewer'], f'proof review differs: {cid}')
        for item in (review['review'], review['solver']):
            require(sha256(source_path(repo, item['path'])) == item['sha256'], f'stale review report: {cid}')
        require({'PAPER_PROVED', 'IMPLEMENTATION_MAPPED'} <= set(statuses), f'missing completed layer: {cid}')
        source_path(repo, claim['paper_source'])
        source_path(repo, claim['implementation_map'])
        require(claim['implementation_conformance'] == 'FINITE_SYNTHETIC_TESTS_NOT_FORMAL_BINARY64_PROOF' and
                claim['release_artifact_assurance'] == 'NOT_ESTABLISHED', f'unsupported end-to-end assurance: {cid}')
        principals = [d['name'] for d in claim['lean_declarations'] if d['role'] == 'principal']
        require(principals == [claim['principal_declaration']], f'principal declaration mismatch: {cid}')
        for entry in claim['lean_declarations']:
            name = entry['name']
            require(entry['role'] in {'principal', 'supporting_lemma', 'field_adapter', 'scientific_corollary'},
                    f'unclassified declaration: {name}')
            require(inventory.get(name) == entry['module'], f'missing or relocated declaration: {name}')
            module = str(Path(entry['module']).relative_to('formal/lean'))
            require(module in publication_closure, f'unimported publication declaration: {name}')
            text = source_path(repo, entry['module']).read_text()
            start = re.search(r'^theorem ' + re.escape(name.removeprefix(PREFIX)) + r'\b', text, re.M)
            end = text.find(':= by', start.start())
            require(end != -1, f'unrecognized proof body: {name}')
            signature = text[start.start():end].rstrip()
            require(signature == entry['signature'] and hashlib.sha256(signature.encode()).hexdigest() == entry['signature_sha256'],
                    f'changed signature or hypotheses: {name}')
            require(review['declarations'].get(name) == {'section': human['section'],
                    'signature_sha256': entry['signature_sha256']}, f'unreviewed declaration: {name}')
            require(f'# {human["section"]}.' in human_path.read_text() and
                    name.removeprefix(PREFIX) in human_path.read_text(), f'missing numbered proof: {name}')
            declared.append(name)
    require(len(declared) == len(set(declared)) and set(declared) == set(inventory), 'publication declaration inventory incomplete or duplicated')
    require(all(set(c['depends_on']) <= ids and c['id'] not in c['depends_on'] for c in registry['claims']), 'invalid claim dependency')
    dependencies = {c['id']: c['depends_on'] for c in registry['claims']}
    finished = set()

    def visit(cid: str, active: set[str]) -> None:
        require(cid not in active, 'cyclic claim dependency')
        if cid in finished:
            return
        for dep in dependencies[cid]:
            visit(dep, active | {cid})
        finished.add(cid)

    for cid in dependencies:
        visit(cid, set())
    audit_source = source_path(repo, 'formal/lean/AxiomAudit.lean')
    commands = re.findall(r'^#print axioms (\S+)$', lean_code(audit_source.read_text()), re.M)
    require(commands == declared, 'audit declaration order or inventory differs')

    evidence_paths = {c['axiom_evidence'] for c in registry['claims'] if c['axiom_evidence'] is not None}
    require(len(evidence_paths) == 1, 'one shared exact axiom audit record is required')
    evidence = json.loads(source_path(repo, evidence_paths.pop()).read_text())
    require(evidence['schema_id'] == 'ps4lr_axiom_audit_v2' and evidence['status'] == 'AXIOM_AUDITED', 'invalid axiom evidence')
    require(evidence['command'] == ['lake', 'env', 'lean', 'AxiomAudit.lean'] and evidence['exit_code'] == 0,
            'audit execution did not pass')
    require(evidence['lean_toolchain'] == registry['lean_toolchain'] and evidence['mathlib_revision'] == registry['mathlib_revision'],
            'audit dependency pins differ')
    require(evidence['full_fresh_rebuild'] is False, 'this audit schema does not certify a fresh full build')
    require(evidence['paper_baseline_runner_commit'] == registry['paper_baseline_runner_commit'], 'paper baseline pin differs')
    records = evidence['input_records']
    for relative, item in records.items():
        path = source_path(repo, relative)
        require(sha256(path) == item['sha256'] and path.stat().st_size == item['bytes'], f'stale audit input: {relative}')
    mandatory = {p.relative_to(repo).as_posix() for p in source_files} | {
        'formal/lean/lean-toolchain', 'formal/lean/lakefile.toml', 'formal/lean/lake-manifest.json',
        'formal/lean_fingerprint.json', 'formal/lean_olean_fingerprint.json',
        evidence['compiled_fingerprint'], evidence['build'], evidence['fixture_report'],
        'formal/lean/CertificateFixtures.lean',
    }
    require(set(records) == mandatory, 'audit input binding is incomplete')
    source_fingerprint = json.loads(source_path(repo, 'formal/lean_fingerprint.json').read_text())
    require(source_fingerprint['lean_files'] == {
        p.relative_to(proof_home).as_posix(): {'sha256': sha256(p), 'bytes': p.stat().st_size}
        for p in source_files}, 'proof source fingerprint inventory differs')
    build = json.loads(source_path(repo, evidence['build']).read_text())
    require(build['schema_id'] == 'ps4lr_focused_build_v1' and build['project_root_compiled'] is True and
            build['full_dependency_rebuild'] is False, 'project compilation evidence differs')
    built = set()
    for item in build['records']:
        require(item['exit_code'] == 0 and item['source'] not in built, 'failed or duplicate project compilation')
        require(sha256(source_path(repo, item['source'])) == item['source_sha256'], 'stale compiled source')
        log = source_path(repo, item['log'])
        require(sha256(log) == item['log_sha256'] and not re.search(r'\bsorry\b|error:', log.read_text()),
                'failed or unbound compilation log')
        relative = str(Path(item['source']).relative_to('formal/lean'))
        require(item['command'] == ['lake', 'env', 'lean', '-o', '.lake/build/' + item['olean'], relative],
                'unexpected project compilation command')
        built.add(item['source'])
    require(built == {p.relative_to(repo).as_posix() for p in source_files
                     if p.name not in {'AxiomAudit.lean', 'CertificateFixtures.lean'}}, 'incomplete focused project build')
    for claim in registry['claims']:
        require(claim['lean_evidence'] == {
            'mode': 'focused_project_compilation_with_pinned_dependency_cache', 'build': evidence['build'],
            'source_fingerprint': 'formal/lean_fingerprint.json', 'compiled_fingerprint': evidence['compiled_fingerprint'],
            'full_fresh_rebuild': False}, 'focused proof evidence differs')
    compiled = json.loads(source_path(repo, evidence['compiled_fingerprint']).read_text())
    require(bool(compiled['olean_files']) and compiled['olean_files'] == evidence['compiled_records'], 'compiled fingerprint evidence differs')
    require(compiled['olean_files'] == {item['olean']: {'sha256': item['olean_sha256'], 'bytes': item['olean_bytes']}
                                      for item in build['records']}, 'build output fingerprints differ')
    log_item = evidence['log']
    log = source_path(repo, log_item['path'])
    require(sha256(log) == log_item['sha256'] and log.stat().st_size == log_item['bytes'], 'audit log hash differs')
    audited = parse_axioms(log.read_text())
    require(set(audited) == set(declared) and audited == evidence['declarations'], 'audited declaration inventory differs')
    require(all('AXIOM_AUDITED' in c['assurance'] for c in registry['claims']), 'missing recorded axiom status')
    fixtures = json.loads(source_path(repo, evidence['fixture_report']).read_text())
    fixture_log = source_path(repo, fixtures['log']['path'])
    require(fixtures['exit_code'] == 0 and fixtures['fixture_count'] >= 20 and
            sha256(fixture_log) == fixtures['log']['sha256'] and fixture_log.read_text() == '' and
            fixtures['source_sha256'] == sha256(proof_home / 'CertificateFixtures.lean'), 'fixture qualification differs')
    fixture_inputs = source_path(repo, fixtures['fixture_inputs']['path'])
    require(sha256(fixture_inputs) == fixtures['fixture_inputs']['sha256'], 'stale fixture inputs')
    from scripts.validators.root_certificates import check_certificate, decode_rational, FIELDS
    cases = json.loads(fixture_inputs.read_text())['fixtures']
    require(len(cases) == fixtures['fixture_count'], 'fixture count differs')
    expected_lines = ['import CarfProofs.Projects.PS4LR.RootCertificate', 'open CarfProofs.Projects.PS4LR', '']
    for case in cases:
        accepted = check_certificate(case['certificate'])
        require(accepted is case['python_accepted'], 'Python fixture decision differs')
        values = [decode_rational(case['certificate'][key]) for key in FIELDS]
        arguments = ' '.join(f'(({v.numerator} : ℚ) / {v.denominator})' for v in values)
        expected_lines.append(f'#guard rootBracketCheck {arguments} == {str(accepted).lower()}')
    require((proof_home / 'CertificateFixtures.lean').read_text() == '\n'.join(expected_lines) + '\n',
            'Lean/Python fixture correspondence differs')
    conformance = json.loads(source_path(repo, registry['implementation_evidence']).read_text())
    require(conformance['schema_id'] == 'ps4lr_conformance_execution_v1' and conformance['exit_code'] == 0 and
            conformance['formal_binary64_proof'] is False and conformance['restricted_inputs_used'] is False,
            'unsupported implementation assurance')
    for relative, item in conformance['input_records'].items():
        require(sha256(source_path(repo, relative)) == item['sha256'], f'stale conformance input: {relative}')
    require('formal/implementation_contract.json' in conformance['input_records'], 'missing implementation contract')
    for item in (conformance['log'], conformance['junit']):
        require(sha256(source_path(repo, item['path'])) == item['sha256'], 'stale conformance output')
    suites = ET.parse(source_path(repo, conformance['junit']['path'])).getroot().findall('testsuite')
    require(bool(suites) and sum(int(s.attrib['tests']) for s in suites) >= 75 and
            all(int(s.attrib['failures']) == int(s.attrib['errors']) == int(s.attrib['skipped']) == 0 for s in suites),
            'conformance tests did not pass completely')
    require(all(not g['assurance'] for g in registry['unformalized_obligations']), 'unformalized obligation promoted without evidence')
    require(registry['claim_limits'] == {'paper_verified_as_whole': False, 'implementation_formally_verified': False,
            'exact_coverage_proved': False, 'complete_lamport_appendix': True, 'immutable_publication_release': None},
            'unsupported publication claim')
    return {'status': 'REGISTRY_CONSISTENT_NOT_RELEASE_CERTIFICATION', 'claim_groups': len(ids),
            'named_declarations': len(declared), 'axiom_audited_declarations': len(audited),
            'standard_axioms': sorted({a for values in audited.values() for a in values}),
            'full_fresh_rebuild': False, 'registry_sha256': sha256(registry_path), 'release_artifact_verified': False}


def render_table(registry: dict) -> str:
    count = sum(len(c['lean_declarations']) for c in registry['claims'])
    rows = ['# Formal assurance status', '', f'Generated from `formal/claims.yaml`. {count} declarations in {len(registry["claims"])} groups; supporting lemmas and field adapters are not additional scientific results.', '',
            '| Stable claim ID | Claim | Recorded assurance | Human proof | Implementation conformance |',
            '| --- | --- | --- | --- | --- |']
    for claim in registry['claims']:
        rows.append(f"| `{claim['id']}` | {claim['title']} | {', '.join(claim['assurance'])} | Numbered proof reviewed by repository agent | Finite synthetic tests; no binary64 proof |")
    rows.extend(['', 'All project modules were compiled against pinned cached dependencies. This is not a clean dependency rebuild or release qualification.', '',
                 'Exact bracket soundness and finite-weight normalization are checked. Beta-tail calculus, global binary64 correctness, exact coverage and empirical interpretation remain separate. Author approval and integration are pending.', '',
                 'See [assurance plan](assurance_plan.md) and [implementation map](implementation_map.md) for the human-proof and correspondence work.'])
    return '\n'.join(rows) + '\n'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--report-out', type=Path)
    parser.add_argument('--table-out', type=Path)
    args = parser.parse_args()
    result = validate_registry(args.repo)
    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    if args.table_out:
        registry = yaml.safe_load((args.repo / 'formal/claims.yaml').read_text())
        args.table_out.write_text(render_table(registry))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError) as exc:
        raise SystemExit(str(exc)) from exc
