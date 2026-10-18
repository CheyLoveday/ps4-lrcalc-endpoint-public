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
- `CarfProofs/Projects/PS4LR/FixedBoundaryReal.lean`
- `CarfProofs/Projects/PS4LR/AnchorRecovery.lean`
- `CarfProofs/Projects/PS4LR/RootCertificate.lean`
- `CarfProofs/Projects/PS4LR/FiniteBinomial.lean`

These modules contain the conditional algebraic subset and separate appendix extensions.
The stable claim registry is `../claims.yaml`; `AxiomAudit.lean` captures
dependencies for all 34 named declarations. `CertificateFixtures.lean` checks
finite agreement with the Python checker. The aggregate
`CarfProofs/Projects/PS4LR.lean` imports every publication theorem module.

Numbered human proofs and finite implementation conformance now accompany the
registry. They do not prove global floating-point correctness or statistical
calibration. Author review, integration and release qualification remain distinct.
The full statistical analysis is not certified by this module inventory.

Lean remains a formal validation layer here, not a source of derivation.
