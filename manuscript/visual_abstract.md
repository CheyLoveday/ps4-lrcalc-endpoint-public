# Visual Abstract

Use a 4-panel overview figure.

Rendered artifacts:

- `manuscript/figures/visual_abstract/visual_abstract.png`
- `manuscript/figures/visual_abstract/visual_abstract.pdf`
- `manuscript/figures/visual_abstract/visual_abstract.render.json`

## Panel A — Target of the critique

Rowlands PS4-LRCalc pipeline:

- case/control counts
- lower-OR comparator / pathogenic-enrichment endpoint specification
- LR
- evidence points

## Panel B — Structural error

Show:

- fixed neutral anchor `π = N₁ / N`
- plug-in lower-OR comparator endpoint
- centered neutral-cutoff displacement identity:
  `p_plug(1) - π = -(a - nπ)/(N - n)`

## Panel C — Validation stack

Three layers:

- independent human derivation
- Lean 4 formal validation
- simulation stress test

Put directly under the Lean box:

- validation, not derivation

## Panel D — Practical consequence

Show:

- rare VUS / limited other evidence
- just enough case-control signal for PS4 evaluation
- target OR near or above the observed OR
- LR near a Tavtigian cutpoint
- arrow to:
  - PS4 tier becomes load-bearing

Evidence-axis lock:

- Use one continuous LR axis centered at `LR = 1`.
- Pathogenic-side cutpoints must be `2.08`, `4.3`, `18.7`, and `350`.
- Comparator-side reciprocal markers may be shown as `1/2.08`, `1/4.3`, `1/18.7`, and `1/350`.
- Do not use generic evidence bins.
- Do not label `LR = 1` as benign.

## Message

Published plug-in endpoint → exact algebraic flaw → formal validation plus
simulation evidence → selective decision-threshold risk where PS4 is
load-bearing in sparse VUS interpretation settings
