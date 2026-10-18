---
label: problem
---

Does the plug-in construction also inflate tier assignments at the neutral boundary? This would mean neutral-boundary-generated replicates receive plug-in-only upgrades.

---
label: method
---

- Same grid as AU08, but data generated at the neutral boundary (`p = pi`).
- Neutral-boundary-side upgrade rate: `U_null = P(tier_plug > tier_fixed | neutral-boundary-generated data)`.
- Wilson 95% CIs.

---
label: result
---

Top cells by U_null:

| Grid | n | x | U_null | 95% CI |
|------|---|---|--------|--------|
| A | 10 | 1.3 | 0.213 | [0.205, 0.221] |
| B | 21 | 1.2 | 0.197 | [0.189, 0.205] |
| B | 45 | 1.06 | 0.182 | [0.174, 0.189] |
| B | 52 | 1.2 | 0.172 | [0.164, 0.179] |
| A | 9 | 1.2 | 0.164 | [0.157, 0.171] |

Neutral-boundary-side harm is concentrated in the low-x, sparse-count regime.

**Dense rescan (neutral-boundary side):**

| N1 | N2 | n | x | U_fix_null (strong) | U_plg_null (strong) | delta |
|----|----|---|---|---------------------|---------------------|-------|
| 5000 | 50000 | 100 | 2 | 0.018 | 0.039 | +0.021 (2.2x) |

| N1 | N2 | n | x | U_fix_null (v.strong) | U_plg_null (v.strong) | delta |
|----|----|---|---|----------------------|----------------------|-------|
| 2000 | 50000 | 75 | 2 | 0.003 | 0.009 | +0.006 (3x) |

Absolute rates are lower than the pathogenic-enrichment side. Relative inflation at the strong and very-strong tiers reaches 2-3x.

---
label: discussion
---

Neutral-boundary-side tier inflation means that replicates generated at `OR = 1` can receive higher evidence tiers through the plug-in than through the corrected endpoint. A neutral-boundary-generated replicate that reaches supporting or moderate PS4 evidence through the endpoint leak could combine with other evidence criteria to change the final ACMG classification. The absolute rates are lower than pathogenic-enrichment-side upgrade burden, but the relative inflation (2-3x at strong and very-strong tiers) is material.
