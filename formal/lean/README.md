# Local Lean Proof Home

This directory vendors the PS4-LR Lean validation subset needed for this
publication workspace to be self-contained.

It intentionally includes only the checked PS4-LR modules currently cited in
the manuscript-facing theorem cards.

Current checked module set (Packs A, B, C complete):

- `CarfProofs/Projects/PS4LR/Definitions.lean`
- `CarfProofs/Projects/PS4LR/NullBoundary.lean`
- `CarfProofs/Projects/PS4LR/MixedValidation.lean`
- `CarfProofs/Projects/PS4LR/DirectionalBias.lean`
- `CarfProofs/Projects/PS4LR/FixedBoundary.lean`
- `CarfProofs/Projects/PS4LR/RootProperties.lean`
- `CarfProofs/Projects/PS4LR/RootPropertiesCheck.lean`

No checked gaps remain for the theorem-backed publication pack.

Lean remains a formal validation layer here, not a source of derivation.
