# Verification v1.32.3 — the last three Windows CI failures

`github-windows-3.10-v1.32.1.log` is the GitHub Actions log of `check (windows-latest, 3.10)` on 1.32.1: 1330 tests run, 2 failures and 1 error (1.31.0 had 84).

| Failure on Windows | Cause | Fix and test |
|---|---|---|
| `test_fixtures_are_reproducible` (`spec.odt`) | `zipfile` records the creating system as 0 on Windows, 3 elsewhere | the six deterministic zip builders set 3; the Windows emulation now sets 0 by default, and reproduced the failure before the fix |
| `test_apply_then_rollback_restores_byte_identical_trees` | CPython 3.10.11 (last Windows installer of 3.10) has no tarfile `data` filter | `dossier_migration.safe_extract` checks members by hand where the filter is missing; `SafeExtractTests` covers it, and the rollback test also passes with the filter removed |
| `test_unsigned_records_stay_valid_and_show_the_command_and_hash_to_sign` | POSIX quoting of a Windows path; short (8.3) vs long temporary folder name | path quoted for the user's shell; the test compares resolved paths |

| Check | Result |
|---|---|
| CI replay, CPython 3.13 (`ci-replay.txt`, `unittest-py313.txt`) | 23 / 23 steps; 1333 tests OK (skipped=7) |
| `unittest`, CPython 3.10 (`unittest-1333-py310.log`) | OK (skipped=11) |
| Windows emulation (`windows-emulation.txt`) | OK |
| jsdom e2e, and e2e run as unit tests | all OK |
| Blind review kit | `2811d434…`, unchanged |

Still to be shown by the next GitHub Actions run: native `windows-latest` 3.10 and 3.12.
