"""Non-mutating three-PDF check; not the full scientific release gate."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.release import public_formal as gate
from scripts.validators.validate_medrxiv_pdf import validate_bundle
from scripts.validators.validate_preprint_pdf import validate_pdf

HOME = 'manuscript/versions/medrxiv/final/'
DOCUMENTS = {
    'main_manuscript.pdf': {'bytes': 2155552, 'pages': 21,
        'sha256': '7ad0de08b19399bde2d8983244d76b06ee27008f27b1b3084a3092f29d71b3cd'},
    'supplementary_material.pdf': {'bytes': 2098992, 'pages': 34,
        'sha256': 'd61fd3c9d5ee4c2cf3019c2bee0cdea88f8a2653da51809442fd53ea7b4a9464'},
    'ps4lr_formal_assurance_v1.pdf': {'bytes': 260098, 'pages': 22,
        'sha256': '4dd778291935f1d75b7a59557760fb3d0546282a2c8ec8d103a985dc40b90094'},
}


def check_identities(root):
    presentation = gate.presentation_documents(root)
    documents = {name: dict(row) for name, row in DOCUMENTS.items()}
    if presentation:
        documents['supplementary_material.pdf'] = presentation[HOME + 'supplementary_material.pdf']
    for name, record in documents.items():
        raw = gate.read_bytes(root, HOME + name)
        gate.require(len(raw) == record['bytes'] and gate.digest(raw) == record['sha256'], 'PDF identity differs')
    review = gate.read_json(root, 'formal/public-assurance/formal-report-review.json')
    gate.require(review['pdf'] == {'path': HOME + 'ps4lr_formal_assurance_v1.pdf',
        **{k: DOCUMENTS['ps4lr_formal_assurance_v1.pdf'][k] for k in ('bytes', 'sha256')}}, 'report review PDF differs')
    gate.require(review['author_approval'] is False and review['independent_human_review'] is False,
                 'false report approval')
    gate.require([p['page'] for p in review['pages']] == list(range(1, 23)) and
                 all(p['result'] == 'PASS' for p in review['pages']), 'incomplete P1 page review')
    return {'status': 'EXACT_THREE_PDF_IDENTITIES_PASS', 'documents': documents,
            'report_page_review': 'A3_DERIVATIVE_ALL_PAGES_AND_P1_RASTER_IDENTITY_CHECKED', 'author_approval': False}


def verify(root):
    identities = check_identities(root)
    pair = validate_bundle(root / HOME / 'main_manuscript.pdf', root / HOME / 'supplementary_material.pdf')
    formal = validate_pdf(root / HOME / 'ps4lr_formal_assurance_v1.pdf',
        expected_title='Formal-assurance report v1', expected_author='Codex',
        required_headings=('Scope and conclusion',))
    reports = [pair['main_pdf'], pair['supplement_pdf'], formal]
    gate.require(all(report['pages'] == identities['documents'][name]['pages'] for name, report in zip(identities['documents'], reports)),
                 'PDF page count differs')
    failures = pair['hard_fail_count'] + formal['hard_fail_count']
    return {'schema_id': 'ps4lr_public_package_check_v1', 'status': 'PASS' if not failures else 'FAIL',
            'hard_fail_count': failures, 'identities': identities, 'original_pair': pair,
            'formal_report': formal, 'full_release_gate': 'SEPARATE_REQUIRED_CHECK',
            'author_approval': False, 'publication_approval': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = verify(args.repo.resolve())
    text = json.dumps(result, sort_keys=True, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True); args.out.write_text(text + '\n')
    print(text)
    raise SystemExit(0 if result['status'] == 'PASS' else 1)
