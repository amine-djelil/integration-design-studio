# Verification v1.32.1 — fixes from an independent review

`review-reproductions/INDEPENDENT-REVIEW-v1.32.0.md` is the review (Codex, read-only, synthetic data) that reported findings F-01 to F-07 on 1.31.1 and 1.32.0. The reproduction scripts in `review-reproductions/` printed the defect on 1.32.0 and print REFUTED (or `False` / `None`) on 1.32.1:

| Finding | Script | Result on 1.32.1 |
|---|---|---|
| F-01 Bcc in the stored and exported original | `repro_f01.py <repo>` | `BCC_in_export_input_decoded False`, `BCC_files_under_root 0` |
| F-05 empty chain for a non-empty stream | `repro_f05_f06.py <repo>` | refused `DOCUMENT_TYPE` |
| F-06 compressed RTF size and MELA CRC | `repro_f05_f06.py <repo>` | `None` (rtf_not_read) for the three mutants; the valid sample still decodes |
| F-02 forged pre-fill provenance | `repro_f02.py` | `PROVENANCE_DOCUMENT_MISMATCH`, `PROVENANCE_REQUEST_MISMATCH` |
| F-03 location fallback | `repro_f03.py` | `PROVENANCE_LOCATION_UNKNOWN` |
| F-04 caller-chosen classification | `repro_f04.py` | `ASSIST_NOT_PREPARED`, `CLASSIFICATION_MISMATCH`; nothing sent (mock transport) |
| F-07 guard blind spots | `tests/test_text_io_guard.py` | guard flags `os.fdopen`, `io.open`, `codecs.open`, `Path.open()`, subprocess text output |

Frozen tree: a git checkout of the release commit.

| Check | Result |
|---|---|
| CI replay, CPython 3.13 (`ci-replay.txt`, `unittest-py313.txt`) | 23 / 23 steps; 1330 tests OK (skipped=7) |
| `unittest`, CPython 3.10 (`unittest-1330-py310.log`) | OK (skipped=11) |
| Windows emulation (`windows-emulation.txt`) | OK on a `core.autocrlf=true` checkout with cp1252/CRLF text defaults |
| jsdom e2e (`*-e2e.json`, `upgrade-e2e.txt`) | 16 browser flows OK, plus the engine-upgrade replay |
| e2e and canary run as unit tests (`unittest-e2e-ui-prefill-bcc-canary.log`) | 14 OK, including the pre-fill flow (pasted response labelled not verified, server call matched) and the Bcc canary across every path |
| Wheel 1.32.1 in a fresh venv | installs, `design-demo` OK |
| Blind review kit rebuilt | `2811d434…`, identical to the v1.29.1 packet |
| Documentation links | 0 broken (the two `diagram.png` references in `iaf/fixtures/documents/` are deliberate) |

Still not shown here: a native Windows run (the next GitHub Actions run on `windows-latest` is the proof), and behaviour on real, non-synthetic documents.
