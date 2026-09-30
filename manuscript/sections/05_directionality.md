---
label: problem
---

Is the endpoint shift consistent in direction as a function of the observed carrier count, or could it cancel across variants?

---
label: method
---

- For general target x, the published endpoint is:
  `p_plug(x) = x*(N1 - a) / [x*(N1 - a) + N2 - n + a]`
- Take the finite difference with respect to a (increasing a by 1), holding N1, N2, n, x fixed.
- Prove strict antitonicity: if a2 > a1 (with admissible denominators), then `p_plug(x, a2) < p_plug(x, a1)`.
- Derivative display (motivational shorthand):
  `dp_plug(x)/da = -x(N - n) / [x(N1 - a) + N2 - n + a]^2 < 0`

---
label: result
---

As case-carrier count a increases, the plug-in endpoint moves strictly downward for any fixed x > 0.

| a | p_plug(2) | direction |
|---|-----------|-----------|
| 10 (depleted) | 0.668005 | |
| 25 (null expected) | 0.666667 | down |
| 40 (enriched) | 0.665325 | down |

(N1=5000, N2=5000, n=50, x=2. Fixed-margin endpoint at x=2: 0.665925, invariant to a.)

**Lean 4 validation:** `p_plug_x_difference_identity`, `p_plug_x_strict_antitone` in `DirectionalBias.lean`. Assumptions: x > 0, N1 + N2 - n > 0, positive denominator terms. Status: verified.

Note: Lean formalises the discrete finite-difference statement, which is strictly stronger than the derivative display.

---
label: discussion
---

The shift is not noise. It is systematic, directional data dependence. Case-carrier-enriched variants (a > n*pi) get endpoints shifted away from the fixed neutral anchor; depleted variants shift in the opposite direction. The method is most distorted for variants with the strongest apparent case-carrier enrichment, which are exactly the variants PS4-LRCalc is designed to classify.
