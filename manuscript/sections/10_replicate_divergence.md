---
label: problem
---

Could the tier-crossing deltas be an artefact of Monte Carlo averaging? Is the divergence visible at the level of individual replicates?

---
label: method
---

- Work within the historical Monte Carlo parity layer, which is where individual replicates exist; the exact atlas integrates over the count space and has no replicates to plot.
- Select three targeted cells from that sweep with high U_alt.
- Plot raw (LR_fixed, LR_plug) replicate pairs.
- Overlay the Tavtigian cutpoint thresholds (2.08, 4.3, 18.7, 350).
- Identify replicates where tier_plug > tier_fixed.

---
label: result
---

The divergence is visible at the individual replicate level. In the targeted cells, clusters of replicates sit just below a Tavtigian cutpoint under the fixed-margin reference but just above it under the plug-in. These clusters are concentrated near tier thresholds and directionally consistent with the neutral-cutoff displacement identity.

---
label: discussion
---

This rules out the interpretation that the tier-crossing deltas are artefacts of Monte Carlo averaging. The divergence is per-replicate, concentrated at tier thresholds, and directionally consistent with the algebraic prediction. Each point in the scatter represents one simulated variant. The structural pattern of movement near cutpoints is exactly what the neutral-cutoff displacement identity predicts.

The exact atlas settles the same question by a different route: it needs no averaging argument at all, because it sums probability mass over every possible case-carrier count rather than sampling. This section is therefore a visualisation of the mechanism, not an independent estimate of its size.
