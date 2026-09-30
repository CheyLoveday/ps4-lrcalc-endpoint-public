#!/usr/bin/env python3
# %% [markdown]
# # Notebook: replicate_divergence
#
# This notebook renders the emitted section JSON for one section, then
# performs a digit-stray scan against the rendered prose and records
# quantity usage in the provenance sidecar.
from __future__ import annotations

from notebooks._runner import run_section_notebook


SECTION_ID = "replicate_divergence"
NOTEBOOK_NAME = "09_replicate_divergence"


# %% [markdown]
# ## Inputs and provenance context


# %%
run_section_notebook(SECTION_ID, NOTEBOOK_NAME)
