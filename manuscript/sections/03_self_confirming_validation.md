---
label: problem
---

The published method validates its endpoint by constructing expected carriers under a candidate p_0, but leaving the non-carrier row at the observed values c = N1 - a, d = N2 - b. Is this a valid neutral-boundary check?

---
label: method
---

- The published validation forms a "mixed table": expected carrier row at `p_plug(x)`, observed non-carrier row `(c, d)`.
- Published endpoint: `p_plug(x) = x*c / (x*c + d)`, where `c = N1 - a`, `d = N2 - b`.
- Mixed-table expected carriers: `a_mixed = n * x*c / (x*c + d)`, `b_mixed = n * d / (x*c + d)`.
- Non-carrier row left at observed: `(c, d)`.
- Compute OR from the mixed table:
  `OR_mixed = (a_mixed * d) / (b_mixed * c) = x`
- The target OR is recovered because the same observed (c, d) appear in both the anchor definition and the OR denominator.

---
label: result
---

The mixed-table OR equals x identically, for any observed (c, d), regardless of the biological relationship. This is a self-confirming algebraic cancellation, not an external validation.

**Lean 4 validation:** `mixed_table_or_eq_x` in `MixedValidation.lean`. Assumptions: nonzero n, c, d; nonzero mixed denominator. Status: verified.

---
label: discussion
---

A neutral-boundary validation must use the fully expected table (AU02), not expected carriers plus observed non-carriers. The observed non-carrier row is `c = N1 - a`, `d = N2 - b`, which already contains the signal of the variant. By plugging the observed non-carrier row into both the endpoint definition and the validation check, the published method guarantees the target OR by algebraic cancellation. This is an instance of double use of data in test construction and validation.
