---
label: problem
---

After the algebraic and simulation sections, what exactly has been shown, and what is the narrow correction implied by those results?

This section needs to collapse the argument to its load-bearing diagnosis without reopening side debates about Bayesianism, likelihood ratios in general, or disease-specific implementation detail.

---
label: method
---

- Integrate the theorem-backed results:
  - the correct neutral-boundary check uses the fully expected table,
  - the mixed-table validation is self-confirming,
  - the plug-in lower-OR comparator endpoint differs from the study anchor by a constant multiple of `(a - n*pi)`,
  - the fixed-margin endpoint quadratic gives a constructive replacement under the same likelihood.
- Integrate the simulation-backed results:
  - LR distortion has structure over the `(n, x)` field,
  - tier drift concentrates in sparse-count, moderate-effect regimes,
  - neutral-boundary-side harm is concentrated rather than diffuse,
  - replicate-level divergence shows the effect is not an averaging artefact.
- Distinguish the object being rejected from the object being retained:
  - retained: the carrier-conditional binomial likelihood,
  - rejected: the observed-data-dependent cutoff definition on the interest parameter.

---
label: result
---

The issue is not the binomial likelihood. The issue is the cutoff definition.

The published PS4-LRCalc implementation commits three linked errors:

1. **Double use of data in test construction and validation.** The observed non-carrier row (c, d) is used both to define the endpoint and to compute the OR that allegedly validates it.

2. **Observed-data-dependent hypothesis endpoint on the interest parameter.** The hypothesis region is defined as a function of the sufficient statistic for the parameter being tested. This violates the basic structure of a likelihood ratio between fixed composite hypotheses and is not an instance of profile likelihood or empirical Bayes.

3. **Outcome-dependent endpoint shift.** The difference between the published endpoint and the correct study-conditioned anchor is a constant multiple of the score-like deviation (a - n*pi), as proved in `plug_minus_pi_identity`.

The correction:

- Keep the same binomial likelihood.
- Replace the per-variant plug-in endpoint with a fixed study-conditioned endpoint.
- Use p = pi = N1/N for the neutral boundary.
- For arbitrary target x, use the endpoint from the quadratic: `n(x-1)p^2 - [x(N1+n) + N2-n]p + x*N1 = 0`.

---
label: discussion
---

This is the narrowest defensible statement of the refutation. The analysis does not need to claim that all LR-style PS4 work is invalid, or that every published application is wrong in the same way. It needs to show that this specific plug-in lower-OR comparator endpoint is structurally wrong and that the error matters where PS4 decisions are actually made.

That is why the argument works best in this order: diagnose the wrong lower-OR comparator endpoint, prove the exact leak, show the constructive replacement, then show decision-threshold distortion in the sparse-count regimes that matter clinically. Once those pieces are in place, the remaining question is not whether a flaw exists, but whether the published implementation should continue to use the plug-in endpoint despite that flaw.
