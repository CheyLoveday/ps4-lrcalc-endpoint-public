---
label: problem
---

What makes this refutation reproducible and auditable rather than just another algebra-heavy disagreement in prose?

The workflow needs to show that the same thesis survives across distinct evidence layers without conflating them: human derivation, formal validation, and simulation stress testing each do different jobs.

---
label: method
---

Three evidence layers, kept distinct:

| Layer | Role | Tool |
|-------|------|------|
| Derivation | Independent human mathematics | Pen and paper |
| Formal validation | Machine-check finalized theorems and proofs | Lean 4 + Mathlib |
| Simulation stress test | Empirical decision-threshold consequences | Python (scipy, numpy, pandas) |

Lean 4 is used as a post-hoc formal validation layer. All algebraic results were derived independently. Lean was not used to search for, discover, or generate derivations. The formalisation is a Lake project with pinned dependencies.

---
label: result
---

**Theorem crosswalk** (loaded from `runs/contract-check/inputs/formal/theorem_crosswalk.json`; rendered automatically by the pipeline).

The evidence stack is intentionally asymmetric:

- Human mathematics supplies the derivation and interpretation.
- Lean 4 machine-checks the finalized theorem statements and proofs under explicit assumptions.
- Simulation quantifies where the structural error translates into LR distortion, tier drift, neutral-boundary-side harm, and replicate-level divergence.

Each layer is therefore corroborative rather than substitutive. The simulations do not prove the algebra, and the Lean-checked formal validation does not replace the empirical burden analysis.

---
label: discussion
---

This separation matters for publication safety. It keeps the analysis from overstating what Lean contributes, while still using formal verification where it is strongest: precise algebraic claims under explicit assumptions. It also keeps the simulation layer honest: the sweep and targeted replicate panels are not being asked to discover the flaw, only to show its practical footprint.

As a result, the walkthrough can be read from top to bottom as a single scientific argument. Each chunk has a local problem, method, result, and discussion, but the validation stack explains why the whole document hangs together as one evidence pack rather than a pile of disconnected checks.
