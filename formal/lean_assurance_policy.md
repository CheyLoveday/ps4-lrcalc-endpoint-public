# Standing Lean policy for statistical work and papers

## 1. Core rule

**Lean certifies precisely stated mathematical claims. It does not certify a paper, statistical package, numerical result, dataset, or scientific conclusion as a whole unless each required link has separately been formalised and checked.**

Every project should maintain four distinct assurance layers:

\[
\boxed{
\text{mathematical theorem}
\rightarrow
\text{certificate/checker soundness}
\rightarrow
\text{implementation conformance}
\rightarrow
\text{release-artifact verification}
}
\]

Empirical evidence sits beside this chain, not inside it:

\[
\boxed{
\text{simulations, benchmarks, numerical experiments and case studies}
\neq
\text{formal proof}
}
\]

These layers must never be collapsed into a single phrase such as “Lean-verified package”.

---

# 2. What Lean can realistically check

## 2.1 Exact statistical mathematics

Lean is well suited to proving:

- finite sample spaces and probability-mass normalisation;
- exact distributions;
- conditional and unconditional null models;
- likelihood and score identities;
- algebraic identities;
- monotonicity and convexity;
- existence and uniqueness of estimators or roots;
- exact p-value validity;
- super-uniformity;
- test-size control;
- confidence-set inversion;
- coverage theorems;
- interval containment;
- boundary and structural cases;
- symmetry and reciprocity;
- finite combinatorial identities;
- topology of accepted and rejected sets;
- correctness of exact-arithmetic certificate checkers;
- soundness of interval, Bernstein, Sturm, subresultant or rational-enclosure arguments.

For ExactCIs, the mathematically load-bearing targets are typically:

1. the finite probability model;
2. the test statistic or ordering;
3. exact p-value validity;
4. inversion into a confidence set;
5. coverage;
6. structural endpoints;
7. algorithmic certificate soundness;
8. implementation correspondence.

## 2.2 Approximate methods

Lean can prove exact facts about an approximate method, including:

- discriminant identities;
- restricted likelihood roots;
- feasibility;
- root uniqueness;
- monotonicity;
- branch disjointness;
- endpoint ordering;
- algebraic equivalence of formulas.

It cannot convert an approximate method into an exact-coverage method merely by formalising its formula.

The publication must distinguish:

```text
formally proved algebraic and root properties
```

from:

```text
exact finite-sample coverage
```

unless the latter has actually been proved.

## 2.3 Numerical algorithms

For numerical work, the strongest practical route is usually a **certifying algorithm**:

```text
untrusted Python/R/C++ search
    ↓ emits
small exact certificate
    ↓ checked by
Lean-proved checker
    ↓ yields
mathematical conclusion
```

The search code need not itself be formally verified. The certificate checker and its inference theorem must be.

Examples:

- rational interval containing a root;
- Sturm-chain certificate;
- Bernstein-sign certificate;
- exact mask-comparison certificate;
- finite enumeration digest plus replayable witnesses;
- inner/outer confidence-set enclosure.

This is normally more tractable than formally verifying a full numerical optimisation engine.

## 2.4 Floating-point computation

A theorem over real or rational numbers does **not** automatically verify binary64 code.

Floating-point assurance requires one of:

1. formal IEEE-754 semantics;
2. directed interval arithmetic with proved containment;
3. exact rational or integer replay;
4. a proved certificate checker independent of the floating search;
5. a separately justified source-to-theorem error bound.

The paper should not say:

> The implementation is formally verified.

when Lean proves only the corresponding real-valued mathematics.

The correct statement is:

> The mathematical algorithm is formally verified; the production implementation is tested against the formal specification.

unless implementation correspondence has also been established.

## 2.5 Empirical work

Lean cannot by itself establish:

- that the data are accurate;
- that the sampling design was appropriate;
- that a model is scientifically realistic;
- that an experiment was adequately powered;
- that a literature claim is novel;
- that a result generalises beyond the stated model;
- that simulation results reflect the intended code;
- that an external library behaved correctly.

Lean can verify computations over frozen data or summaries, but the provenance and interpretation of those data remain separate obligations.

---

# 3. Mandatory assurance vocabulary

Each formal claim should have an explicit status.

| Status | Meaning |
|---|---|
| `SPECIFIED` | A precise theorem statement or contract exists. |
| `PAPER_PROVED` | A conventional mathematical proof has been written and reviewed. |
| `LEAN_STATED` | The statement exists in Lean but is not yet proved. |
| `LEAN_PROVED` | The declaration compiles without `sorry`, `admit`, project axioms or placeholders. |
| `AXIOM_AUDITED` | `#print axioms` or an equivalent audit records the dependencies. |
| `MODEL_INSTANTIATED` | An abstract theorem has been connected to the actual statistical model. |
| `CHECKER_SOUND` | A concrete certificate checker has a proved inference theorem. |
| `IMPLEMENTATION_MAPPED` | Production functions, branches and assumptions are mapped to the formal specification. |
| `ARTIFACT_VERIFIED` | The released wheel, package, executable or archive was rebuilt and validated from the pinned source. |

A theorem should not be presented as release-complete merely because it is `LEAN_PROVED`.

For most statistical release claims, the required chain is:

```text
LEAN_PROVED
+ AXIOM_AUDITED
+ MODEL_INSTANTIATED
+ IMPLEMENTATION_MAPPED
```

For a certificate-driven method:

```text
LEAN_PROVED
+ AXIOM_AUDITED
+ CHECKER_SOUND
+ IMPLEMENTATION_MAPPED
```

For a published software release:

```text
all of the above
+ ARTIFACT_VERIFIED
```

---

# 4. What “Lean-checked” is allowed to mean

## Acceptable wording

### Theorem level

> Theorem 4.2 was machine-checked in Lean.

### Defined collection of results

> The mathematical results listed in Table S3 were machine-checked in Lean.

### Checker level

> Lean proves that every certificate accepted by the checker implies the stated interval-containment result.

### Implementation level

> The production implementation was tested for conformance against the formally specified checker.

### Full end-to-end level

Only when genuinely established:

> The mathematical theorem, certificate checker, implementation correspondence and released artefact were independently verified.

## Wording to avoid

Do not say:

- “the paper was verified in Lean”;
- “the package is formally verified”;
- “Lean proves the simulations are correct”;
- “Lean proves the method has coverage” when only a score identity was formalised;
- “140 theorems proved” without classifying definitions, reflexive lemmas, abstract theorems and concrete statistical results;
- “no axioms” when standard Lean/Mathlib axioms remain;
- “implementation verified” when only the real-valued specification was proved.

---

# 5. Organising principles for the formal mathematics

## 5.1 One canonical formal tree

Each repository should have one authoritative Lean package:

```text
formal/
```

Do not retain multiple active Lean trees with overlapping claims.

Historical proof trees may remain temporarily under:

```text
archive/
migration_sources/
_dev/
```

but they should be marked read-only and removed from the active build after migration.

The canonical source must be obvious from the repository root.

## 5.2 Organise by mathematical dependency, not paper order

Recommended structure:

```text
formal/
├── lakefile.toml
├── lean-toolchain
├── lake-manifest.json
├── ExactProject.lean
├── ExactProject/
│   ├── Foundations/
│   │   ├── FiniteProbability.lean
│   │   ├── Combinatorics.lean
│   │   ├── Intervals.lean
│   │   └── Polynomials.lean
│   ├── Models/
│   │   ├── Table2x2.lean
│   │   ├── FNCH.lean
│   │   └── ProductBinomial.lean
│   ├── Methods/
│   │   ├── Fisher.lean
│   │   ├── Boschloo.lean
│   │   ├── ScoreRR.lean
│   │   └── ConditionalOrdered.lean
│   ├── Inference/
│   │   ├── PValueValidity.lean
│   │   ├── Inversion.lean
│   │   ├── Coverage.lean
│   │   └── StructuralEndpoints.lean
│   ├── Certificates/
│   │   ├── Bernstein.lean
│   │   ├── Sturm.lean
│   │   ├── MaskBounds.lean
│   │   └── IntervalHull.lean
│   ├── Correspondence/
│   │   ├── PythonContracts.lean
│   │   └── PublicAPI.lean
│   ├── Publication/
│   │   ├── Claims.lean
│   │   └── Paper1.lean
│   └── AxiomAudit.lean
├── claims.yaml
├── README.md
└── tools/
    ├── check_formal_status.py
    └── generate_claim_table.py
```

The exact names may vary. The dependency order should remain:

```text
foundations
→ models
→ statistical methods
→ validity and coverage
→ certificate algorithms
→ implementation correspondence
→ publication-facing theorem set
```

## 5.3 Separate abstract theorem from concrete instantiation

Use three layers:

```text
Abstract theorem
    ↓
Statistical model instantiation
    ↓
Production implementation correspondence
```

Example:

```text
IntervalHull.lean
```

proves a generic inner/outer enclosure theorem.

```text
BoschlooHull.lean
```

instantiates it for the Boschloo accepted set.

```text
PythonContracts.lean
```

records the assumptions required from the Python implementation.

This avoids duplicating the abstract theorem for each method.

## 5.4 Stable claim identifiers

Paper numbering is not a stable identity. “Theorem 4.2” may change between drafts.

Assign each load-bearing claim a stable identifier, for example:

```text
EC-FNCH-001
EC-BOSCHLOO-VALIDITY-001
EC-BOSCHLOO-HULL-002
EC-RR-SCORE-ROOT-001
```

A claim registry should map:

```yaml
id: EC-BOSCHLOO-HULL-002
paper: "Paper I"
paper_label: "Theorem 4.2"
lean_declaration: "ExactCIs.Inference.Boschloo.hull_contains"
module: "ExactCIs/Inference/BoschlooHull.lean"
status: "LEAN_PROVED"
implementation:
  function: "exactcis.inference.odds_ratio.boschloo_interval"
tests:
  - "tests/test_boschloo_certificates.py"
release: "v1.2.0"
```

The claim ID remains stable if the theorem moves to another section or paper.

## 5.5 One scientific claim per principal theorem

Avoid one giant theorem containing the entire paper.

A useful decomposition is:

1. model validity;
2. ordering or statistic definition;
3. p-value validity;
4. acceptance-set characterisation;
5. inversion;
6. coverage;
7. boundary cases;
8. computational checker;
9. final public method theorem.

The final theorem may compose the earlier results, but the intermediate claims remain separately auditable.

## 5.6 Hypotheses must match the publication

Formal statements must explicitly include:

- positivity conditions;
- finite-support assumptions;
- valid table margins;
- nonempty support;
- treatment of equality;
- inclusive or strict rejection semantics;
- one-sided or two-sided conventions;
- structural zero/infinity cases;
- finite versus extended parameter spaces;
- numerical or exact arithmetic assumptions;
- supported certificate classes.

Do not prove a narrower theorem and publish a broader verbal claim.

Do not bury statistical conventions inside implementation definitions.

---

# 6. Lake usage and repository discipline

## 6.1 Files that are source of truth

Always commit:

```text
formal/lean-toolchain
formal/lakefile.toml
formal/lake-manifest.json
formal/**/*.lean
formal/README.md
formal/claims.yaml
```

These determine the formal source and dependency environment.

## 6.2 Generated files

Normally do not commit:

```text
formal/.lake/
formal/.lake/packages/
formal/.lake/build/
*.olean
*.ilean
```

These are disposable caches and compiled artefacts.

They may be deleted to recover disk space. They can be reconstructed from:

```text
lean-toolchain
lakefile.toml
lake-manifest.json
```

The rule is:

\[
\boxed{
\text{Lean source and manifests are permanent; `.lake` is disposable.}
}
\]

## 6.3 Pin the toolchain

`lean-toolchain` must pin an exact Lean release or exact toolchain identifier.

Do not publish with an implicit “latest” toolchain.

The publication record should include:

```text
Lean version
Mathlib revision
repository commit
release tag
```

## 6.4 Pin dependencies

`lake-manifest.json` must be committed.

It is the lockfile for the dependency graph.

Do not run `lake update` casually. `lake update` is a dependency-changing operation and should be treated like changing a Python lockfile.

Correct procedure:

```bash
git status --short
lake update
git diff -- lake-manifest.json
lake build
```

Then review and commit the manifest change explicitly.

For an ordinary reproducibility build, use the committed manifest rather than refreshing dependencies.

## 6.5 Standard local commands

From the formal project root:

```bash
lake build
```

Builds the configured targets.

To build a particular library or target:

```bash
lake build ExactProject
```

To run Lean inside the pinned Lake environment:

```bash
lake env lean ExactProject/AxiomAudit.lean
```

To inspect the environment:

```bash
lake env lean --version
```

For Mathlib projects using its cache utility:

```bash
lake exe cache get
```

This is an optimisation, not part of the mathematical evidence.

## 6.6 Root import file

Maintain a root import file:

```lean
import ExactProject.Foundations.FiniteProbability
import ExactProject.Models.FNCH
import ExactProject.Methods.Boschloo
import ExactProject.Inference.Coverage
import ExactProject.Certificates.Sturm
```

A successful build of the root library should imply that all release-facing modules compile.

Do not leave important proof files outside the imported build graph.

## 6.7 Axiom audit

Maintain a dedicated file:

```lean
#print axioms ExactProject.FNCH.mean_strictMono
#print axioms ExactProject.Boschloo.pValue_superUniform
#print axioms ExactProject.Boschloo.interval_coverage
```

CI should capture the output.

Permitted standard dependencies may include Mathlib’s ordinary foundations such as:

```text
propext
Classical.choice
Quot.sound
```

Project-specific axioms, `sorryAx`, `admit`, opaque placeholders and trivial replacement theorems must fail CI.

## 6.8 CI requirements

The formal CI should perform:

```text
1. source scan for sorry/admit/project axioms;
2. pinned toolchain installation;
3. dependency restoration from the committed manifest;
4. lake build;
5. axiom audit;
6. claim-registry consistency check;
7. publication-theorem build;
8. upload of build and audit records.
```

The CI should fail if:

- a release-facing theorem disappears;
- a claim registry points to a missing declaration;
- `sorryAx` appears;
- a project axiom is introduced;
- the manifest changes unexpectedly;
- publication-facing modules are not imported by the root target.

## 6.9 Cache deletion

Safe to remove:

```bash
rm -rf formal/.lake/packages
rm -rf formal/.lake/build
```

Not safe to remove:

```text
formal/**/*.lean
formal/lean-toolchain
formal/lakefile.toml
formal/lake-manifest.json
formal/claims.yaml
```

A deleted cache costs compute and download time. Deleted source costs mathematical work.

---

# 7. How Lean should be presented in a paper

## 7.1 Main paper

The main paper should state the mathematical result normally.

Example:

> **Theorem 4.2.** Under assumptions A1–A5, the returned interval contains the exact accepted-set hull and has endpoint excess at most \(\varepsilon\).

The paper should contain either:

- the complete human-readable proof; or
- a substantive proof sketch plus a supplement containing the full argument.

Lean should not replace mathematical exposition with raw proof code.

## 7.2 Formal verification note

Add a bounded statement such as:

> **Formal verification.** Theorem 4.2 and Lemmas 4.3–4.7 were machine-checked in Lean. The formal sources correspond to claims `EC-BOSCHLOO-HULL-002` through `EC-BOSCHLOO-HULL-007` and are archived with the publication release. The formalisation proves the mathematical interval-containment result. Production-code conformance and floating-point validation are reported separately.

This states the exact boundary.

## 7.3 Formal status table

Include a table in the supplement:

| Paper claim | Stable ID | Lean declaration | Assurance |
|---|---|---|---|
| Theorem 2.1 | `EC-FNCH-001` | `ExactCIs.FNCH.ratio_strictAnti` | Lean proved, axiom audited |
| Theorem 3.4 | `EC-BOSCHLOO-VALIDITY-001` | `ExactCIs.Boschloo.superUniform` | Lean proved, model instantiated |
| Theorem 4.2 | `EC-BOSCHLOO-HULL-002` | `ExactCIs.Boschloo.hull_contains` | Lean proved, checker sound |
| Algorithm 1 | `EC-CHECKER-003` | `ExactCIs.Certificates.check_sound` | Checker sound |
| Software method | `EC-PYTHON-004` | Python mapping record | Implementation mapped |

## 7.4 What should remain in prose

The paper must still explain:

- why the assumptions are scientifically appropriate;
- what the test or interval means;
- why the method matters;
- what is novel;
- how the method compares with prior work;
- computational complexity;
- practical limitations;
- unsupported cases;
- empirical behaviour.

Lean proves correctness within a specification. It does not establish that the specification is scientifically useful.

---

# 8. Publication cross-reference chain

Every publication-facing theorem should have an unbroken chain:

\[
\boxed{
\text{paper claim}
\leftrightarrow
\text{stable claim ID}
\leftrightarrow
\text{Lean declaration}
\leftrightarrow
\text{implementation contract}
\leftrightarrow
\text{tests}
\leftrightarrow
\text{release artefact}
}
\]

## Required records

### Claim registry

```text
formal/claims.yaml
```

### Publication theorem module

```text
formal/ExactProject/Publication/Paper1.lean
```

This imports and restates or aliases the exact declarations used by the paper.

### Implementation map

```text
docs/formal_implementation_map.md
```

For each theorem:

- Python function;
- branch conditions;
- input domain;
- tie semantics;
- structural cases;
- numerical assumptions;
- corresponding tests.

### Release record

```text
reports/formal_release_record.json
```

Containing:

```json
{
  "paper": "Paper I",
  "release": "v1.2.0",
  "git_commit": "<sha>",
  "lean_toolchain": "<pinned toolchain>",
  "mathlib_commit": "<sha>",
  "claim_registry_digest": "<sha256>",
  "axiom_audit_digest": "<sha256>",
  "source_archive_digest": "<sha256>"
}
```

---

# 9. Publication and archiving rules

## 9.1 Before publication

The formal work may live on a private branch while incomplete.

Before publication:

1. consolidate it into the canonical formal tree;
2. remove duplicate active proof trees;
3. complete the build;
4. complete the axiom audit;
5. freeze the claim map;
6. create an immutable tag;
7. archive the exact source release;
8. record hashes;
9. link the paper to that release.

## 9.2 Public source

At publication, the exact formal source supporting the claims should be publicly available unless there is a specific legal or security restriction.

The paper should cite an immutable release, not a moving `main` branch.

Preferred identity:

```text
repository tag
+ commit SHA
+ archived DOI or equivalent immutable archive
```

## 9.3 Post-publication changes

Never silently replace the proof source supporting a published paper.

Corrections should produce:

```text
new commit
new release tag
updated claim registry
updated formal-status table
erratum or version note when scientifically material
```

The old release remains archived.

---

# 10. What should be formalised first

For a statistical method or paper, prioritise:

## Tier 1: load-bearing validity

- model definition;
- probability normalisation;
- p-value validity;
- size control;
- interval inversion;
- coverage;
- structural endpoints.

## Tier 2: hard algorithmic correctness

- root uniqueness;
- mask correctness;
- certificate checker soundness;
- interval enclosure;
- adaptive partition completeness;
- exceptional-case handling.

## Tier 3: implementation conformance

- source branch mapping;
- exact arithmetic correspondence;
- floating enclosure;
- conversion and rounding;
- public API semantics.

## Tier 4: shallow and presentational lemmas

- algebraic rewrites;
- symmetry;
- notation adapters;
- paper-facing aliases;
- convenience corollaries.

Shallow lemmas should be filled in to support the proof graph, but theorem counts should not treat them as equivalent to coverage or validity theorems.

---

# 11. Release gate for a “Lean-backed” statistical method

A release may describe a method as Lean-backed only when all relevant boxes are checked.

```text
[ ] Formal statement matches the public statistical claim
[ ] Human-readable proof exists
[ ] Lean proof compiles
[ ] No sorry, admit, project axiom or placeholder
[ ] Axiom audit retained
[ ] Abstract theorem instantiated to the actual model
[ ] Boundary cases included
[ ] Equality and tie conventions match production
[ ] Certificate checker proved sound, where used
[ ] Implementation assumptions documented
[ ] Python/R implementation mapped to the formal contract
[ ] Numerical error or exact replay independently controlled
[ ] Public tests cover regular and structural branches
[ ] Claim registry matches paper labels
[ ] Pinned Lake manifest and toolchain committed
[ ] Immutable publication tag created
[ ] Released artefact rebuilt and verified
```

Failure of one box does not invalidate the mathematics. It limits the allowed assurance claim.

---

# 12. Canonical project-wide formulation

The standing rule for your statistical work should be:

> **Formalise the load-bearing mathematical claims, not the entire prose document. Keep mathematical proof, checker soundness, implementation conformance and empirical evidence as separate assurance layers. Store all active Lean source in one pinned Lake project, with committed toolchain and dependency manifests, disposable build caches, a complete axiom audit and a stable claim registry. Every publication claim that invokes formal verification must identify the exact Lean declaration, source commit, release tag and verification boundary. Never describe a package, paper or empirical result as formally verified merely because some associated theorems compile.**

The corresponding storage rule is:

\[
\boxed{
\text{source + manifests + claim map + audit record are permanent}
}
\]

\[
\boxed{
\text{`.lake`, compiled objects and dependency caches are reproducible and disposable}
}
\]

The corresponding publication rule is:

\[
\boxed{
\text{paper theorem}
\leftrightarrow
\text{stable claim ID}
\leftrightarrow
\text{Lean theorem}
\leftrightarrow
\text{implementation contract}
\leftrightarrow
\text{immutable release}
}
\]