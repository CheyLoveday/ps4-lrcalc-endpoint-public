Displayed trajectories are deliberately selected, high-contrast examples; they are illustrative rather than representative and are not used to estimate rates.

**Selection from Table 2 to Figure 5.**

| Selection step | Evaluations retained | Tier changes retained | Evaluations excluded at step | Tier changes excluded at step |
| --- | ---: | ---: | ---: | ---: |
| Table 2 native-rule evaluations | 13,726 | 725 | 0 | 0 |
| Retain the six clinical source classes | 9,391 | 393 | 4,335 | 332 |
| Require finite target gap and both log scores/evidence points | 9,391 | 393 | 0 | 0 |

Exclusions are sequential: the finite-score gate is applied after the class filter, so rows are counted once. These are target-rule evaluations; the same source comparison may occur under several rules.

#### Full cell summaries

**Panel A. Grid definitions.**

| Panel | Threshold proximity | Target placement |
| --- | --- | --- |
| A | near Tavtigian cutpoint | target below / at observed OR |
| B | near Tavtigian cutpoint | target just above observed OR |
| C | near Tavtigian cutpoint | target far above observed OR |
| D | intermediate cutpoint distance | target below / at observed OR |
| E | intermediate cutpoint distance | target just above observed OR |
| F | intermediate cutpoint distance | target far above observed OR |
| G | far from cutpoint | target below / at observed OR |
| H | far from cutpoint | target just above observed OR |
| I | far from cutpoint | target far above observed OR |

**Panel B. Complete cell counts.**

| Panel | Target-rule evaluations | Unique source rows | Tier shifts | Overcalls | Undercalls | Assigned strength unchanged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 641 | 454 | 74 | 74 | 0 | 567 |
| B | 840 | 727 | 93 | 12 | 81 | 747 |
| C | 637 | 616 | 161 | 0 | 161 | 476 |
| D | 1,078 | 761 | 28 | 28 | 0 | 1,050 |
| E | 703 | 647 | 10 | 3 | 7 | 693 |
| F | 414 | 405 | 11 | 0 | 11 | 403 |
| G | 3,170 | 1,179 | 12 | 12 | 0 | 3,158 |
| H | 1,333 | 996 | 3 | 1 | 2 | 1,330 |
| I | 575 | 563 | 1 | 0 | 1 | 574 |

#### Selected displayed rows

**Panel C. Source identity and target rule.**

| Selected row | Analysis level | Target-OR selection rule |
| --- | --- | --- |
| Figure 5 A.1 | Variant | Observed-row MLE target |
| Figure 5 A.2 | Variant | Observed-row MLE target |
| Figure 5 A.3 | Variant | Observed-row MLE target |
| Figure 5 A.4 | Variant | Observed-row MLE target |
| Figure 5 A.5 | Variant | Observed-row MLE target |
| Figure 5 B.1 | Variant | Upper-bound observed-row target |
| Figure 5 B.2 | Variant | Doubled-MLE target |
| Figure 5 B.3 | Variant | Doubled-MLE target |
| Figure 5 B.4 | Variant | Upper-bound observed-row target |
| Figure 5 B.5 | Variant | Doubled-MLE target |
| Figure 5 C.1 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 C.2 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 C.3 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 C.4 | Variant | Upper-bound observed-row target |
| Figure 5 C.5 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 D.1 | Variant | Lower-bound observed-row target |
| Figure 5 D.2 | Variant | Lower-bound observed-row target |
| Figure 5 D.3 | Variant | Lower-bound observed-row target |
| Figure 5 D.4 | Variant | Lower-bound observed-row target |
| Figure 5 D.5 | Variant | Observed-row MLE target |
| Figure 5 E.1 | Variant | Upper-bound observed-row target |
| Figure 5 E.2 | Variant | Doubled-MLE target |
| Figure 5 E.3 | Variant | Doubled-MLE target |
| Figure 5 E.4 | Variant | Doubled-MLE target |
| Figure 5 E.5 | Variant | Doubled-MLE target |
| Figure 5 F.1 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.2 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.3 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.4 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 F.5 | Variant | Upper-bound observed-row target |
| Figure 5 G.1 | Variant | Observed-row MLE target |
| Figure 5 G.2 | Class burden | Lower-bound observed-row target |
| Figure 5 G.3 | Class burden | Half-MLE target |
| Figure 5 G.4 | Variant | Lower-bound observed-row target |
| Figure 5 G.5 | Variant | Observed-row MLE target |
| Figure 5 H.1 | Variant | Upper-bound observed-row target |
| Figure 5 H.2 | Variant | Doubled-MLE target |
| Figure 5 H.3 | Variant | Doubled-MLE target |
| Figure 5 H.4 | Variant | Doubled-MLE target |
| Figure 5 H.5 | Variant | Doubled-MLE target |
| Figure 5 I.1 | Class burden | Dataset-derived gene/dyad anchor |
| Figure 5 I.2 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 I.3 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 I.4 | Variant | Dataset-derived gene/dyad anchor |
| Figure 5 I.5 | Variant | Dataset-derived gene/dyad anchor |

**Panel D. Source counts and target placement.**

| Selected row | Case carriers | Control carriers | Observed OR | Target OR | Target gap log2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Figure 5 A.1 | 21,029 | 98,596 | 1.05 | 1.05 | 0.00 |
| Figure 5 A.2 | 21,225 | 97,960 | 1.05 | 1.05 | 0.00 |
| Figure 5 A.3 | 439 | 28,018 | 1.23 | 1.23 | 0.00 |
| Figure 5 A.4 | 19,597 | 98,154 | 1.05 | 1.05 | 0.00 |
| Figure 5 A.5 | 168 | 113,454 | 1.36 | 1.36 | 0.00 |
| Figure 5 B.1 | 21,029 | 98,596 | 1.05 | 1.08 | 0.04 |
| Figure 5 B.2 | 1,172 | 244,078 | 0.606 | 1.21 | 1.00 |
| Figure 5 B.3 | 31 | 7,135 | 1.67 | 3.34 | 1.00 |
| Figure 5 B.4 | 385 | 2,442 | 1.25 | 1.5 | 0.26 |
| Figure 5 B.5 | 216 | 671 | 0.994 | 1.99 | 1.00 |
| Figure 5 C.1 | 9 | 366 | 3.01 | 11.9 | 1.99 |
| Figure 5 C.2 | 3 | 138 | 3.2 | 17.3 | 2.43 |
| Figure 5 C.3 | 24 | 5,522 | 1.78 | 4.08 | 1.20 |
| Figure 5 C.4 | 9 | 52 | 3.09 | 9.24 | 1.58 |
| Figure 5 C.5 | 3 | 4,237 | 4.89 | 22.4 | 2.19 |
| Figure 5 D.1 | 11,646 | 139,688 | 1.06 | 1.02 | -0.05 |
| Figure 5 D.2 | 21,225 | 97,960 | 1.05 | 1.02 | -0.04 |
| Figure 5 D.3 | 21,029 | 98,596 | 1.05 | 1.02 | -0.04 |
| Figure 5 D.4 | 19,654 | 91,007 | 1.04 | 1.01 | -0.04 |
| Figure 5 D.5 | 18,127 | 91,139 | 1.04 | 1.04 | 0.00 |
| Figure 5 E.1 | 21,225 | 97,960 | 1.05 | 1.08 | 0.04 |
| Figure 5 E.2 | 211 | 668 | 1.1 | 2.19 | 1.00 |
| Figure 5 E.3 | 46 | 774 | 0.618 | 1.24 | 1.00 |
| Figure 5 E.4 | 46 | 588 | 0.611 | 1.22 | 1.00 |
| Figure 5 E.5 | 97 | 100,972 | 1.48 | 2.95 | 1.00 |
| Figure 5 F.1 | 2 | 1,645 | 10.7 | 136 | 3.67 |
| Figure 5 F.2 | 10 | 2,345 | 7.16 | 51.2 | 2.84 |
| Figure 5 F.3 | 16 | 2,899 | 2.28 | 5.89 | 1.37 |
| Figure 5 F.4 | 3 | 3,470 | 4.27 | 27.5 | 2.69 |
| Figure 5 F.5 | 22 | 2,217 | 2.51 | 5.73 | 1.19 |
| Figure 5 G.1 | 11,646 | 139,688 | 1.06 | 1.06 | 0.00 |
| Figure 5 G.2 | 38 | 6,203 | 26.6 | 17 | -0.65 |
| Figure 5 G.3 | 38 | 6,203 | 26.6 | 13.3 | -1.00 |
| Figure 5 G.4 | 11,954 | 168,144 | 1.05 | 1.02 | -0.05 |
| Figure 5 G.5 | 11,954 | 168,144 | 1.05 | 1.05 | 0.00 |
| Figure 5 H.1 | 996 | 31,324 | 1.16 | 1.27 | 0.12 |
| Figure 5 H.2 | 168 | 113,454 | 1.36 | 2.73 | 1.00 |
| Figure 5 H.3 | 21,225 | 97,960 | 1.05 | 2.1 | 1.00 |
| Figure 5 H.4 | 21,029 | 98,596 | 1.05 | 2.1 | 1.00 |
| Figure 5 H.5 | 61 | 507 | 1.59 | 3.18 | 1.00 |
| Figure 5 I.1 | 3 | 3,379 | 2.93 | 19.1 | 2.70 |
| Figure 5 I.2 | 18,330 | 96,883 | 0.937 | 43.6 | 5.54 |
| Figure 5 I.3 | 19,597 | 98,154 | 1.05 | 43.6 | 5.37 |
| Figure 5 I.4 | 18,127 | 91,139 | 1.04 | 43.6 | 5.39 |
| Figure 5 I.5 | 12,353 | 65,773 | 0.942 | 43.6 | 5.53 |

**Panel E. Score movement and clinical role.**

| Selected row | Fixed LR | Implemented LR | Threshold proximity | Tier delta | Role |
| --- | ---: | ---: | ---: | ---: | --- |
| Figure 5 A.1 | 294 | 10^9.36 | 0.0761 | 1 | PS4 overcall |
| Figure 5 A.2 | 389 | 10^9.90 | 0.0453 | 0 | PS4 evidence strength unchanged |
| Figure 5 A.3 | 421 | 2.77e+04 | 0.0799 | 0 | PS4 evidence strength unchanged |
| Figure 5 A.4 | 273 | 10^9.26 | 0.109 | 1 | PS4 overcall |
| Figure 5 A.5 | 18.8 | 9.43e+03 | 0.00304 | 1 | PS4 overcall |
| Figure 5 B.1 | 22.9 | 2.95e+05 | 0.0871 | 1 | PS4 overcall |
| Figure 5 B.2 | 0.488 | 10^-156.61 | 0.00655 | -4 | PS4 undercall |
| Figure 5 B.3 | 0.023 | 0.00382 | 0.126 | 0 | PS4 evidence strength unchanged |
| Figure 5 B.4 | 4.61 | 13.5 | 0.0272 | 0 | PS4 evidence strength unchanged |
| Figure 5 B.5 | 0.0682 | 10^-19.95 | 0.106 | -2 | PS4 undercall |
| Figure 5 C.1 | 0.476 | 0.000224 | 0.00414 | -3 | PS4 undercall |
| Figure 5 C.2 | 0.0434 | 0.00814 | 0.0903 | 0 | PS4 evidence strength unchanged |
| Figure 5 C.3 | 0.00255 | 0.00072 | 0.0486 | 0 | PS4 evidence strength unchanged |
| Figure 5 C.4 | 3.01 | 0.301 | 0.115 | -2 | PS4 undercall |
| Figure 5 C.5 | 1.16 | 0.164 | 0.148 | -2 | PS4 undercall |
| Figure 5 D.1 | 218 | 10^7.98 | 0.207 | 1 | PS4 overcall |
| Figure 5 D.2 | 747 | 10^10.20 | 0.329 | 0 | PS4 evidence strength unchanged |
| Figure 5 D.3 | 565 | 10^9.66 | 0.207 | 0 | PS4 evidence strength unchanged |
| Figure 5 D.4 | 133 | 10^6.22 | 0.42 | 1 | PS4 overcall |
| Figure 5 D.5 | 46.4 | 1.99e+05 | 0.394 | 1 | PS4 overcall |
| Figure 5 E.1 | 30.2 | 9.83e+05 | 0.208 | 1 | PS4 overcall |
| Figure 5 E.2 | 0.11 | 10^-18.99 | 0.314 | -2 | PS4 undercall |
| Figure 5 E.3 | 0.00138 | 10^-6.54 | 0.314 | 0 | PS4 evidence strength unchanged |
| Figure 5 E.4 | 0.00146 | 10^-6.39 | 0.29 | 0 | PS4 evidence strength unchanged |
| Figure 5 E.5 | 0.0926 | 10^-10.09 | 0.239 | -2 | PS4 undercall |
| Figure 5 F.1 | 0.0284 | 3.68e-06 | 0.274 | -1 | PS4 undercall |
| Figure 5 F.2 | 0.00193 | 10^-12.13 | 0.17 | 0 | PS4 evidence strength unchanged |
| Figure 5 F.3 | 0.0251 | 0.00663 | 0.328 | 0 | PS4 evidence strength unchanged |
| Figure 5 F.4 | 0.0978 | 0.00104 | 0.262 | -2 | PS4 undercall |
| Figure 5 F.5 | 8.58 | 0.161 | 0.157 | -4 | PS4 undercall |
| Figure 5 G.1 | 115 | 10^7.68 | 0.484 | 1 | PS4 overcall |
| Figure 5 G.2 | 10^33.98 | 10^40.84 | 31.4 | 0 | PS4 evidence strength unchanged |
| Figure 5 G.3 | 10^33.99 | 10^40.84 | 31.4 | 0 | PS4 evidence strength unchanged |
| Figure 5 G.4 | 119 | 10^6.90 | 0.47 | 1 | PS4 overcall |
| Figure 5 G.5 | 62.8 | 10^6.61 | 0.525 | 1 | PS4 overcall |
| Figure 5 H.1 | 82.6 | 1.63e+03 | 0.627 | 1 | PS4 overcall |
| Figure 5 H.2 | 0.0179 | 10^-19.29 | 0.475 | -1 | PS4 undercall |
| Figure 5 H.3 | unstable | unstable | 317 | 0 | PS4 evidence strength unchanged |
| Figure 5 H.4 | unstable | unstable | 316 | 0 | PS4 evidence strength unchanged |
| Figure 5 H.5 | 0.0121 | 3.1e-05 | 0.627 | -1 | PS4 undercall |
| Figure 5 I.1 | 0.00946 | 0.000237 | 0.52 | -1 | PS4 undercall |
| Figure 5 I.2 | unstable | unstable | 2.86e+03 | 0 | PS4 evidence strength unchanged |
| Figure 5 I.3 | unstable | unstable | 2.42e+03 | 0 | PS4 evidence strength unchanged |
| Figure 5 I.4 | unstable | unstable | 2.88e+03 | 0 | PS4 evidence strength unchanged |
| Figure 5 I.5 | unstable | unstable | 5.91e+03 | 0 | PS4 evidence strength unchanged |

LR cells marked 'unstable' are censored under the retained numerical audit's single-tail underflow or magnitude-mismatch flags. This applies consistently to every flagged displayed tail; source values remain in the audit. Unflagged magnitudes are retained, including very small LRs. Tier assignments and the displayed Figure 5 trajectories are unchanged.
