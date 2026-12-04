# Verification v1.27.1 (2026-11-11)

Run on a frozen copy of the v1.27.1 tree.

- `tools/check.py`: valid.
- `unittest`: 978 tests OK under Python 3.13 (CI step 2) and Python 3.10 (`unittest-978-py310.log`), skips are optional-dependency or environment guards.
- Local replay of the 23 CI steps: 23/23 OK (`ci-replay.txt`).
- jsdom end-to-end (all exit 0): review (`review-e2e.json`), archive, decision form, dossier bridge, i18n, organisation form, HLD/DD form, risk forms, topology starters, unified store with migration and rollback (`dossier-store-e2e.json`), Studio decision records with chain check (`studio-decision-e2e.json`), engine upgrade (`upgrade-e2e.txt`). The new scripts live in `tests/ui/`; the older ones are copied here.
- Wheel `integration_architecture_framework-1.27.1-py3-none-any.whl` built, installed in a clean venv: `iaf --version` 1.27.1, `design-demo` OK, brief catalogue, form scripts, French catalogues and the dossier store modules packaged.
- Relative links in the documentation: 0 broken.
