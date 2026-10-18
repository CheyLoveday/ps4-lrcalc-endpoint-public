---
label: problem
---

How do pathogenic-enrichment-side upgrade burden and neutral-boundary-side harm trade off in a single summary?

---
label: method
---

- Computed over the historical Monte Carlo parity layer, retained for reproduction and parity only.
- Net decision distortion at cutpoint k: `D_k = U_alt,k - lambda * U_null,k`.
- Baseline: lambda = 1 (equal weight).
- Sensitivity: lambda in {0.1, 1, 10}.
- D_k > 0 means the plug-in produces net decision distortion even after accounting for neutral-boundary-side harm.

---
label: result
---

The net distortion remains large and positive across the grid at lambda = 1. Even at lambda = 10, many cells retain positive D_k.

---
label: discussion
---

This is a sensitivity analysis over the parity layer, not a primary result. The choice of lambda is application-specific and does not need to be resolved for the refutation to hold. The exact statement about tier change, including both directions, is the signed-tier atlas in the main text; this supplement only shows that the two sides do not cancel at any reasonable weighting.
