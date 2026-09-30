# Analysis Execution Playbook

This note codifies the approach that worked for the PS4-LR algebraic core and
the mistakes to avoid repeating.

## Purpose

Use this playbook when adding or validating algebraic, proof-backed, or
computation-backed claims for this manuscript.

The main principle is simple:

- freeze the claim inventory first
- choose the right validation layer for each claim
- avoid monolithic proving or numerically ill-conditioned checks when a tighter
  decomposition is available

## Validation Layers

Keep these layers distinct.

### 1. Theorem-backed claims

Use Lean or MathCode-backed theorem proving for algebraic identities,
equivalences, monotonicity results, and root-selection arguments.

Current examples:

- plug-in lower-OR comparator neutral-cutoff displacement identity
- expected-null table gives `OR = 1`
- fixed-boundary quadratic equivalence
- plug-in alternative strict antitonicity

### 2. Computation-backed claims

Use direct computation when the claim is about exact evaluability, numerical
agreement, or implementation equivalence.

Current example:

- incomplete-beta/binomial-tail identity for integer count data, implemented in
  `artifacts/source/beta_binomial_equivalence`

### 3. Simulation-backed claims

Use the tracked sweep outputs for threshold crossing, inflation maps, and other
empirical behavior. These are not Lean obligations.

## Default Workflow

### Step 1. Freeze the claim inventory

Before launching proving or computation, list exactly which manuscript claims
need support.

For this project, that means:

- theorem-backed algebraic core under `formal/`
- computation-backed identities under `artifacts/source/`
- simulation-backed claims under tracked sweep outputs

Do not enlarge the proof target just because an auto-formalizer can talk about
more things.

### Step 2. Prefer the canonical proof source

If a sorry-free theorem already exists in the canonical proof repo, treat that
as the source of truth and vendor it into the publication proof home.

Do not spend quota re-proving already checked theorems unless there is a
specific reason to generate an independent corroboration artifact.

### Step 3. Validate locally before exploring new proving runs

For Lean-backed claims:

1. vendor the checked module into `formal/lean/`
2. run `lake build`
3. run the proof reference summary / theorem crosswalk workflow

If those pass, the publication-local proof home is the authoritative validation
artifact.

### Step 4. Use focused MathCode runs only for true gaps or corroboration

MathCode is useful when the target is already theorem-shaped and bounded.

Use one focused claim per run unless a smaller smoke test has already shown that
a bundle is stable.

The successful pattern was:

- one theorem per problem directory
- flat agent-prove
- exact theorem statement in the prompt
- explicit proof hints when the tactic path is mechanical

The successful focused runs were:

- `leak_identity`
- `ab_identity`
- `fixed_quadratic`
- `antitone`

## Rules For MathCode

### Do

- use flat agent-prove for already decomposed theorem targets
- keep the problem statement narrow and explicit
- accept that MathCode may emit generic theorem names on disk
- treat run logs and proved files as corroboration artifacts, not the canonical
  proof home

### Do not

- do not launch one monolithic audit theorem and hope tree decomposition fixes it
- do not rely on prompt wording alone to force theorem separation
- do not use tree-prove for lemma ladders whose hypotheses must stay attached to
  each theorem

### Why

The failed pattern was a monolithic theorem plus tree decomposition. That caused
two problems:

- the formalizer often bundled multiple intended lemmas into one theorem
- tree leaf extraction could drop parent hypotheses, making some leaves false as
  standalone goals

For this project, the right unit of work is the already meaningful theorem, not
the planner-generated subgoal.

## Rules For Computational Checks

### Check the exact implementation conventions first

Before proving an equivalence numerically, inspect the actual implementation and
confirm the direction of every tail and complement.

For PS4-LR:

- `betainc(a+1, n-a+1, p0) = P[X >= a+1]`
- `betaincc(a+1, n-a+1, px) = P[Y <= a]`

Those directions were verified against
`artifacts/source/sweeps/clare_refute_sweep_v1/run_sweep.py`.

### Test the right object

If a ratio is badly conditioned, validate the component quantities first.

For the incomplete-beta/binomial-tail identity, the stable object is the two
tail probabilities, not the clipped LR ratio in extreme underflow regimes.

Use:

- probability-level absolute agreement as the primary acceptance gate
- ratio-level agreement only in a declared non-saturated regime

### Sample the actual regime of use

Do not test only arbitrary random parameters. Build the test set from the real
sweep families and edge cases.

For this project that means:

- publication grid values for `n`
- fixed and plug-in endpoint families
- counts `a` over the full admissible range

### Separate identity failure from conditioning failure

If the identity is exact but the ratio clips at machine `EPS`, report that as a
conditioning artifact of the implementation, not as a failure of the identity.

## Acceptance Gates

### Proof-backed claim

A theorem-backed claim is complete when all of the following hold:

- a checked proof exists in the canonical source or a successful focused
  corroboration run exists
- the publication-local proof home builds cleanly
- the theorem crosswalk and proof reference summary agree with the local files

### Computation-backed claim

A computation-backed claim is complete when all of the following hold:

- the exact implementation conventions are documented
- the direct computation matches the reference implementation at the stable
  component level
- the unstable regime is explicitly identified and explained
- code, results, and prose summary are committed together

## Anti-Patterns

Avoid these:

- monolithic “prove the whole audit” runs
- tree decomposition for already separated lemma ladders
- using Lean as the source of derivation rather than as a validation layer
- mixing theorem-backed and simulation-backed claims in the same evidence chain
- declaring LR disagreement without checking whether the disagreement is only due
  to clipping or underflow

## Deliverables Checklist

For any new analysis, ship the relevant subset of:

- theorem statement or computational claim
- source code
- checked proof or reproducible computation
- short prose summary for manuscript insertion
- committed artifact path
- explicit note about which validation layer the claim belongs to
