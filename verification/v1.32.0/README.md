# Verification v1.32.0 — emails as sources, LLM pre-fill of the Design need

Frozen tree: a git checkout of the release commit (some tests check behaviour inside a git repository).

| Check | Result |
|---|---|
| CI replay, CPython 3.13 (`ci-replay.txt`) | 23 / 23 steps; `unittest` 1287 tests OK |
| `unittest`, CPython 3.10 (`unittest-1287-py310.log`) | 1287 OK (skipped=11) |
| Windows emulation (`windows-emulation.txt`) | 1287 OK on a `core.autocrlf=true` checkout with cp1252/CRLF text defaults |
| jsdom e2e (`*-e2e.json`, `upgrade-e2e.txt`) | 16 browser flows OK, plus the engine-upgrade replay |
| e2e run as unit tests (`unittest-e2e-…-prefill.log`) | PDF + workbench LLM call, organisation form, all formats including `.eml`/`.msg`, search by meaning, and the new pre-fill flow (EN copy-paste with accept/edit/reject/override, FR server call with consent): 9 OK |
| Wheel 1.32.0 in a fresh venv | installs, `design-demo` OK, `spec.msg` read from the installed package |
| Blind review kit rebuilt | `2811d434…`, identical to the v1.29.1 packet |
| Documentation links | 0 broken (the two `diagram.png` references in `iaf/fixtures/documents/` are deliberate: a picture the fixture does not ship) |
| `tools/check.py` | passes, including the text I/O guard on the new code |

Integration notes: pre-fill now cites the email location (`{"part": 2}`, `{"attachment": 2, "page": 3}`) instead of a flat unit number, and the provenance check maps a saved location back to the index unit; covered by `test_email_proposal_cites_the_attachment_page`.
