# Formal Proof Home Reproducibility

## Local Lean proof home

For this publication workspace, `formal/lean/` is the local Lean proof home.
The proof home is a validation layer only: analytical derivations are written
and reviewed outside Lean, then the finalized algebraic statements are checked
against this local Lean tree.

The source fingerprint manifest `formal/lean_fingerprint.json` pins the Lean
source state used by `make reproduce`. The compiled-artifact manifest
`formal/lean_olean_fingerprint.json` is reserved for the explicit proof rebuild
gate. The analytical package cites theorem names from this local proof home and
validates them via `scripts.validators.proof_reference_check` in the repository
pipeline.

## Rebuild Lean proofs from source

From repository root:

```bash
cd formal/lean
lake build
cd -
```

This compiles the local Lean proof home and refreshes `(.lake/build)` artifacts.

## Verify Lean fingerprints

After rebuilding:

```bash
uv run python -m scripts.validators.verify_lean_fingerprint \
  --proof-home formal/lean \
  --manifest formal/lean_fingerprint.json \
  --olean-manifest formal/lean_olean_fingerprint.json \
  --check-olean
```

This compiled-artifact check is strict about non-empty `.olean` manifests. It
fails if `lake build` has not produced local artifacts or if the pinned
`formal/lean_olean_fingerprint.json` file is empty.

For source-only integrity checking, which is what the default release package
uses unless proof rebuilds are explicitly requested:

```bash
uv run python -m scripts.validators.verify_lean_fingerprint \
  --proof-home formal/lean \
  --manifest formal/lean_fingerprint.json
```

For local refresh of manifests:

```bash
uv run python -m scripts.validators.verify_lean_fingerprint \
  --proof-home formal/lean \
  --manifest formal/lean_fingerprint.json \
  --olean-manifest formal/lean_olean_fingerprint.json \
  --generate-manifest
```

## Notes

- The full pipeline default path uses frozen proof fingerprints and does not rebuild
  Lean unless `PROOFS=1` is set.
- `make reproduce-full` sets `PROOFS=1` for the pipeline stage.
- `make verify-integrity` checks the frozen sweep and Lean source fingerprint.
  Use `make rebuild-proofs FORCE=1` for compiled `.olean` assurance.
