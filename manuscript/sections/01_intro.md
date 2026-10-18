---
label: problem
---

This analysis examines the cutoff definition used in PS4-LRCalc (Rowlands et al. 2024, Journal of Medical Genetics), not the likelihood-ratio approach to PS4 in general. Under the shared carrier-conditional binomial likelihood, the published method defines the lower-OR comparator endpoint and pathogenic-enrichment endpoint using quantities that depend on the observed non-carrier counts of the tested variant. The resulting likelihood ratio therefore does not compare fixed OR-threshold hypothesis regions. We prove the induced endpoint leak algebraically, show that the published validation is self-confirming by construction, derive a fixed-margin reference under the same likelihood, and quantify the resulting distortion of Tavtigian evidence-tier assignments with an exact finite-sum atlas.

---
label: method
---

- Evidence is organised in three layers, kept distinct:
  - **Theorem-backed** (Sections 2--6): algebraic claims derived independently, machine-checked in Lean 4 as a formal validation layer.
  - **Exact finite-sum** (Sections 7--10): the 2,100-cell signed-tier atlas, with tier assignment at the exact powers of the evidence-point base and displayed at the Tavtigian cutpoints (2.08, 4.3, 18.7, 350). The frozen Monte Carlo sweep is retained alongside it for reproduction and parity only.
  - **Interpretive** (AU11): real-world anchor dyads as relevance mapping, not simulation axes.
- An evidential LR strips away fixed-data components and isolates relative support for pre-specified parameter regions. If the lower-OR comparator endpoint is built from the observed count, the baseline parameter region is wrong: the ratio may still have LR algebra, but it no longer measures support for the intended prespecified pathogenic-enrichment and lower-OR comparator regions comparison.
- The critique is constructive: we provide corrected fixed-margin endpoints under the same likelihood.

---
label: result
---

- The published lower-OR comparator endpoint is a score-correlated function of the observed outcome: `p_plug(1) - pi = -(a - n*pi)/(N - n)`.
- The published validation recovers the target OR by algebraic cancellation, not by external validation.
- A fixed-margin endpoint replacement exists, characterised by a quadratic in p.
- In the exact signed-tier atlas, 820 of 2,100 cells carry nonzero probability of a Tavtigian-tier change, with a maximum of 25.5%. The change runs in both directions: implemented-only upgrades in 496 cells and implemented-only downgrades in 592.

---
label: discussion
---

The issue is not the binomial likelihood. The issue is the cutoff definition. Fixed data terms can cancel correctly while the denominator-side parameter region is still wrong.
