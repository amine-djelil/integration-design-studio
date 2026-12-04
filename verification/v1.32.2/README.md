# Verification v1.32.2 — fixes from the counter-review of 1.32.1

`COUNTER-REVIEW-v1.32.1.md` is the counter-review (ChatGPT, read-only, synthetic data). It found CR-01 (blocker), CR-02 (major) and CR-03 (minor), plus an observation on compound files cut short. Each is now covered by tests that fail on 1.32.1:

| Finding | Test | On 1.32.1 | On 1.32.2 |
|---|---|---|---|
| CR-01 Bcc in `.msg` transport headers ending lines with a lone CR | `tests/test_email_bcc_canary.py` (new `mail-cr.msg`, `mail-lf.msg` with `bCc`/`BCC`) | 3 failures (canary found in the scrubbed bytes, the Design export and the review export) | OK |
| CR-02 image transcription at a slide that does not exist, or away from its embedded image | `tests/test_prefill_provenance_binding.py` `ImageProvenanceTests` | accepted, "rechecked against the dossier document" | refused `PROVENANCE_LOCATION_UNKNOWN`; an image that cannot be rechecked gives `AGAINST_DOSSIER_DOCUMENT_EXCEPT_IMAGE_TRANSCRIPTIONS_NOT_RECHECKED` |
| CR-03 guard blind to import aliases and tempfile | `tests/test_text_io_guard.py` | not flagged | flagged |
| Compound file cut short | `tests/test_cfb_mutants.py` `TruncatedFileTests` | missing bytes padded with zeros | refused when a stream's data is cut; cutting only padding reads the same |

| Check | Result |
|---|---|
| CI replay, CPython 3.13 (`ci-replay.txt`, `unittest-py313.txt`) | 23 / 23 steps; 1332 tests OK (skipped=7) |
| `unittest`, CPython 3.10 (`unittest-1332-py310.log`) | OK (skipped=11) |
| Windows emulation (`windows-emulation.txt`) | OK |
| jsdom e2e and e2e run as unit tests (`unittest-e2e-ui-prefill-bcc-canary.log`) | 16 browser flows plus the engine-upgrade replay OK; 14 OK |
| Wheel 1.32.2 in a fresh venv | installs, `design-demo` OK |
| Blind review kit rebuilt | `2811d434…`, unchanged |
| Documentation links | 0 broken (two deliberate `diagram.png` references in fixtures) |

Still not shown here: a native Windows run, real documents, external expert review.
