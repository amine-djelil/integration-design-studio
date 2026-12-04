# Verification v1.29.1 (2026-11-11)

Run on a frozen copy of the v1.29.1 tree.

- `tools/check.py`: valid.
- `unittest`: 1062 tests OK under Python 3.13 (CI step 2) and Python 3.10 (`unittest-1062-py310.log`), skips are optional-dependency or environment guards.
- Local replay of the 23 CI steps: 23/23 OK (`ci-replay.txt`).
- jsdom end-to-end (all exit 0): review (`review-e2e.json`), archive, decision form, dossier bridge, i18n, organisation form, HLD/DD form, risk forms, topology starters, PPTX intake gaps and chart data on the realistic deck (`intake-gaps-e2e.json`), LLM visual reading with a mocked response (`visuals-e2e.json`), unified store with migration and rollback (`dossier-store-e2e.json`), Studio decision records with chain check (`studio-decision-e2e.json`), engine upgrade (`upgrade-e2e.txt`). The new scripts live in `tests/ui/`; the older ones are copied here.
- Wheel `integration_architecture_framework-1.29.1-py3-none-any.whl` built, installed in a clean venv: `iaf --version` 1.29.1, `design-demo` OK, brief catalogue, form scripts, French catalogues and the dossier store, chart-data and visual-reading modules packaged.
- Relative links in the documentation: 0 broken.
- Blind review kit rebuilt from this tree: SHA-256 `2811d434a633f6641117585df6a4d7fe7f5c7b3a67d08e0159afbc36109fd56f`, identical to the packet.
