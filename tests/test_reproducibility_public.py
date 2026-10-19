"""Exact reproducibility projection must reject unauthorised drift."""
import pytest
from scripts.release import public_formal as gate


def test_exact_reproducibility_projection():
    from pathlib import Path
    gate.check_reproducibility(Path(__file__).resolve().parents[1])


def test_rebased_reproducibility_hash_rejected(tmp_path):
    from pathlib import Path
    source = Path(__file__).resolve().parents[1]
    for path in gate.REPRODUCIBILITY_FILES:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((source / path).read_bytes())
    path = tmp_path / 'release/reproducibility/regeneration-contract.json'
    path.write_text(path.read_text().replace('NOT_ESTABLISHED', 'COMPLETE'))
    with pytest.raises(ValueError, match='reviewed reproducibility material differs'):
        gate.check_reproducibility(tmp_path)
