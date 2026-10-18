---
label: problem
---

What is the correct neutral endpoint under the shared carrier-conditional binomial likelihood? The PS4-LRCalc method requires an endpoint p_0* such that the expected 2x2 table gives OR = 1 at the neutral boundary.

---
label: method
---

- Under the shared binomial approximation, `p = P(case | carrier)` within the analysed dataset.
- At the neutral boundary, carriers fall into cases and controls in proportion to the study sampling split: `pi = N1 / N`.
- Construct the fully expected 2x2 table at `p = pi`:
  - `a0 = n*pi`, `b0 = n*(1-pi)`, `c0 = N1 - n*pi`, `d0 = N2 - n*(1-pi)`
- Compute the standard odds ratio: `OR0 = (a0 * d0) / (b0 * c0)`.
- Show `OR0 = 1` under nonzero-denominator assumptions.

---
label: result
---

The fully expected table at `p = pi = N1/N` gives OR = 1 exactly. The neutral endpoint should be `p_0* = pi`. This is the study-conditioned neutral anchor.

**Lean 4 validation:** `expected_null_or_one` in `NullBoundary.lean`. Assumptions: nonzero study totals, nonzero denominator terms. Status: verified.

---
label: discussion
---

This follows directly from the standard neutral-boundary definition under the carrier-conditional binomial. The question is whether the published implementation uses this anchor. It does not.
