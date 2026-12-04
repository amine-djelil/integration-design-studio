# Verification v1.31.1 — Windows fix

Source of the problem: `github-windows-3.12-v1.31.0.log`, the GitHub Actions log of `check (windows-latest, 3.12)` on v1.31.0 (1213 tests run, 44 failures, 40 errors; the other matrix jobs were cancelled by fail-fast, not failed).

How Windows was reproduced on Linux:
- a clone with `git -c core.autocrlf=true clone` (what `actions/checkout` does on Windows);
- `windows-emulation-sitecustomize.py` on `PYTHONPATH`: text-mode `open`, `Path.read_text` and `Path.write_text` default to cp1252 and write CRLF, as on Windows.

| Check | Result |
|---|---|
| Emulated Windows, v1.31.0 (`windows-emulation-before.txt`) | 80 failing tests, all 80 among the 84 of the real log. The 4 others are explained and fixed: 3 CRLF-converted `spec.*` fixtures in `test_document_formats` (covered by `* -text`) and backslash path keys in `test_chart_data` (fixed with `as_posix()`; the emulation does not change `os.sep`). |
| Emulated Windows, v1.31.1, Windows-style checkout (0 CRLF files) | `windows-emulation-after.txt`: 1245 tests OK (skipped=6) |
| CI replay, CPython 3.13 (`ci-replay.txt`) | 23 / 23 |
| `unittest`, CPython 3.10 (`unittest-1245-py310.log`) | 1245 OK (skipped=10) |
| Wheel 1.31.1 in a fresh venv | installs, `iaf.__version__ == 1.31.1`, `design-demo` OK |
| `tools/check.py` | passes, including the new platform-neutral text I/O guard |

The real confirmation is the next GitHub Actions run on `windows-latest` (3.10 and 3.12).
