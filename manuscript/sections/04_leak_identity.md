---
label: problem
---

How far does the published lower-OR comparator endpoint deviate from the correct study-conditioned anchor pi? Is the deviation a function of the observed outcome?

---
label: method
---

- Published lower-OR comparator endpoint: `p_plug(1) = (N1 - a) / (N - n)`
- Correct neutral anchor: `pi = N1 / N`
- Compute the difference algebraically:
  `p_plug(1) - pi = (N1 - a)/(N - n) - N1/N = -(a - n*pi) / (N - n)`
- The term `(a - n*pi)` is the deviation of the observed case-carrier count from its neutral-boundary expectation under the same binomial model.

---
label: result
---

**Neutral-cutoff displacement identity:** `p_plug(1) - pi = -(a - n*pi) / (N - n)`

The leak is exact, linear in (a - n*pi), and directional: when a > n*pi (case-carrier enrichment), the endpoint shifts downward, moving the lower-OR comparator endpoint away from the fixed neutral anchor.

**Worked example:** N1 = 5000, N2 = 5000, n = 50, a = 40 (strongly enriched).

- pi = 0.5, n*pi = 25
- p_plug(1) = 4960/9950 = 0.498492
- leak = -15/9950 = -0.001508
- Matches identity exactly: -(40 - 25)/9950 = -0.001508

The magnitude is small per variant. The direction is systematic: conditional on a variant showing case-carrier enrichment, the endpoint is displaced away from the fixed neutral anchor.

**Lean 4 validation:** `plug_minus_pi_identity` in `NullBoundary.lean`. Assumptions: N != 0, N - n != 0. Status: verified. This is the load-bearing identity of the refutation.

---
label: discussion
---

The published lower-OR comparator endpoint is a function of the sufficient statistic for the parameter being tested. The shift is proportional to the score-like deviation (a - n*pi), the same quantity that drives the evidence in the carrier-conditional binomial model. The fact that the deviation has mean zero under neutral-boundary generation does not mitigate the issue: conditional on a variant showing case-carrier enrichment, the cutoff displacement is systematic.
