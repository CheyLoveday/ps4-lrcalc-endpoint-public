# Publication wrapper: preserve the scientific baseline Makefile byte-for-byte.
include Makefile

FORMAL_ASSURANCE_PYTHON ?= python3
.PHONY: verify-formal-assurance
verify-formal-assurance:
	$(FORMAL_ASSURANCE_PYTHON) scripts/release/public_formal.py --repo .
