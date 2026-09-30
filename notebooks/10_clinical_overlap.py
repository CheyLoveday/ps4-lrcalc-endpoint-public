#!/usr/bin/env python3
# %% [markdown]
# # Notebook: clinical_overlap
#
# This notebook renders the emitted section JSON for one section, then
# performs a digit-stray scan against the rendered prose and records
# quantity usage in the provenance sidecar.
from __future__ import annotations

from notebooks._runner import run_section_notebook


SECTION_ID = "clinical_overlap"
NOTEBOOK_NAME = "10_clinical_overlap"


# %% [markdown]
# ## Inputs and provenance context


# %%
run_section_notebook(SECTION_ID, NOTEBOOK_NAME)
