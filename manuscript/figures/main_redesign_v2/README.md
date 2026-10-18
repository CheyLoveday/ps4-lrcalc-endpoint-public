# Main figure redesign review pack v2

This folder contains the promoted, data-driven main figure set for the
manuscript. `manuscript_manifest.yaml` packages the reviewed PNGs from this
directory into the manuscript-facing figure set.

Rendered by:

```bash
uv run python -m scripts.pipeline.render_main_figure_redesigns
```

Review entry point:

- `main_figure_redesign_v2_contact_sheet.png`
- `main_figure_redesign_v2_contact_sheet_50pct.png`
- `main_figure_redesign_v2_contact_sheet_grayscale.png`

Plot rules applied:

- no diagram-only main figures;
- no bar charts, stacked bar charts, histograms, or ranked categorical scoreboards;
- no production figure titles embedded inside images;
- figures use identity scatter, heatmap/contour, scatter, phase-plane, matrix/tile, and LR-axis trajectory plots;
- exact table values remain in the manuscript tables, not duplicated as bars.
- every figure emits a `.render.json` data-to-claim map.
- native canvases are 6.8 inches wide with an 8.4-point minimum text size;
  each render record reports the actual cropped width and effective minimum
  text size when embedded at 5.833 or 6.5 inches. Publication-scale layouts
  use a 2-by-2 Figure 2, full-width Figure 3A above B/C, stacked Figure 4A/B,
  and the unchanged 3-by-3 Figure 5. Abbreviated direct labels are explained
  by the manuscript captions; data, limits and selection rules are unchanged.

Proposed figure spine:

1. Cutoff-dependence identity and empirical cutoff-shift points.
2. Finite-sample disagreement heatmaps and top-cell geometry overlay.
3. Empirical target-gap by threshold-proximity vulnerability landscape.
4. Four-way cutoff-effect phase plane.
5. Shared LR-axis clinical worked examples.

Primary sources are listed in `review_pack_manifest.json`.
