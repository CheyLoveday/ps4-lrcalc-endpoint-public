"""A3 frozen-publication identity and representation reconciliation.

No restricted-data replay and no mutation of the original private attestation.
"""
from __future__ import annotations

import json
from pathlib import Path

from scripts.release import public_formal as gate

POLICIES = {
    'standalone-final-paper-and-F6/P0-v1',
    'standalone-final-paper-F6-P1-report-P2-integration-v1',
    'standalone-frozen-paper-F6-A3-publication-v1',
}
TABLE = 'runs/stage9-manuscript-checks/tables/endpoint_component_decomposition.json'
ENDPOINT = 'runs/stage8-panel32/audit/endpoint_decomposition.json'
ORIGINAL = 'formal/public-assurance/endpoint-component-original.json'
OLD_HASH = '2238a5ce7e1e560821900bbb94cdbaab7b5a6ad38316c98bc84bbaadc9ca7e4f'
NEW_HASH = 'ebbc15edf1d6d424b8e73244f1b6ac526dc0afca9ce7032477efe0e69544cb3a'
ENDPOINT_HASH = '73154cb83325e3571567327412c1ac9ea0752fb3cd4b227698a86bc458a5c67e'
PRIVATE_SOURCE = 'af2f568a143b8a1c6298ad53e96effddc535ba9a'


def verify_frozen_export(root, manifest):
    gate.require(manifest.get('schema_id')=='ps4_lrcalc_public_export_manifest_v1' and
        manifest.get('visibility_at_creation')=='private' and manifest.get('selection_policy') in POLICIES,
        'unsupported curated publication policy')
    return gate.verify(root)


def reconcile_decomposition(root):
    from scripts.pipeline.stage9b_manuscript_checks import build_decomposition_rows, component_display
    old_raw, new_raw, endpoint_raw = [gate.read_bytes(root, p) for p in (ORIGINAL,TABLE,ENDPOINT)]
    gate.require([gate.digest(b) for b in (old_raw,new_raw,endpoint_raw)] ==
                 [OLD_HASH,NEW_HASH,ENDPOINT_HASH], 'reconciliation input identity differs')
    old, new, endpoint = map(gate.loads, (old_raw,new_raw,endpoint_raw))
    gate.require({k:v for k,v in old.items() if k!='rows'} ==
                 {k:v for k,v in new.items() if k!='rows'}, 'projection contract changed')
    regenerated = build_decomposition_rows(endpoint)
    gate.require(regenerated==new['rows'], 'frozen projection is not reproduced from attested endpoint summary')
    key = lambda r:(r['source_analysis_level'],r['source_policy'])
    old_rows, new_rows = [{key(r):r for r in item['rows']} for item in (old,new)]
    gate.require(len(old_rows)==len(old['rows'])==6 and len(new_rows)==len(new['rows'])==12,
                 'projection row coverage')
    gate.require(set(old_rows)<=set(new_rows), 'old projection row dropped')
    label_changes=[]
    for index, row in old_rows.items():
        target=new_rows[index]
        gate.require({k:v for k,v in row.items() if k!='dominant_component'} ==
                     {k:v for k,v in target.items() if k!='dominant_component'},
                     'shared projection numeric/semantic field changed')
        gate.require(target['dominant_component']==component_display(target['target_component'],target['comparator_component']),
                     'frozen label is not the reviewed mixed-component convention')
        if row['dominant_component']!=target['dominant_component']:
            label_changes.append({'analysis_level':index[0],'policy':index[1],
                'old':row['dominant_component'],'frozen':target['dominant_component']})
    added=set(new_rows)-set(old_rows)
    gate.require(added=={('class_burden','MLE'),('class_burden','MLE_CI_lower'),
        ('class_burden','MLE_x0.5'),('class_burden','MLE_x2'),
        ('variant_level','MLE_CI_lower'),('variant_level','MLE_x0.5')}, 'unreviewed added projection row')
    gate.require(len(label_changes)==4 and all(r['identity_failures']==0 and r['stored_value_mismatches']==0 and
        r['disagreements']==r['target_component']+r['comparator_component'] for r in regenerated),
        'projection validation/count identity')
    return {'status':'PASS_REPRESENTATION_RECONCILIATION','original_sha256':OLD_HASH,
        'frozen_sha256':NEW_HASH,'attested_endpoint_sha256':ENDPOINT_HASH,
        'original_rows':6,'frozen_rows':12,'added_rows':[list(k) for k in sorted(added)],
        'label_changes':label_changes,'shared_numeric_and_semantic_fields_unchanged':True,
        'producer':'scripts.pipeline.stage9b_manuscript_checks.build_decomposition_rows',
        'restricted_data_computation_rerun':False,'original_attestation_modified':False}


def public_provenance(root):
    from scripts.validators.empirical_provenance import PUBLIC_ARTIFACTS
    root=Path(root).resolve()
    verify_frozen_export(root,gate.read_json(root,'PUBLIC_RELEASE_MANIFEST.json'))
    attestation_path='runs/stage8-panel32/audit/empirical_provenance_private.json'
    raw=gate.read_bytes(root,attestation_path);attestation=gate.loads(raw)
    gate.require(attestation.get('profile')=='private' and attestation.get('status')=='PASS' and
                 attestation.get('source_commit')==PRIVATE_SOURCE and attestation.get('hard_failures')==[],
                 'original private attestation is not the qualified historical source')
    applicability=gate.read_json(root,'formal/public-assurance/historical-provenance-applicability.json')
    gate.require(applicability['status']=='PASS_HISTORICAL_APPLICABILITY' and
        applicability['historical_source']==PRIVATE_SOURCE and
        applicability['frozen_paper_source']==gate.BASELINE and
        applicability['historical_attestation']['sha256']==gate.digest(raw) and
        applicability['historical_verified_input_count']==attestation['verified_input_count']==43 and
        applicability['fresh_private_replay'] is False and
        applicability['restricted_data_computation_rerun'] is False and
        len(applicability['unchanged_producer_inputs'])==3 and
        all(r['historical_and_frozen_source_identical'] is True for r in applicability['unchanged_producer_inputs']),
        'historical private producer/input applicability differs')
    expected=attestation['public_artifact_bindings'];bindings={}
    reconciliation=reconcile_decomposition(root)
    for path in PUBLIC_ARTIFACTS:
        content=gate.read_bytes(root,path);actual=gate.digest(content)
        if path==TABLE:
            gate.require(expected[path]['sha256']==OLD_HASH and actual==NEW_HASH,'table reconciliation authority')
        else:
            gate.require(expected[path]['sha256']==actual and expected[path]['bytes']==len(content),
                         'unreconciled public aggregate differs from private attestation: '+path)
        bindings[path]={'bytes':len(content),'sha256':actual}
    policy=gate.read_bytes(root,'config/stage8/scoring_policies.yaml')
    gate.require(gate.digest(policy)==attestation['configuration']['scoring_policies']['sha256'],
                 'scoring policy differs from private attestation')
    return {'schema_id':'ps4lr_a3_frozen_empirical_provenance_v1','profile':'frozen-public-A3',
        'status':'PASS','historical_private_attestation':{'path':attestation_path,'sha256':gate.digest(raw)},
        'historical_private_source':PRIVATE_SOURCE,'released_aggregate_bindings':bindings,
        'historical_applicability':applicability,
        'representation_reconciliation':reconciliation,'hard_failures':[],
        'private_restricted_replay':'HISTORICAL_ONLY_NOT_RERUN',
        'restricted_data_computation_rerun':False,'author_approval':False}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--repo',type=Path,default=Path.cwd())
    parser.add_argument('--out',type=Path);args=parser.parse_args()
    result=public_provenance(args.repo)
    text=json.dumps(result,sort_keys=True,indent=2)
    if args.out:args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(text+'\n')
    print(text)
