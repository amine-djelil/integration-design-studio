# Verification v1.30.0 (2026-11-11)

Run on a frozen copy of the v1.30.0 tree.

- `tools/check.py`: valid (now also fails on any drift between generated and published schemas).
- `unittest`: 1152 tests OK under Python 3.13 (CI step 2) and Python 3.10 (`unittest-1152-py310.log`); skips are optional-dependency or environment guards. `ssh-keygen` and LibreOffice were present, so the signature and rendering tests ran.
- Local replay of the 23 CI steps: 23/23 OK (`ci-replay.txt`). A first replay found a review read race (422 instead of 404 during an archive); it was fixed before this run.
- jsdom end-to-end (all exit 0): review, archive, decision form, dossier bridge, i18n, organisation form, HLD/DD form, risk forms, topology starters, Studio pattern catalogue (`patterns-e2e.json`), PPTX intake gaps and chart data, LLM visual reading, unified store with migration and rollback, Studio decision records, signed decisions (`signed-decision-e2e.json`), PDF intake and workbench model call with a mocked transport (`pdf-and-assist-call-e2e.txt`), engine upgrade.
- Wheel `integration_architecture_framework-1.30.0-py3-none-any.whl` built, installed in a clean venv: `iaf --version` 1.30.0, `design-demo` OK, PDF reader, signing, pattern catalogue and assist-call modules packaged.
- Relative links in the documentation: 0 broken.
- Blind review kit rebuilt from this tree: SHA-256 `2811d434a633f6641117585df6a4d7fe7f5c7b3a67d08e0159afbc36109fd56f`, identical to the v1.29.1 packet.
