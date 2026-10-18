"""A3 frozen-publication qualification; not the legacy private full rebuild.

Run in a disposable clone. Rebuild only the default public frozen-input DAG.
No acquisition, restricted-row rebuild, sweep promotion, PDF regeneration or
author/publication approval. Every required failed command is retained.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import yaml

from scripts.release import public_formal as gate
from scripts.validators import release_candidate_check as legacy


def qualify(root, out):
    root, out = root.resolve(), out.resolve()
    gate.require(root != out and root not in out.parents, 'qualification evidence must be outside clone')
    out.mkdir(parents=True, exist_ok=True)
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root).decode().strip()
    gate.require(not git('status', '--porcelain'), 'qualification clone dirty')
    before = gate.verify(root)
    inventory = legacy.frozen_publication_inventory(root)
    environment = os.environ.copy()
    environment.update(UV_FROZEN='1', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(root),
        MPLCONFIGDIR=str(out/'cache/matplotlib'), XDG_CACHE_HOME=str(out/'cache/xdg'),
        IPYTHONDIR=str(out/'cache/ipython'))
    profile = out/'native-scheduler'; profile.mkdir(exist_ok=True)
    (profile/'config.yaml').write_text('scheduler: greedy\n')
    environment['SNAKEMAKE_PROFILE'] = str(profile)
    records, failures = [], []
    def run(label, command):
        started = time.monotonic()
        try:
            p = subprocess.run(command, cwd=root, env=environment, capture_output=True, text=True, timeout=900)
            code, stdout, stderr = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired as exc:
            code = 124
            stdout = (exc.stdout or b'').decode() if isinstance(exc.stdout, bytes) else (exc.stdout or '')
            stderr = (exc.stderr or b'').decode() if isinstance(exc.stderr, bytes) else (exc.stderr or '')
        raw = (stdout+'\n--- STDERR ---\n'+stderr).encode()
        (out/(label+'.log')).write_bytes(raw)
        row = {'label':label, 'command':command, 'exit_code':code,
               'duration_seconds':round(time.monotonic()-started,3),
               'log':{'path':label+'.log','bytes':len(raw),'sha256':gate.digest(raw)}}
        records.append(row)
        if code: failures.append('required command failed: '+label)
        (out/'progress.json').write_text(json.dumps(records,indent=2)+'\n')
        print(json.dumps(row),flush=True)
    pdfhome = root/'manuscript/versions/medrxiv/final'
    commands = legacy.command_plan('public',pdf_main=pdfhome/'main_manuscript.pdf',
        pdf_supplement=pdfhome/'supplementary_material.pdf',temp_root=out,frozen_publication_assets=True)
    for label, command in commands:
        if label == 'public_empirical_provenance':
            command = [sys.executable,'-m','scripts.release.publication_contract',
                       '--repo','.', '--out',str(out/'empirical_provenance_A3.json')]
        run(label, command)
    run('three_pdf_identities_and_strict_checks',[sys.executable,'-m','scripts.release.public_package',
        '--repo','.', '--out',str(out/'three_pdf_check.json')])
    run('regression_tests',[sys.executable,'-m','pytest','tests/','-q','-ra',
        '-p','scripts.validators.pytest_release_plugin','--release-skip-report',str(out/'pytest_skips.json'),
        '--junitxml='+str(out/'pytest.xml')])
    skips, skip_failures = legacy.expected_skip_failures(report_path=out/'pytest_skips.json',
        expected_path=root/'config/release_expected_skips.yaml',profile='public')
    failures.extend(skip_failures)
    expected = yaml.safe_load((root/'config/release_expected_skips.yaml').read_text())['public']
    if {r['nodeid'] for r in skips} != {r['nodeid'] for r in expected}:
        failures.append('observed skips do not exactly equal unchanged public skip policy')
    failures.extend(legacy.frozen_table_failures(root,out/'frozen_manuscript_checks',inventory))
    after = gate.verify(root)
    if after != before or legacy.frozen_publication_inventory(root) != inventory or git('status','--porcelain'):
        failures.append('publication tracked/frozen tree changed during qualification')
    metadata='manuscript/versions/medrxiv/submission_metadata.md'
    if gate.digest(gate.read_bytes(root,metadata)) != '1d57388356926f153c9ba358c1e4b56efc7af8f9fa1768217905e4d5f671948e':
        failures.append('frozen submission metadata differs')
    result = {'schema_id':'ps4lr_frozen_p2_A3_v1','status':'P2_A3_QUALIFIED' if not failures else 'NOT_QUALIFIED',
        'observed_at':datetime.now(timezone.utc).isoformat(),'public_source_commit':git('rev-parse','HEAD'),
        'source_integrity':after,'commands':records,'pytest_skips':skips,
        'regression_counts':json.loads((out/'pytest_skips.json').read_text())['counts'],
        'hard_failures':failures,'legacy_full_private_target':'NOT_RUN',
        'private_provenance':'HISTORICAL_ATTESTATION_AND_A3_RECONCILIATION_NOT_FRESH_RESTRICTED_REPLAY',
        'restricted_data_computation_rerun':False,'kernel_reexecution':False,
        'paper_and_locked_statements_changed':False,'author_approval':False,'publication_approval':False}
    (out/'qualification.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,default=Path.cwd())
    p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    result=qualify(args.repo,args.out)
    print(json.dumps({'status':result['status'],'hard_failures':result['hard_failures']}))
    raise SystemExit(0 if result['status']=='P2_A3_QUALIFIED' else 1)
