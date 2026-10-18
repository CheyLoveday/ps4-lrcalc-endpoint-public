"""Publication compatibility negative controls; no restricted input acquisition."""
from copy import deepcopy
import json
import pytest
from scripts.release import caption_versions, publication_contract as c


def test_missing_historical_cache_fingerprint_is_recorded_not_invented():
    from pathlib import Path
    from scripts.pipeline.build_stage7_review import source_hash_paths, build_source_hashes
    missing=Path('formal/lean_olean_fingerprint.json')
    assert not missing.exists()
    paths=source_hash_paths(stage5_root=Path('runs/contract-check'),
        stage6_root=Path('runs/stage6-failure-atlas'),stage9_root=Path('runs/stage9-result-crosscheck'),
        controlled_vocab_path=Path('manuscript/controlled_vocabulary.md'),document_manifest={},
        clinical_source_path=Path('artifacts/source/manuscript_public_v1/clinical_consequences_summary.json'))
    assert missing in paths
    assert build_source_hashes([missing])[missing.as_posix()]=={'path':missing.as_posix(),'exists':False}


def test_frozen_projection_regenerates_from_attested_summary(repo_root):
    result=c.reconcile_decomposition(repo_root)
    assert result['original_rows']==6 and result['frozen_rows']==12
    assert result['shared_numeric_and_semantic_fields_unchanged']
    assert not result['restricted_data_computation_rerun']


@pytest.mark.parametrize('mutation',['count','unit','predicate','label','row'])
def test_semantic_projection_corruption_rejected(repo_root,monkeypatch,mutation):
    read=c.gate.read_bytes
    payload=json.loads(read(repo_root,c.TABLE))
    if mutation=='count':payload['rows'][0]['disagreements']+=1
    elif mutation=='unit':payload['rows'][0]['counting_unit']='wrong'
    elif mutation=='predicate':payload['rows'][0]['predicate']='wrong'
    elif mutation=='label':payload['rows'][0]['dominant_component']='wrong'
    else:payload['rows'].pop()
    raw=json.dumps(payload).encode()
    monkeypatch.setattr(c,'NEW_HASH',c.gate.digest(raw))
    monkeypatch.setattr(c.gate,'read_bytes',lambda root,path:raw if path==c.TABLE else read(root,path))
    with pytest.raises(ValueError):c.reconcile_decomposition(repo_root)


@pytest.mark.parametrize('path',list(caption_versions.CAPTIONS))
def test_caption_version_changes_rejected(repo_root,monkeypatch,path):
    read=c.gate.read_bytes
    monkeypatch.setattr(c.gate,'read_bytes',lambda root,name:read(root,name)+(b' ' if name==path else b''))
    with pytest.raises(ValueError):caption_versions.verify(repo_root)


@pytest.mark.parametrize('field,value',[('selection_policy','unknown'),('visibility_at_creation','public'),('schema_id','wrong')])
def test_arbitrary_export_contract_rejected(repo_root,field,value):
    manifest=json.loads((repo_root/'PUBLIC_RELEASE_MANIFEST.json').read_text())
    manifest[field]=value
    with pytest.raises(ValueError):c.verify_frozen_export(repo_root,manifest)


def test_curated_policy_never_bypasses_full_source_gate(repo_root,monkeypatch):
    manifest=json.loads((repo_root/'PUBLIC_RELEASE_MANIFEST.json').read_text())
    def reject(_root):raise ValueError('full gate negative control')
    monkeypatch.setattr(c.gate,'verify',reject)
    with pytest.raises(ValueError,match='full gate negative control'):c.verify_frozen_export(repo_root,manifest)
