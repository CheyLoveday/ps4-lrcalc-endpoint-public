"""Publication-facing negative controls; no scientific rebuild or PDF editing."""
from copy import deepcopy
import hashlib

import pytest

from scripts.release import public_package as package


def test_frozen_three_pdf_names_and_pages():
    assert [r['pages'] for r in package.DOCUMENTS.values()] == [21, 34, 22]
    assert set(package.DOCUMENTS) == {'main_manuscript.pdf', 'supplementary_material.pdf', 'ps4lr_formal_assurance_v1.pdf'}


@pytest.mark.parametrize('mutation', ['bytes', 'hash', 'missing-page', 'duplicate-page', 'failed-page', 'author', 'independent'])
def test_bad_document_or_review_identity_rejected(monkeypatch, mutation):
    records = {'x': {'bytes': 2, 'pages': 22, 'sha256': hashlib.sha256(b'{}').hexdigest()}}
    review = {'pdf': {'path': package.HOME + 'ps4lr_formal_assurance_v1.pdf',
        'bytes': 2, 'sha256': records['x']['sha256']}, 'author_approval': False,
        'independent_human_review': False, 'pages': [{'page': i, 'result': 'PASS'} for i in range(1,23)]}
    records['ps4lr_formal_assurance_v1.pdf'] = records.pop('x')
    if mutation == 'bytes': records['ps4lr_formal_assurance_v1.pdf']['bytes'] = 3
    elif mutation == 'hash': records['ps4lr_formal_assurance_v1.pdf']['sha256'] = '0' * 64
    elif mutation == 'missing-page': review['pages'].pop()
    elif mutation == 'duplicate-page': review['pages'][1]['page'] = 1
    elif mutation == 'failed-page': review['pages'][0]['result'] = 'NOT_RUN'
    elif mutation == 'author': review['author_approval'] = True
    elif mutation == 'independent': review['independent_human_review'] = True
    monkeypatch.setattr(package, 'DOCUMENTS', deepcopy(records))
    monkeypatch.setattr(package.gate, 'read_bytes', lambda *args: b'{}')
    monkeypatch.setattr(package.gate, 'read_json', lambda *args: review)
    with pytest.raises(ValueError):
        package.check_identities(None)
