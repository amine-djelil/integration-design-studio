"""Windows sharing violations during a replace or a folder move (Windows CI, test_http_concurrency).

Windows refuses to replace a file, or move a folder, while another request holds a handle on it (a reader, or the
lock file of a writer that is about to refuse). The store retries for a short while; a violation that persists is a
retryable conflict (409), never an unreadable-input error (400).
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from iaf import store
from iaf.model import FrameworkError


class ReplaceRetryTests(unittest.TestCase):
    def flaky_replace(self, failures, winerror=32):
        calls = []
        real = os.replace

        def replace(source, target):
            calls.append((source, target))
            if len(calls) <= failures:
                error = PermissionError(13, 'The process cannot access the file because it is being used by another process')
                error.winerror = winerror  # set by Python on Windows; set by hand here
                raise error
            return real(source, target)
        return replace, calls

    def test_transient_violation_is_retried_then_succeeds(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / 'a', Path(folder) / 'b'
            source.write_bytes(b'x')
            replace, calls = self.flaky_replace(3)
            with mock.patch.object(store, 'REPLACE_RETRY_DELAYS', (0, 0, 0, 0)), \
                    mock.patch.object(store.os, 'replace', replace):
                store.replace_with_retry(source, target, 'PROJECT_BUSY')
            self.assertEqual(len(calls), 4)
            self.assertEqual(target.read_bytes(), b'x')

    def test_persistent_violation_is_a_conflict_or_the_original_error(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / 'a', Path(folder) / 'b'
            source.write_bytes(b'x')
            replace, calls = self.flaky_replace(99)
            with mock.patch.object(store, 'REPLACE_RETRY_DELAYS', (0, 0)), mock.patch.object(store.os, 'replace', replace):
                with self.assertRaises(FrameworkError) as ctx:
                    store.replace_with_retry(source, target, 'PROJECT_BUSY')
                self.assertEqual(ctx.exception.code, 'PROJECT_BUSY')
                self.assertEqual(len(calls), 3)
                with self.assertRaises(PermissionError):
                    store.replace_with_retry(source, target)
            self.assertTrue(source.exists())
            self.assertFalse(target.exists())

    def test_atomic_json_retries_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'value.json'
            replace, calls = self.flaky_replace(2)
            with mock.patch.object(store, 'REPLACE_RETRY_DELAYS', (0, 0, 0)), mock.patch.object(store.os, 'replace', replace):
                store.atomic_json(path, {'a': 1})
            self.assertEqual(len(calls), 3)
            self.assertEqual([p.name for p in Path(folder).iterdir()], ['value.json'])
            # A violation that persists is a retryable conflict (409), and the temporary file is removed.
            replace, calls = self.flaky_replace(99)
            with mock.patch.object(store, 'REPLACE_RETRY_DELAYS', (0,)), mock.patch.object(store.os, 'replace', replace):
                with self.assertRaises(FrameworkError) as ctx:
                    store.atomic_json(path, {'a': 2})
            self.assertEqual(ctx.exception.code, 'WORKSPACE_BUSY')
            self.assertEqual([p.name for p in Path(folder).iterdir()], ['value.json'])

    def test_access_refusals_are_not_reported_as_busy(self):
        # Review N-04: a persistent access refusal (winerror 5) is retried like a folder move with an open file,
        # then raised as it is; a POSIX permission error (no winerror) is never retried nor turned into a conflict.
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / 'a', Path(folder) / 'b'
            source.write_bytes(b'x')
            for winerror, attempts in ((5, 3), (None, 1)):
                replace, calls = self.flaky_replace(99, winerror)
                with self.subTest(winerror=winerror), mock.patch.object(store, 'REPLACE_RETRY_DELAYS', (0, 0)), \
                        mock.patch.object(store.os, 'replace', replace):
                    with self.assertRaises(PermissionError) as ctx:
                        store.replace_with_retry(source, target, 'PROJECT_BUSY')
                    self.assertNotIsInstance(ctx.exception, FrameworkError)
                    self.assertEqual(len(calls), attempts)

    def test_one_attempt_outside_windows(self):
        if os.name == 'nt':
            self.skipTest('retries are on for Windows')
        self.assertEqual(store.REPLACE_RETRY_DELAYS, ())


if __name__ == '__main__':
    unittest.main()


class RestoreKeepsTheArchiveNoteTests(unittest.TestCase):
    """Review N-05: a restore refused as busy leaves the archived dossier and its note as they were."""

    def test_busy_restore_keeps_the_note_then_a_retry_restores(self):
        import json
        from iaf.pilot import Pilot, demo_input
        with tempfile.TemporaryDirectory() as folder:
            app = Pilot(Path(folder))
            record = app.create(demo_input())
            app.archive(record['id'], record['revision'])
            archived = [row for row in app.archived()['archived'] if row['id'] == record['id']]
            self.assertEqual(len(archived), 1)
            real = os.replace

            def busy(source, target):
                error = PermissionError(13, 'sharing violation')
                error.winerror = 32
                raise error
            with mock.patch.object(store, 'REPLACE_RETRY_DELAYS', (0,)), mock.patch.object(store.os, 'replace', busy):
                with self.assertRaises(FrameworkError) as ctx:
                    app.restore(record['id'])
            self.assertEqual(ctx.exception.code, 'PROJECT_BUSY')
            note = [row for row in app.archived()['archived'] if row['id'] == record['id']][0]
            self.assertEqual(note, archived[0])
            self.assertIs(os.replace, real)
            restored = app.restore(record['id'])
            self.assertEqual(restored['revision'], record['revision'])
            self.assertEqual(app.archived()['archived'], [])
            self.assertFalse(any(Path(folder).rglob('archived.json')))
            json.dumps(restored)
