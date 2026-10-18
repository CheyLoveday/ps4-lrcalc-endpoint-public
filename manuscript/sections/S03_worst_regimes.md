---
label: problem
---

Which (n, x) regimes show the worst decision distortion?

---
label: method
---

- Rank all 28,416 cells of the historical Monte Carlo parity layer by U_alt, U_null, and D1 independently. This ranking is retained for reproduction and parity only; the exact threshold result is the signed-tier atlas in the main text.
- Extract top-12 cells for each ranking.
- Report with Wilson 95% CIs, which apply to this Monte Carlo layer only.

---
label: result
---

**Worst regimes** (loaded from `runs/contract-check/reporter/sections/worst_regimes.json`; rendered automatically by the pipeline).

The worst regimes cluster in:

- **Pathogenic-enrichment-side burden:** low n (9-16), moderate-to-high x (3-11).
- **Neutral-boundary-side harm:** low n (9-52), low x (1.06-1.3).
- **Net distortion:** follows the pathogenic-enrichment-side pattern.

---
label: discussion
---

The worst pathogenic-enrichment-side regimes are the core use case of PS4-LRCalc: rare variants with moderate to high OR magnitudes. The method is most distorted precisely where it is most needed.
