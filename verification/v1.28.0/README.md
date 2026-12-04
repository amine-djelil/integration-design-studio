# Verification v1.28.0 (2026-11-11)

Run on a frozen copy of the v1.28.0 tree.

- `tools/check.py`: valid.
- `unittest`: 1014 tests OK under Python 3.13 (CI step 2) and Python 3.10 (`unittest-1014-py310.log`), skips are optional-dependency or environment guards.
- Local replay of the 23 CI steps: 23/23 OK (`ci-replay.txt`).
- jsdom end-to-end (all exit 0): review (`review-e2e.json`), archive, decision form, dossier bridge, i18n, organisation form, HLD/DD form, risk forms, topology starters, PPTX intake gaps on the realistic deck (`intake-gaps-e2e.json`), unified store with migration and rollback (`dossier-store-e2e.json`), Studio decision records with chain check (`studio-decision-e2e.json`), engine upgrade (`upgrade-e2e.txt`). The new scripts live in `tests/ui/`; the older ones are copied here.
- Wheel `integration_architecture_framework-1.28.0-py3-none-any.whl` built, installed in a clean venv: `iaf --version` 1.28.0, `design-demo` OK, brief catalogue, form scripts, French catalogues and the dossier store modules packaged.
- Relative links in the documentation: 0 broken.
- Blind review kit rebuilt from this tree: SHA-256 `c5f2e7d2c771d1c00db0aa4ba16bad7d15a0532a2857c0a418d582d02e0b9667`, identical to the packet.
