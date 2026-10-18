# Original scientific/release targets retain their meanings.
include Makefile

FORMAL_ASSURANCE_PYTHON ?= python3
.PHONY: verify-formal-assurance verify-medrxiv-package qualify-frozen-p2-a3
verify-formal-assurance:
	$(FORMAL_ASSURANCE_PYTHON) scripts/release/public_formal.py --repo .

verify-medrxiv-package:
	$(FORMAL_ASSURANCE_PYTHON) -m scripts.release.public_package --repo .

# Run only in a disposable clone; evidence directory must be outside it.
qualify-frozen-p2-a3:
	@test -n "$(P2_A3_OUT)" || (echo 'Set P2_A3_OUT to an external evidence directory'; exit 2)
	$(FORMAL_ASSURANCE_PYTHON) -m scripts.release.frozen_p2_a3 --repo . --out "$(P2_A3_OUT)"
