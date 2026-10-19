"""Offline source/receipt integrity gate for the standalone publication tree.

This is not a kernel, a mathematical proof or a release/publication approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile

BASELINE = '95d7b0ea53b1557b40fd9aee74d0898b88611644'
FORMAL = '64ef51474451fd72dc166a978bee43c5c97dc2d0'
PUBLIC_BASE = 'a7d008d701c468cf4f9eea19c081d560d65e1294'
PRIVATE_REPO = 'CheyLoveday/ps4lr-refutation'
PREFIX = 'CarfProofs.Projects.PS4LR.'
ALLOW = ['propext', 'Classical.choice', 'Quot.sound']
PROHIBITED_PARTS = {'.dev', '.git', '.lake', '__pycache__', '.aws', '.codex', '.agents',
                    'node_modules', '.venv', '.env'}
SUFFIXES = {'.olean', '.ilean', '.o', '.a', '.so', '.dylib', '.pyc', '.ndjson'}
LOCAL = re.compile(r'/(?:Users|home)/[^\s\"\'<>),]+|/(?:private/(?:tmp|var)|tmp)/[^\s\"\'<>),]+')
SECRET = re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{36,}\b|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b')
SIGNED = re.compile(r'(?i)[?&](?:x-amz-(?:signature|credential|security-token)|sig|signature|access_token)=')
TEXT = {'.md', '.json', '.yaml', '.yml', '.py', '.sh', '.lean', '.txt', '.toml',
        '.cff', '.bib', '.csv', '.xml', '.rels', '.html', '.css', '.lua', '.svg', '.patch'}
GENERATED = {'.gitattributes', 'PUBLIC_SOURCE_MAP.json'}
A3_TOOLING = {'scripts/release/public_formal.py', 'scripts/release/public_package.py',
    'scripts/release/publication_contract.py', 'scripts/release/caption_versions.py',
    'scripts/release/frozen_p2_a3.py', 'scripts/pipeline/build_stage7_review.py',
    'scripts/pipeline/stage9b_manuscript_checks.py', 'scripts/pipeline/stage9e_figure_style_check.py',
    'tests/test_stage9g_manuscript_versions.py', 'tests/test_publication_a3.py',
    'GNUmakefile', 'PUBLIC_PACKAGE_STATUS.md'}
A3_EVIDENCE = {'manuscript/versions/medrxiv/final/ps4lr_formal_assurance_v1.pdf',
    'formal/public-assurance/formal-report-review.json',
    'formal/public-assurance/report-semantic-structure.json',
    'formal/public-assurance/historical-provenance-applicability.json'}


# Exact reviewed presentation derivative; historical receipts remain immutable.
PRESENTATION_QA = 'release/presentation-polish/qa.json'
PRESENTATION_QA_SHA256 = '37f47d61225c7ce724766ae7bd36f29af815f3319f1454a26f2e862e4009efc8'
PRESENTATION_FILES = {'README.md', 'manuscript/versions/medrxiv/final/supplementary_material.pdf', 'manuscript/versions/medrxiv/final/supplementary_material.docx', 'manuscript/supplementary/supplementary_material.md', 'manuscript/versions/medrxiv/final/supplementary_material.html', 'PUBLIC_FORMAL_ASSURANCE.md', 'MATHEMATICAL_MAP.md', 'manuscript/theorem_to_figure_map.md', 'PUBLICATION_COMPANION.md'}
PRESENTATION_OLD = {'manuscript/versions/medrxiv/final/supplementary_material.docx': {'bytes': 1519455, 'sha256': '9d416468808765d5518deb35d7906284bd2c87362529e134682f569660987afd'}, 'manuscript/versions/medrxiv/final/supplementary_material.pdf': {'bytes': 2098992, 'sha256': 'd61fd3c9d5ee4c2cf3019c2bee0cdea88f8a2653da51809442fd53ea7b4a9464'}}
PRESENTATION_DOCUMENTS = {'manuscript/versions/medrxiv/final/supplementary_material.pdf': {'bytes': 2205328, 'sha256': '498cd26138e33246d5f30cdb7695b6325ca390b3b7423a02b1f2106247043b56', 'pages': 36}, 'manuscript/versions/medrxiv/final/supplementary_material.docx': {'bytes': 1523781, 'sha256': '043d78e147d7269c9453c4cbd3a07f11d0888f7634f5bf11ecec0eb7dc851515'}, 'manuscript/versions/medrxiv/final/supplementary_material.html': {'bytes': 2640729, 'sha256': '6130e71bf8dcbfa28217feabe7b49feb1048461c4606b3680d6261a948c324f6'}}


def presentation_documents(root):
    if root is None or not (root / PRESENTATION_QA).exists():
        return {}
    raw = read_bytes(root, PRESENTATION_QA)
    require(digest(raw) == PRESENTATION_QA_SHA256, 'presentation qualification differs')
    review = loads(raw)
    require(review['status'] == 'PRESENTATION_ONLY_DOCUMENTS_PASS' and
            review['documents'] == PRESENTATION_DOCUMENTS and
            review['author_approval'] is False and review['publication_approval'] is False,
            'presentation authority/identity differs')
    for path, expected in PRESENTATION_DOCUMENTS.items():
        content = read_bytes(root, path)
        require(len(content) == expected['bytes'] and digest(content) == expected['sha256'],
                'reviewed presentation document differs: ' + path)
    return PRESENTATION_DOCUMENTS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def safe_path(value):
    require(isinstance(value, str) and value and '\\' not in value and '\0' not in value,
            'invalid relative path')
    path = PurePosixPath(value)
    require(not path.is_absolute() and path.as_posix() == value and
            all(p not in {'', '.', '..'} for p in value.split('/')), 'unsafe relative path')
    return value


def read_bytes(root, value):
    path = root
    for part in safe_path(value).split('/'):
        path = path / part
        require(not path.is_symlink(), 'symlink in publication input')
    require(path.is_file(), 'missing publication input: ' + value)
    return path.read_bytes()


def loads(content):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def invalid(_value):
        raise ValueError('non-standard JSON constant')
    return json.loads(content, object_pairs_hook=pairs, parse_constant=invalid)


def read_json(root, path):
    return loads(read_bytes(root, path))


def path_allowed(path):
    safe_path(path)
    return not (set(PurePosixPath(path).parts) & PROHIBITED_PARTS or
        PurePosixPath(path).suffix in SUFFIXES or path == 'AGENTS.md' or
        path.startswith(('scripts/formal/', 'tests/formal/', 'artifacts/raw/azphewas/',
            'artifacts/source/azphewas_', 'artifacts/source/profile_run/',
            'runs/manuscript_derivation/', 'runs/formal-assurance-')) or
        path in {'artifacts/source/clinical_analysis_v1/az_row_universe_frozen.csv',
                 'artifacts/source/clinical_analysis_v1/anchor_table_frozen.csv'})


def screen(path, content):
    require(path_allowed(path), 'prohibited public path: ' + path)
    require(not content.startswith(b'version https://git-lfs.github.com/spec/v1\n'), 'LFS pointer')
    require(len(content) <= 95 * 1024**2, 'public file too large')
    if PurePosixPath(path).suffix in TEXT or PurePosixPath(path).name in {'Makefile', 'GNUmakefile', 'LICENSE'}:
        try:
            text = content.decode()
        except UnicodeDecodeError:
            raise ValueError('invalid public text encoding') from None
        # Scan visible SVG/XML/text, not base64 pixel payloads.
        if path.endswith('.svg'):
            text = re.sub(r'data:image/png;base64,[A-Za-z0-9+/=\s]+', '<embedded-pixels>', text)
        require(not LOCAL.search(text), 'local path in public text: ' + path)
        require(not SECRET.search(text), 'secret-shaped material in public text: ' + path)
        require(not SIGNED.search(text), 'signed URL in public text: ' + path)
        if path.endswith('.json'):
            loads(content)


def lean_code(text):
    out, i, depth = [], 0, 0
    while i < len(text):
        if text.startswith('/-', i):
            depth += 1; out.extend('  '); i += 2
        elif depth and text.startswith('-/', i):
            depth -= 1; out.extend('  '); i += 2
        elif depth:
            out.append('\n' if text[i] == '\n' else ' '); i += 1
        elif text.startswith('--', i):
            end = text.find('\n', i)
            end = len(text) if end < 0 else end
            out.extend(' ' * (end - i)); i = end
        elif text[i] == '"':
            out.append(' '); i += 1
            while i < len(text):
                char = text[i]; out.append('\n' if char == '\n' else ' '); i += 1
                if char == '\\' and i < len(text):
                    out.append(' '); i += 1
                elif char == '"':
                    break
        else:
            out.append(text[i]); i += 1
    require(depth == 0, 'unterminated Lean comment')
    return ''.join(out)


def check_registry(root):
    entries = read_json(root, 'formal/declaration-inventory.json')['declarations']
    registry = read_json(root, 'formal/claims.yaml')
    require(registry['f4_registry'] == entries and registry['standard_axiom_allowlist'] == ALLOW,
            'active registry/inventory differs')
    names = [d['name'] for d in entries]
    require(len(names) == len(set(names)) == 71, 'missing/duplicate inventory entry')
    require(sum(d['kind'] == 'theorem' for d in entries) == 51 and
            sum(d['kind'] == 'def' for d in entries) == 20, 'inventory counts differ')
    discovered = {}
    for path in sorted((root / 'formal/lean/CarfProofs').rglob('*.lean')):
        require(not path.is_symlink(), 'linked proof source')
        text = path.read_text(); code = lean_code(text)
        require(not re.search(r'\b(sorry|admit|axiom|unsafe|native_decide|opaque)\b', code),
                'forbidden proof token')
        matches = list(re.finditer(r'^(?:noncomputable )?(def|theorem) (\w+)\b', code, re.M))
        if matches:
            require(re.findall(r'^namespace (\S+)$', code, re.M) == [PREFIX[:-1]], 'unexpected namespace')
            require(not re.search(r'^\s*(?:variable|lemma|abbrev|structure|class)\b', code, re.M),
                    'unhandled declaration form')
        for match in matches:
            kind, name = match.groups()
            end = text.find(':= by' if kind == 'theorem' else '\n\n', match.start())
            require(end >= 0 and PREFIX + name not in discovered, 'invalid declaration boundary/duplicate')
            discovered[PREFIX + name] = (kind, path.relative_to(root).as_posix(), text[match.start():end].rstrip())
    require(set(discovered) == set(names), 'unregistered or missing named declaration')
    groups = {d['claim_id'] for d in entries}
    graph = {g: set() for g in groups}
    for d in entries:
        require(discovered[d['name']] == (d['kind'], d['module'], d['signature']) and
                digest(d['signature'].encode()) == d['signature_sha256'], 'source signature differs')
        require(set(d['project_dependencies']) <= set(names), 'missing project dependency')
        require(set(d['depends_on_claims']) <= groups, 'missing claim dependency')
        graph[d['claim_id']].update(d['depends_on_claims'])
    def visit(group, active, done):
        require(group not in active, 'cyclic claim graph')
        if group not in done:
            for dep in graph[group]:
                visit(dep, active | {group}, done)
            done.add(group)
    done = set()
    for group in graph:
        visit(group, set(), done)
    fp = read_json(root, 'formal/lean_fingerprint.json')
    actual = {p.relative_to(root / 'formal/lean').as_posix() for p in (root / 'formal/lean').rglob('*.lean')
              if '.lake' not in p.relative_to(root / 'formal/lean').parts}
    require(actual == set(fp['lean_files']), 'proof source inventory differs')
    for path, record in fp['lean_files'].items():
        raw = read_bytes(root, 'formal/lean/' + path)
        require(record == {'bytes': len(raw), 'sha256': digest(raw)}, 'Lean fingerprint mismatch')
    for claim in read_json(root, 'formal/spec/spec-lock.json')['claims']:
        raw = read_bytes(root, claim['path'])
        require(len(raw) == claim['bytes'] and digest(raw) == claim['sha256'], 'locked statement differs')
    return entries


def check_receipts(root, entries):
    home = 'formal/public-assurance/'
    def report(name):
        return read_json(root, home + name + '.json')
    theorem_names = [d['name'] for d in entries if d['kind'] == 'theorem']
    defs = sorted(d['name'] for d in entries if d['kind'] == 'def')
    c = report('formal-assurance-closeout')
    require(c['status'] == 'FORMAL_ASSURANCE_COMPLETE' and
            c['source_commit'] == '481c91369f498662da85080a7582b6070980ce3b' and
            c['profile'] == 'release' and c['profile_outcome'] == 'MET' and
            c['gate_results'] == {f'A{i:02}': 'NOT_RUN' if i == 12 else 'PASS' for i in range(1,14)},
            'required assurance gate differs')
    require(c['independent_human_review'] is False and c['author_approval'] is False and
            c['optional_mathematical_discrepancy'] is False, 'unsupported review/approval/discrepancy')
    axioms = report('axiom-audit')
    require(set(axioms['actual_per_theorem']) == set(theorem_names) and
            all(a == ALLOW for a in axioms['actual_per_theorem'].values()), 'axiom coverage/policy differs')
    comp, nano = report('comparator-report'), report('nanoda-report')
    require(comp['checked_declarations'] == nano['checked_declarations'] == theorem_names and
            comp['status'] == nano['status'] == 'PASS' and
            comp['native_replay'] == comp['protected_statement_comparison'] == comp['used_axiom_guard'] == 'PASS',
            'comparison/checker coverage differs')
    require(comp['solution_export']['binding'] == nano['input'] and nano['named_definitions'] == defs,
            'checker input/definition selection differs')
    require(nano['diagnostics'] == {'typechecker_errors': 0, 'optional_pretty_printer_errors': 1,
            'message': 'Unable to print axioms', 'suppressed': False}, 'Nanoda limitation hidden')
    optional = report('lean4lean-report')
    require(optional['required'] is False and optional['status'] == c['optional_lean4lean'] ==
            'OPTIONAL_COMPATIBILITY_NOT_MET' and optional['full_project_acceptance'] is False and
            optional['observed_mathematical_discrepancy'] is False,
            'optional checker falsely promoted')
    clean = report('clean-reproduction')
    require(clean['status'] == 'F5_CLEAN_REPRODUCED' and clean['required_fixtures'] == 28 and
            clean['stages'] == {f'Q{i}': 'OPTIONAL_NOT_RUN_A2' if i == 7 else 'PASS' for i in range(11)} and
            len(clean['passes']) == 2 and clean['source_commit'] == c['source_commit'], 'clean reproduction differs')
    for p in clean['passes']:
        require(p['checked_declarations'] == theorem_names and p['named_definitions'] == defs and
                p['tests'] == {'tests': 670, 'failures': 0, 'errors': 0, 'skipped': 0} and
                p['project_olean_files_at_start'] == 0 and
                p['solution_export_binding'] == nano['input'], 'reproduction coverage differs')
    require(clean['passes'][0]['scratch_id'] != clean['passes'][1]['scratch_id'], 'same clean project')
    tools = report('toolchain-provenance')
    require({t['name']: t['revision'] for t in tools['tools']} == {
        'lean4export': '5a53b634f6a3e21e55b4852337c4fcf0781ad1aa',
        'comparator': '2a00b30df5e9173e70c4e4ec669fdf03da3163b9',
        'nanoda': 'f67473ba5f9397266f89c7852082c9c914b5d219'}, 'checker pins differ')
    paper = report('paper-preservation')
    require(paper['status'] == 'PASS' and paper['baseline_commit'] == BASELINE, 'paper preservation differs')
    presentation = presentation_documents(root)
    for r in paper['protected_artifacts'] + paper['specifications']:
        expected = r
        if r['path'] in presentation:
            require({k:r[k] for k in ('bytes','sha256')} == PRESENTATION_OLD[r['path']],
                    'historical paper receipt changed')
            expected = presentation[r['path']]
        raw = read_bytes(root, r['path'])
        require(len(raw) == expected['bytes'] and digest(raw) == expected['sha256'],
                'protected public paper differs')
    required_documents = {'manuscript/versions/medrxiv/final/' + stem + ext
        for stem in ('main_manuscript', 'supplementary_material') for ext in ('.pdf', '.docx')}
    require(required_documents <= {r['path'] for r in paper['protected_artifacts']}, 'reviewed documents omitted')


REPRODUCIBILITY_SOURCE = '888799190b932e37dfb355c174572f93d41d1b81'
REPRODUCIBILITY_FILES = {'REPRODUCIBILITY.md': 'd7d5133de5d5488940b10ca3d0e648391e17d79b0f9c5156c321b27be48de7df', 'docs/reproducibility/RESTORE.md': 'b040b8a5eb97395d382200ab7db80a0f7f48f5b34158d9bb028d0df687e8e673', 'release/reproducibility/regeneration-contract.json': '5719cae6c5ff6a31b457801906e5cd9e1cbf3eb15ea2513b83182d6d3fb1c8d5', 'release/reproducibility/display-audit.json': 'f2c2f429028bbf75e533d2cf6db703a63874ad7b32c53479654553a810cf9976', 'release/reproducibility/execution-environment.json': '0f86b105abbd8ba5ce2261fb709e568919b8e675b87d4c00fa84e03b4e36f9fe', 'scripts/release/verify_source_snapshot.py': '88a931254989238d61a2ee19c993437247077de7de44a7a790c76e699c6a90f1', 'tests/test_verify_source_snapshot.py': '967243b42fd4ab5e020d782d53b5d098738bfe6a2db1abcdd387cea43ec1cd6e'}


def check_reproducibility(root):
    for path, expected in REPRODUCIBILITY_FILES.items():
        require(digest(read_bytes(root, path)) == expected,
                'reviewed reproducibility material differs: ' + path)
    contract = read_json(root, 'release/reproducibility/regeneration-contract.json')
    require(contract['scientific_recomputation'] is False and
            contract['public_archive_accession'] is None and
            contract['raw_response_completeness'] == 'NOT_ESTABLISHED',
            'reproducibility scope falsely promoted')

def verify(root):
    root = root.resolve()
    manifest = read_json(root, 'PUBLIC_RELEASE_MANIFEST.json')
    source_map = read_json(root, 'PUBLIC_SOURCE_MAP.json')
    require(source_map['paper_baseline'] == BASELINE and source_map['formal_closeout'] == FORMAL and
            source_map['reconciled_public_base'] == PUBLIC_BASE, 'source anchors differ')
    files = manifest['files']; generated = manifest['generated_files']
    paths = [r['path'] for r in files + generated] + ['PUBLIC_RELEASE_MANIFEST.json']
    require(len(paths) == len(set(paths)) and {r['path'] for r in generated} == GENERATED,
            'manifest duplicates or generated inventory differs')
    require(manifest['source_file_count'] == len(files) and
            manifest['source_bytes'] == sum(r['bytes'] for r in files), 'manifest counts differ')
    tree = hashlib.sha256()
    for r in files:
        tree.update((r['path'] + '\0' + r['sha256'] + '\0' + str(r['bytes']) + '\n').encode())
    require(tree.hexdigest() == manifest['source_tree_digest'], 'source tree digest differs')
    mapped = source_map['files']
    require(len(mapped) == len(files) and len({r['public_destination_path'] for r in mapped}) == len(mapped),
            'source map duplicate/coverage differs')
    require({r['public_destination_path'] for r in mapped} == {r['path'] for r in files}, 'unmapped file')
    records = {r['path']: r for r in files}
    for r in mapped:
        require(r['private_repository'] == PRIVATE_REPO and re.fullmatch('[0-9a-f]{40}', r['private_source_sha']) and
                (r['private_source_sha'] in {BASELINE, FORMAL, source_map['publication_tooling_source']} or
                 (r['private_source_sha'] == REPRODUCIBILITY_SOURCE and
                  source_map.get('reproducibility_source') == REPRODUCIBILITY_SOURCE and
                  r['public_destination_path'] in REPRODUCIBILITY_FILES) or
                 (r['private_source_sha'] == source_map.get('reproducibility_tooling_source') and
                  r['public_destination_path'] in {'scripts/release/public_formal.py',
                                                  'tests/test_reproducibility_public.py'}) or
                 (r['private_source_sha'] == source_map.get('presentation_polish_source') and
                  r['public_destination_path'] in PRESENTATION_FILES) or
                 (r['private_source_sha'] == source_map.get('presentation_tooling_source') and
                  r['public_destination_path'] in {'scripts/release/public_formal.py',
                                                  'scripts/release/public_package.py',
                                                  'tests/test_presentation_polish.py'}) or
                 (r['private_source_sha'] == source_map.get('presentation_evidence_source') and
                  r['public_destination_path'] == PRESENTATION_QA) or
                 (r['private_source_sha'] == source_map.get('a3_tooling_source') and
                  r['public_destination_path'] in A3_TOOLING) or
                 (r['private_source_sha'] == source_map.get('a3_evidence_source') and
                  r['public_destination_path'] in A3_EVIDENCE) or
                 (r['private_source_sha'] == source_map.get('historical_projection_source') and
                  r['public_destination_path'] == 'formal/public-assurance/endpoint-component-original.json') or
                 (r['private_source_sha'] == source_map.get('report_source_commit') and
                  r['public_destination_path'] in {'manuscript/versions/medrxiv/final/ps4lr_formal_assurance_v1.pdf',
                                                  'formal/public-assurance/formal-report-review.json'}) or
                 (r['private_source_sha'] == source_map.get('package_tooling_source') and
                  r['public_destination_path'] in {'scripts/release/public_formal.py',
                    'scripts/release/public_package.py', 'GNUmakefile', 'PUBLIC_PACKAGE_STATUS.md',
                    'tests/test_public_package.py'})) and
                re.fullmatch('[0-9a-f]{64}', r['private_sha256']) and
                r['licence_class'] in {'MIT', 'CC-BY-4.0', 'AZ-PHEWAS-RESEARCH-USE-ONLY', 'THIRD-PARTY-NOTICES'} and
                r['release_eligibility'] == 'ELIGIBLE_FOR_REVIEWED_EXPORT_NOT_PUBLICATION_APPROVAL',
                'invalid source provenance/licence/eligibility')
        safe_path(r['private_source_path'])
        require(r['sha256'] == records[r['public_destination_path']]['sha256'], 'map/manifest hash differs')
        if r['transformation'] == 'identity':
            require(r['private_sha256'] == r['sha256'], 'identity export changed')
    for r in files + generated:
        content = read_bytes(root, r['path'])
        require(len(content) == r['bytes'] and digest(content) == r['sha256'], 'export hash differs: ' + r['path'])
        screen(r['path'], content)
        if r['path'].endswith('.docx'):
            with zipfile.ZipFile(root / r['path']) as archive:
                for name in archive.namelist():
                    if name.endswith(('.xml', '.rels')):
                        text = archive.read(name).decode()
                        require(not LOCAL.search(text) and not SECRET.search(text) and not SIGNED.search(text),
                                'private document metadata/link')
    screen('PUBLIC_RELEASE_MANIFEST.json', read_bytes(root, 'PUBLIC_RELEASE_MANIFEST.json'))
    if (root / '.git').exists():
        tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')[:-1]
        require(set(tracked) == set(paths), 'tracked publication tree differs')
    else:
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and
                  not set(p.relative_to(root).parts) & {'.pytest_cache', '__pycache__'}}
        require(actual == set(paths), 'publication archive tree differs')
    check_reproducibility(root)
    entries = check_registry(root)
    check_receipts(root, entries)
    return {'status': 'PUBLIC_FORMAL_INTEGRITY_PASS', 'files': len(paths), 'theorems': 51, 'definitions': 20,
            'formal_source': FORMAL, 'proof_reexecution': False, 'publication_approval': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    print(json.dumps(verify(parser.parse_args().repo), sort_keys=True))
