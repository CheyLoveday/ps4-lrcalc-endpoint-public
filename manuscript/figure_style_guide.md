# Main Figure Style Guide

This guide is the governing visual contract for the proposed main figure
redesign under `manuscript/figures/main_redesign_v2/`. It applies before a
replacement figure is promoted into `manuscript_manifest.yaml`.

## Core Rule

Each main figure must make one manuscript-level claim, and each panel must have
one data-backed job. Visual polish is secondary to matching the plotted geometry
to the scientific question.

Main figures must use:

- semantic color and marker mappings consistently across the figure set;
- descriptive axis names, with formulas moved into smaller secondary label text;
- direct labels for important mechanisms, regions, and exemplars;
- caption-level figure titles rather than titles embedded inside images;
- data geometry that adds mechanism, spatial structure, or cutoff-effect
  decomposition beyond the corresponding manuscript tables.

## Data-To-Claim Map

Every panel must have an auditable data-to-claim record in the figure render
metadata:

- `claim`
- `plot_type`
- `data_source`
- `x_variable`
- `y_variable`
- `x`
- `y`
- `encoding_variable`
- `foreground_definition`
- `background_definition`
- `highlighted_subset`
- `caption_sentence`

The data-to-claim map prevents decorative plotting. If a panel cannot state the
claim and source data in these fields, it is not ready for the main paper.

## Table Duplication Ban

No main figure may reproduce a main table as a categorical ranking plot.

If a figure panel has the same rows and values as Table 2 or Table 3, it must
add a mechanistic axis, spatial relationship, or decomposition geometry.
Otherwise, the material belongs in the table or supplement, not in a main
figure.

## Allowed Main Figure Geometries

- identity plot
- scatter or density scatter
- hexbin
- contour or filled contour
- heatmap, pcolormesh, or imshow
- phase plane
- tile matrix
- shared LR-axis trajectory
- LR-axis trajectory grid

## Forbidden Main Figure Geometries

- bar charts
- stacked bar charts
- horizontal bar charts
- histograms
- pie charts
- diagram-only figures
- ranked categorical scoreboards

Static main-figure renderer scans must fail on `.bar(`, `.barh(`, `.hist(`,
`.pie(`, or `fig.suptitle(`. Those encodings may be used only in
supplementary or exploratory renderers.

## Visibility Standards

- foreground disagreement markers must remain visible at 50 percent size;
- open-marker linewidth must be at least 1.3 pt;
- background alpha should not exceed 0.15 unless the plotted subset is sparse;
- direct labels must be readable at 50 percent size;
- color must not be the only differentiator for fixed vs implemented,
  comparator vs target, or concordant vs discordant rows.

Manual release review must render each main figure in grayscale and confirm that
the scientific contrast remains distinguishable by marker shape, line style, or
position.

## Figure-Specific Contract

### Figure 1

Use identity scatter geometry. Panels A and B must include a grey dashed
identity line. Panel B must highlight disagreement rows with large open
red/orange markers. Panel C must use a percentile-clipped or zoomed y-axis so
the pathogenicity-cutoff shift is visible.

### Figure 2

Use heatmaps and contours for threshold-level simulation consequences. The
top-cell overlay must be filtered or contour-based; it must not be a dense
unreadable cloud.

### Figure 3

Use one large target-gap by threshold-proximity landscape as the empirical
centerpiece, plus a high-risk-zone/context panel and a target-rule tile. Do not
split observed-row, external-anchor, and class-burden regimes into separate
main panels.

### Figure 4

Use phase-plane cutoff-effect-decomposition geometry. Include dashed reference
lines and direct labels for lower-OR-comparator-cutoff-dominated, mixed, and
pathogenic-enrichment-cutoff-dominated regions. Target rules must retain marker-shape
redundancy so their encoding survives grayscale conversion; variant-level
points are filled and class-burden points are open.
Use symlog scaling or an inset only if the untransformed phase plane hides the
mechanism.

### Figure 5

Use a 3x3 clinical PS4 evidence-cutoff shift grid. Columns encode target placement
relative to observed enrichment: target below or at the observed OR, target just
above the observed OR, and target far above the observed OR. Use the numeric
target gap for every rule, including dataset-derived anchors. Rows encode
threshold proximity using the minimum log10 distance of either fixed or
implemented score to any signed Tavtigian cutpoint: near (at most 0.15),
intermediate (above 0.15 and at most 0.45), and far (above 0.45).

Each cell contains selected row-level LR trajectories on the same shared log-LR
scale. Green points mark fixed-cutoff LR, red points mark implemented LR, and
grey dashed arrows mark the cutoff-induced LR shift. Orange open diamonds mark
threshold-crossing PS4 overcall or undercall. Grey low-alpha trajectories mark
shifts that leave assigned PS4 evidence strength unchanged. Values below
`1/800` or above `800` are plotted at the corresponding edge with a left- or
right-pointing censor triangle; archived values remain uncensored.

Cell annotations report total rows, tier shifts, overcalls, and undercalls from
the full cell. Displayed trajectories are deliberately selected high-contrast
examples and are not used to estimate rates. Supplementary Table S9 carries the selected rows and full cell summaries.

## Visual Abstract

The visual abstract and Figure 5 must use the locked Tavtigian LR cutpoints:
`2.08`, `4.3`, `18.7`, and `350`, plus reciprocal comparator-side markers where
shown. The neutral axis center is `LR = 1`, not a benign classification.

## Checklist

- [ ] Main figure count is exactly five.
- [ ] Every main figure has PNG plus SVG or PDF output.
- [ ] Every main figure has render metadata and a data-to-claim map.
- [ ] No production figure has an embedded internal title.
- [ ] No main renderer uses `.bar(`, `.barh(`, `.hist(`, `.pie(`, or `fig.suptitle(`.
- [ ] Captions, source-data paths, and output files are present.
- [ ] Figures are readable at 50 percent size.
- [ ] Grayscale/colorblind manual check is complete.
- [ ] Visual abstract and Figure 5 use the locked LR scale.
