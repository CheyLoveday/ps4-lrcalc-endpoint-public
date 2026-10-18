"""Frozen publication-version identity, not cross-version scientific equality."""
from scripts.release import public_formal as gate

CAPTIONS = {
    'manuscript/figure_captions.md': 'c7982f9e497bf14d59df59fe63b2dafb9255dd23fec87d4a5eebca50ebc40862',
    'manuscript/versions/jce/figure_captions.md': '46004eeeb3eae4978e893818c6fc5df0a6ff16bc049dfeca2405fa88f0616c59',
}


def verify(root):
    for path, expected in CAPTIONS.items():
        gate.require(gate.digest(gate.read_bytes(root, path)) == expected,
                     'frozen version caption differs: ' + path)
    return {'status': 'PASS', 'selected_version': 'medrxiv',
            'jce': 'HISTORICAL_FROZEN_NOT_SELECTED', 'identities': CAPTIONS}
