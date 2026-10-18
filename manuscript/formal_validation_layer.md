# Formal Validation Layer Wording

## One-line methods sentence

We derived the mathematics independently and used Lean 4 with mathlib only as
a formal validation layer to machine-check the finalized theorem statements and
proofs under explicit assumptions.

## Methods paragraph

All algebraic results reported in this study were derived independently using
conventional mathematical reasoning. Lean 4 was not used to search for,
discover, or generate these derivations. Instead, we encoded the finalized
claims, assumptions, and proofs in Lean 4 and used the prover as a formal
validation layer. In Lean, tactics are an automation interface for
constructing proof terms, but correctness is determined only by checking those
terms in Lean’s trusted kernel. The formalization was organized as a Lake
project with pinned dependencies, and the resulting checked theorems are
provided as a reproducible evidence pack aligned to the manuscript claims.

## Supplement wording

The Lean development accompanies the manuscript as a machine-checkable
validation layer. Its purpose is to formalize and verify the final theorem
statements and proofs under explicit assumptions, thereby reducing ambiguity in
algebraic manipulation and assumption handling. It should not be interpreted as
the source of derivation; all mathematical arguments were obtained
independently and only subsequently encoded in Lean.

## Citation stack

Use only official or primary Lean sources in the manuscript:

- Lean 4 system paper for Lean itself
- mathlib paper for the library
- Lean language reference for kernel, tactics, Lake, and implementation facts
- Theorem Proving in Lean 4 for readable workflow exposition
- archived proof repository commit or DOI for the exact formalization used

Do not cite third-party commentary pages for how Lean works. Mention
`leanchecker` only if it is actually used.
