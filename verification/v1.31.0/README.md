# Verification v1.31.0 (2026-11-12)

Run on a frozen copy of the v1.31.0 tree.

- `tools/check.py`: valid (published schemas equal the generated set).
- `unittest`: 1245 tests OK under Python 3.13 (CI step 2) and Python 3.10 (`unittest-1245-py310.log`); skips are optional-dependency or environment guards. `ssh-keygen` and LibreOffice were present.
- Local replay of the 23 CI steps: 23/23 OK (`ci-replay.txt`).
- jsdom end-to-end (all exit 0): review, archive, decision form, dossier bridge, i18n, organisation, HLD/DD and risk forms, topology starters, Studio pattern catalogue, PPTX intake gaps with chartex and text-visibility warnings, LLM visual reading, unified store with migration and rollback, Studio decision records, signed decisions, PDF intake, workbench model call, every document format in both entries and search by meaning (`pdf-call-formats-semantic-e2e.txt`), engine upgrade.
- Wheel `integration_architecture_framework-1.31.0-py3-none-any.whl` built, installed in a clean venv: `iaf --version` 1.31.0, `design-demo` OK, document intake, link import, embeddings and visibility modules and document fixtures packaged.
- Relative links in the documentation: 0 broken (the missing `diagram.png` in `iaf/fixtures/documents/spec.md` is intentional: it tests the "picture not read" gap).
- Blind review kit rebuilt from this tree: SHA-256 `2811d434a633f6641117585df6a4d7fe7f5c7b3a67d08e0159afbc36109fd56f`, identical to the v1.29.1 packet.
