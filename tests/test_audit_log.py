"""T-D04: local hash-chained audit log."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from iaf import audit_log
from iaf.model import FrameworkError
from iaf.pilot import Pilot, demo_input

ROOT = Path(__file__).resolve().parents[1]


def decision_request(record):
    return {'run': record['run'], 'outcome': 'approve',
            'rationale': 'SYNTHETIC TEST ONLY: no real architecture approval.', 'confirmed': True,
            'resolutions': {f['rule_id']: 'SYNTHETIC TEST ONLY: assumption accepted for this fictional case.'
                            for f in record['findings'] if f['mandatory'] and f['method'] == 'human'
                            and f['status'] in ('NOT_EVALUATED', 'ADVISORY', 'FAIL')}}


class AuditLogUnitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def lines(self):
        return (self.root / audit_log.FILENAME).read_text(encoding='utf-8').splitlines()

    def write(self, lines):
        (self.root / audit_log.FILENAME).write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

    def test_no_log_is_reported(self):
        self.assertEqual(audit_log.verify(self.root)['status'], 'NO_LOG')

    def test_chain_is_intact_and_linked(self):
        a = audit_log.append(self.root, 'project.create', 'p-1', revision=1)
        b = audit_log.append(self.root, 'project.update', 'p-1', revision=2)
        self.assertEqual((a['seq'], b['seq']), (1, 2))
        self.assertEqual(a['prev_sha256'], audit_log.GENESIS)
        self.assertEqual(b['prev_sha256'], a['sha256'])
        report = audit_log.verify(self.root)
        self.assertEqual((report['status'], report['entries'], report['head_sha256']), ('INTACT', 2, b['sha256']))

    def test_modified_entry_is_detected(self):
        for i in range(3):
            audit_log.append(self.root, 'project.update', 'p-1', revision=i + 1)
        lines = self.lines()
        entry = json.loads(lines[1]); entry['details']['revision'] = 99
        lines[1] = json.dumps(entry)
        self.write(lines)
        self.assertEqual(audit_log.verify(self.root)['reason'], 'ENTRY_MODIFIED')

    def test_removed_and_reordered_entries_are_detected(self):
        for i in range(3):
            audit_log.append(self.root, 'project.update', 'p-1', revision=i + 1)
        lines = self.lines()
        self.write([lines[0], lines[2]])
        self.assertEqual(audit_log.verify(self.root)['reason'], 'SEQUENCE_GAP')
        self.write([lines[1], lines[0], lines[2]])
        self.assertEqual(audit_log.verify(self.root)['status'], 'BROKEN')

    def test_recomputed_single_entry_still_breaks_chain(self):
        for i in range(3):
            audit_log.append(self.root, 'project.update', 'p-1', revision=i + 1)
        lines = self.lines()
        entry = json.loads(lines[1]); entry['details']['revision'] = 99
        entry['sha256'] = audit_log._entry_digest(entry)
        lines[1] = json.dumps(entry)
        self.write(lines)
        report = audit_log.verify(self.root)
        self.assertEqual((report['reason'], report['line']), ('CHAIN_MISMATCH', 3))

    def test_garbage_line_is_detected(self):
        audit_log.append(self.root, 'project.create', 'p-1')
        self.write(self.lines() + ['not json'])
        self.assertEqual(audit_log.verify(self.root)['reason'], 'UNREADABLE_LINE')

    def test_unknown_event_and_nested_details_rejected(self):
        with self.assertRaises(FrameworkError):
            audit_log.append(self.root, 'project.delete', 'p-1')
        with self.assertRaises(FrameworkError):
            audit_log.append(self.root, 'project.create', 'p-1', text={'leak': 'document content'})

    def test_concurrent_appends_keep_one_chain(self):
        errors = []

        def worker(n):
            try:
                for i in range(15):
                    audit_log.append(self.root, 'project.update', 'p-' + str(n), revision=i)
            except Exception as exc:  # pragma: no cover - reported below
                errors.append(exc)
        threads = [threading.Thread(target=worker, args=(n,)) for n in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(audit_log.verify(self.root), {**audit_log.verify(self.root), 'status': 'INTACT', 'entries': 90})

    def test_concurrent_processes_keep_one_chain(self):
        code = ('import sys; from iaf import audit_log\n'
                'for i in range(20): audit_log.append(sys.argv[1], "review.export", "r-" + sys.argv[2], n=i)')
        procs = [subprocess.Popen([sys.executable, '-c', code, str(self.root), str(n)], cwd=ROOT) for n in range(4)]
        self.assertEqual([p.wait(timeout=60) for p in procs], [0] * 4)
        report = audit_log.verify(self.root)
        self.assertEqual((report['status'], report['entries']), ('INTACT', 80))


class AuditLogIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.app = Pilot(self.root, demonstration=True)

    def test_pilot_lifecycle_is_logged_without_content(self):
        data = demo_input()
        record = self.app.create(data)
        self.app.decide(record['id'], decision_request(record))
        self.app.export(record['id'])
        current = self.app.get(record['id'])
        self.app.archive(record['id'], current['revision'])
        self.app.restore(record['id'])
        events = [e['event'] for e in audit_log.read(self.root)]
        self.assertEqual(events, ['project.create', 'project.decide', 'project.export', 'project.archive', 'project.restore'])
        raw = (self.root / audit_log.FILENAME).read_text(encoding='utf-8')
        self.assertNotIn('SYNTHETIC TEST ONLY', raw)  # rationale never logged
        self.assertNotIn(str(data['values'].get('business_object', '\x00')), raw)
        self.assertEqual(audit_log.verify(self.root)['status'], 'INTACT')

    def test_failed_operation_is_not_logged(self):
        record = self.app.create(demo_input())
        with self.assertRaises(FrameworkError):
            self.app.update(record['id'], demo_input(), record['revision'])  # PROJECT_NO_CHANGE
        self.assertEqual([e['event'] for e in audit_log.read(self.root)], ['project.create'])

    def test_cli_verify_and_show(self):
        self.app.create(demo_input())
        run = lambda *a: subprocess.run([sys.executable, '-m', 'iaf', 'audit-log', *a, '--root', str(self.root)],
                                        cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        ok = run('verify')
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn('INTACT', ok.stdout)
        shown = run('show', '--limit', '5')
        self.assertIn('project.create', shown.stdout)
        path = self.root / audit_log.FILENAME
        path.write_text(path.read_text(encoding='utf-8').replace('project.create', 'project.update'), encoding='utf-8', newline='\n')
        self.assertEqual(run('verify').returncode, 1)


if __name__ == '__main__':
    unittest.main()
