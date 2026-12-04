# IAF v1.15.0 — Verification evidence (2026-11-06)

- Full test suite: `python -m unittest discover -s tests -q` → **570 tests, OK** (136.716s).
- Targeted test suite: `python -m unittest tests.test_architecture_benchmark -q` → **20 tests, OK**.
- Source and package hygiene: `python tools/check.py` → **valid**.
- YAML: workflow `.github/workflows/check.yml` parsed with PyYAML; benchmark job is defined.
- Python wheel: `pip wheel --no-deps --no-build-isolation .` → `integration_architecture_framework-1.15.0-py3-none-any.whl`.
- Wheel installed into independent directory with `pip install --no-deps --target ...`.
- CLI benchmark executed from `/tmp` against the installed wheel → **39/39 maintainer-authored synthetic expectations**, not expert accuracy.
- Package wheel includes **27 synthetic fixture files** and the architecture-benchmark JSON schema.
- 12/12 **exploratory counterfactual** observations (not part of the 570 automated tests).
- Zero independent reviews and zero automatic architecture approvals. The six organizational policies are imaginary.
- No confidential customer PPTX embedded in these v1.15 benchmark fixtures or verification results.
