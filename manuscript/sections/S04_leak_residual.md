---
label: problem
---

Does the neutral-cutoff displacement identity hold numerically across the full parameter space?

---
label: method
---

- For each cell in the simulation grid, compute:
  - `p_plug(1) - pi` (observed)
  - `-(a - n*pi) / (N - n)` (predicted by identity)
- Report the residual.

---
label: result
---

Residuals are machine-epsilon across the full parameter space.

---
label: discussion
---

This is a numerical sanity check confirming that the algebraic identity `plug_minus_pi_identity` holds to floating-point precision across the simulation grid.
