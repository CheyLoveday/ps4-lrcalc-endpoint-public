# Preserve scientific baseline targets and their meanings; no gate substitution.
include Makefile

FORMAL_ASSURANCE_PYTHON ?= python3
.PHONY: verify-formal-assurance verify-medrxiv-package
verify-formal-assurance:
	$(FORMAL_ASSURANCE_PYTHON) scripts/release/public_formal.py --repo .

verify-medrxiv-package:
	$(FORMAL_ASSURANCE_PYTHON) -m scripts.release.public_package --repo .
