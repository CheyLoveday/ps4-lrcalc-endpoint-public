#!/usr/bin/env python3
# %% [markdown]
# # Notebook: null_side
#
# This notebook renders the emitted section JSON for one section, then
# performs a digit-stray scan against the rendered prose and records
# quantity usage in the provenance sidecar.
from __future__ import annotations

from notebooks._runner import run_section_notebook


SECTION_ID = "null_side"
NOTEBOOK_NAME = "08_null_side"


# %% [markdown]
# ## Inputs and provenance context


# %%
run_section_notebook(SECTION_ID, NOTEBOOK_NAME)
