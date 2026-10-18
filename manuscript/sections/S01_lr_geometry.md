---
label: problem
---

Where in (n, x) space does the neutral-cutoff displacement distort the likelihood ratio magnitude?

---
label: method
---

- Historical Monte Carlo parity layer, retained for reproduction and parity only: the frozen 28,416-cell sweep grid.
- Summary statistic: `log2(median(LR_plug / LR_fixed))` across replicates.

---
label: result
---

LR inflation is concentrated in a specific region of (n, x) space: moderate to high n, low to moderate x, and imbalanced grids (N1 << N2). Median LR inflation factors range from 1.0 to ~1.9 across the grid.

---
label: discussion
---

The median LR ratio is an incomplete summary. A discrete tier changes whenever sufficient probability mass lies on opposite sides of a cutpoint under the two scores, so cells whose median ratio sits near 1 can still carry appreciable tier-change probability. This figure provides geographic context for the exact tier-change results in the main text; it is not itself a threshold result.
