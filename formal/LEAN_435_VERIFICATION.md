# Lean 4.35 verification

The checked proof home uses Lean 4.35.0 and Mathlib
`56a005855ea17e0b0958f73ec801ae140b0a1679`. The
[claim registry](claims.yaml), [declaration inventory](migration435/declarations.json)
and [source fingerprint](migration435/source-fingerprint.json) record the checked
selection.

The retained six-checker run passed for 32 modules, 124 theorem targets and
43 protected ordinary definitions. The protected comparison covers two
state types and seven constructors separately. The remote replay passed
through `leanchecker`, `leanchecker-paranoid`, `lean4lean`, `nanoda`,
`con-leche` and `con-ron`. Each checker exited zero. Dependency coverage,
the strict axiom audit, protected comparison and offline receipt inspection
passed. The worker was terminated and cleanup confirmed. The service
record has verification `PASS` and service assurance `INCOMPLETE`.

The mathematical scope covers cutoff and score identities, admissible root
properties, exact root and score certificates, the integer beta-binomial
bridge and finite probability partitions. Every theorem retains its stated
hypotheses. Empirical results are supported by the numerical workflow and
reconciliation evidence. The 22-page historical formal appendix records an
earlier proof selection. The November release manifest binds the current
proof source and retained records by hash. [Release record](../release/medrxiv/NOVEMBER_RELEASE.md)
