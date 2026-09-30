---
label: problem
---

Does the endpoint leak change Tavtigian evidence-tier assignments? The decision-relevant object is not the median LR ratio but the probability that a variant is assigned a different tier under the implemented construction than under the fixed-cutoff reference on the same observed count.

---
label: method
---

Primary layer — exact signed-tier atlas:

- Five case/control geometries, 15 carrier totals, 14 target OR thresholds, and two data-generating regimes. Total: 2,100 cells.
- For each cell, sum binomial probability mass over every possible case-carrier count. No sampling, so no Monte Carlo confidence intervals.
- Assign tiers at the exact powers of the evidence-point base (`2.08^1`, `2.08^2`, `2.08^4`, `2.08^8`); the displayed cutpoints 2.08, 4.3, 18.7, 350 are labels for those thresholds, not alternative computational values.
- Record, per cell, any signed tier change, implemented-only upgrade, and implemented-only downgrade.

Historical Monte Carlo parity layer (reproduction and parity only, not the primary threshold source — it predates the exact-power cutpoint contract):

- Two grids: Grid A (balanced) N1 = 5,000, N2 = 5,000; Grid B (imbalanced) N1 = 1,000, N2 = 9,000.
- 74 carrier counts n, 96 target OR thresholds x per grid, two data-generating conditions, 10,000 binomial replicates per cell. Total: 28,416 cells.
- `U_alt = P(tier_plug > tier_fixed | pathogenic-enrichment-generated data)`, with Wilson 95% CIs. Its per-cell maxima are not reported as primary results.

---
label: result
---

In the exact signed-tier atlas, the implemented and fixed-cutoff formulations assign the same tier throughout 1,280 of 2,100 cells. The remaining 820 cells carry nonzero tier-change probability, with a maximum of 25.53%.

The discordance is not one-directional. Implemented-only upgrades occur with nonzero probability in 496 cells (maximum 21.87%), downgrades in 592 cells (maximum 22.56%), and both directions in 268.

Historical Monte Carlo parity layer: top cells by `U_alt` in the frozen 28,416-cell sweep are rendered from `top_u_alt_table_markdown` in the current run's `quantities.json`. The dense rescan at the strong and very-strong cutpoints reported in the AU08-aligned planning layer is not a registered run quantity and is not carried as a manuscript claim.

---
label: discussion
---

ACMG variant classification feeds evidence points from PS4 tiers into a combinatorial framework, so a one-tier change can alter the final classification (VUS to Likely Pathogenic, or LP to Pathogenic).

Because the atlas reports both directions, the claim is tier decalibration rather than global inflation: the cutoff definition moves tier assignment away from the fixed-cutoff reference in 820 of 2,100 declared cells, in whichever direction the two integration limits carry it. The result is exact over the declared geometries, carrier totals, target values, and data-generating regimes, and is not a statement about every possible study design.

The median LR ratio is a misleading summary of this effect. A discrete tier changes whenever sufficient probability mass lies on opposite sides of a cutpoint under the two scores, so cells with a median ratio near 1 can still carry appreciable tier-change probability.
