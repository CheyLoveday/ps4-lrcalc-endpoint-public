"""Presentation-derivative rejection controls; no scientific execution."""
import json
from pathlib import Path
import pytest
from scripts.release import public_formal as gate

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def package(tmp_path):
    p=tmp_path/gate.PRESENTATION_QA;p.parent.mkdir(parents=True);p.write_bytes((ROOT/gate.PRESENTATION_QA).read_bytes())
    for name in gate.PRESENTATION_DOCUMENTS:
        p=tmp_path/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/name).read_bytes())
    return tmp_path

def test_exact_reviewed_derivative_accepted(package):
    assert gate.presentation_documents(package)==gate.PRESENTATION_DOCUMENTS

def test_original_baseline_route_retained(tmp_path):
    assert gate.presentation_documents(tmp_path)=={}

@pytest.mark.parametrize('name',list(gate.PRESENTATION_DOCUMENTS))
def test_changed_reviewed_document_rejected(package,name):
    p=package/name;p.write_bytes(p.read_bytes()+b'changed')
    with pytest.raises(ValueError,match='reviewed presentation document differs'):gate.presentation_documents(package)

@pytest.mark.parametrize('key,value',[('author_approval',True),('publication_approval',True),('status','RELEASED')])
def test_rebased_receipt_cannot_forge_qualification(package,key,value):
    p=package/gate.PRESENTATION_QA;x=json.loads(p.read_text());x[key]=value;p.write_text(json.dumps(x))
    with pytest.raises(ValueError,match='presentation qualification differs'):gate.presentation_documents(package)

def test_rebased_document_and_qualification_rejected(package):
    name=next(iter(gate.PRESENTATION_DOCUMENTS));p=package/name;p.write_bytes(b'rebased')
    q=package/gate.PRESENTATION_QA;x=json.loads(q.read_text());x['documents'][name]['sha256']=gate.digest(p.read_bytes());x['documents'][name]['bytes']=p.stat().st_size;q.write_text(json.dumps(x))
    with pytest.raises(ValueError,match='presentation qualification differs'):gate.presentation_documents(package)
