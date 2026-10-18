---
label: problem
---

Can the method be corrected? Is there an endpoint that achieves the same OR semantics under the same binomial likelihood, but does not depend on the observed outcome?

---
label: method
---

- Write the fully expected 2x2 table at carrier-case probability p:
  `a = np`, `b = n(1-p)`, `c = N1 - np`, `d = N2 - n + np`
- Impose the OR condition: `ad / bc = x`
- Expand and simplify to a quadratic in p:
  `n(x-1)p^2 - [x(N1+n) + N2-n]p + x*N1 = 0`
- For x = 1, this reduces to `Np - N1 = 0`, so `p = pi`. Neutral-boundary recovery confirmed.
- For x > 1, select the smaller admissible root in (0, 1).
- This endpoint depends only on (N1, N2, n, x), never on a or b.

---
label: result
---

The fixed-margin endpoint quadratic characterises the corrected endpoint completely:

`p_fixed(x) = smaller root of n(x-1)p^2 - [x(N1+n) + N2-n]p + x*N1 = 0`

**Worked example:** N1=5000, N2=5000, n=50, x=2.

- Quadratic: 50p^2 - 15050p + 10000 = 0, i.e. p^2 - 301p + 200 = 0
- p_fixed(2) = 0.665925
- Fully expected table at this p gives OR = 2 exactly.
- Does not depend on a.

**Lean 4 validation:** `fixed_boundary_quadratic` (iff form), `quadratic_at_one_eq_pi` in `FixedBoundary.lean`. Assumptions: nonzero denominator terms; nonzero study total for x=1 corollary. Status: verified.

Root existence/uniqueness in (0, 1) for x > 1 is formalised in the local Lean proof home via `root_exists_in_unit_interval` and `root_unique_in_unit_interval`, with `root_in_unit_is_smaller` selecting the smaller admissible root. Status: verified.

---
label: discussion
---

The critique is constructive. The corrected endpoint preserves the carrier-conditional likelihood and the OR semantics while eliminating the observed-data dependence. It is a drop-in replacement that requires no change to the rest of the PS4-LRCalc pipeline.
