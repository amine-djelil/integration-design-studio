"""T-A01 / ADR-032 — dossiers stay readable after an engine change; tampering still fails."""
import contextlib
import http.client
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

import iaf
from iaf.design import inspect_document, verify_document
from iaf.engine import fingerprint
from iaf.model import FrameworkError
from iaf.pilot import Pilot, demo_input
from iaf.service import replay
from iaf.store import Store
from iaf.web import server

NEW_ENGINE = 'e' * 64


@contextlib.contextmanager
def newer_engine():
    """Simulate an upgraded package: every module that pins the executor sees a new fingerprint."""
    with patch('iaf.engine.fingerprint', return_value=NEW_ENGINE), \
         patch('iaf.service.fingerprint', return_value=NEW_ENGINE), \
         patch('iaf.design.fingerprint', return_value=NEW_ENGINE):
        yield


@contextlib.contextmanager
def different_pilot_findings():
    """Simulate code that computes another result for the same inputs."""
    import iaf.pilot
    original = iaf.pilot.findings

    def altered(store, dossier_ref):
        rows = original(store, dossier_ref)
        rows[0] = {**rows[0], 'message': rows[0]['message'] + ' (wording changed by a newer engine)'}
        return rows
    with patch('iaf.pilot.findings', altered):
        yield


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = Pilot(self.temp.name, demonstration=True)
        self.record = self.app.create(demo_input())

    def code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected, str(caught.exception))

    def document(self, record=None):
        record = record or self.app.get(self.record['id'])
        return Path(self.temp.name) / 'dossiers' / record['id'] / record['history'][-1]['document']

    def decision_request(self, record, outcome='defer'):
        return {'run': record['run'], 'outcome': outcome, 'confirmed': True, 'resolutions': {},
                'rationale': 'SYNTHETIC TEST ONLY: no real architecture decision.'}


class SameEngineTests(Base):
    def test_current_engine_reads_identical_and_refuses_a_pointless_rerun(self):
        record = self.app.get(self.record['id'])
        self.assertEqual(record['replay']['state'], 'IDENTICAL')
        self.assertFalse(record['replay']['rerun_required'])
        self.assertEqual(record['replay']['recorded_engine'], fingerprint())
        self.code('PROJECT_NO_CHANGE', self.app.rerun, record['id'], 1)
        self.assertEqual(self.app.list()[0]['replay'], 'IDENTICAL')

    def test_tampering_under_the_same_engine_is_still_an_integrity_failure(self):
        with different_pilot_findings():
            self.code('ANALYSIS_MISMATCH', self.app.get, self.record['id'])
            self.code('ANALYSIS_MISMATCH', inspect_document, self.document(self.record))
            row = self.app.list()[0]
        self.assertEqual(row['mode'], 'IntegrityError')
        self.assertEqual(row['error']['code'], 'ANALYSIS_MISMATCH')  # T-A06: the cause is reported


class EngineChangedResultIdenticalTests(Base):
    def test_dossier_stays_readable_exportable_and_decidable(self):
        before = self.app.get(self.record['id'])
        with newer_engine():
            record = self.app.get(self.record['id'])
            self.assertEqual(record['replay']['state'], 'IDENTICAL_UNDER_CURRENT_ENGINE')
            self.assertEqual(record['replay']['recorded_engine'], before['replay']['recorded_engine'])
            self.assertEqual(record['replay']['current_engine'], NEW_ENGINE)
            self.assertEqual(record['findings'], before['findings'])
            self.assertEqual(record['ready_for_review'], before['ready_for_review'])
            row = self.app.list()[0]
            self.assertEqual((row['mode'], row['replay']), (before['mode'], 'IDENTICAL_UNDER_CURRENT_ENGINE'))
            with zipfile.ZipFile(io.BytesIO(self.app.export(record['id']))) as archive:
                report = archive.read('DESIGN.md').decode()
            self.assertIn('the current engine recomputes it identically', report)
            decided = self.app.decide(record['id'], self.decision_request(record))
            self.assertEqual(decided['decisions'][0]['content']['outcome'], 'defer')

    def test_strict_replay_remains_the_default(self):
        record = self.app.get(self.record['id'])
        store = Store(self.document(record).parent / 'workspace')
        with newer_engine():
            self.code('RUN_MISMATCH', replay, store, record['run'])
            self.code('DESIGN_REPLAY', verify_document, self.document(record))
            relaxed = replay(store, record['run'], allow_engine_change=True)
            self.assertEqual(relaxed['replay'], 'IDENTICAL_UNDER_CURRENT_ENGINE')
            self.assertTrue(verify_document(self.document(record), allow_engine_change=True)['identical'])

    def test_rerun_records_the_engine_it_replaces(self):
        old = self.app.get(self.record['id'])
        with newer_engine():
            record = self.app.rerun(self.record['id'], 1)
            self.assertEqual(record['revision'], 2)
            self.assertEqual(record['replay']['state'], 'IDENTICAL')
            entry = record['history'][-1]
            self.assertEqual((entry['reason'], entry['previous_engine'], entry['previous_replay_state']),
                             ('ENGINE_RERUN', old['replay']['recorded_engine'], 'IDENTICAL_UNDER_CURRENT_ENGINE'))
            self.assertEqual(entry['input_sha256'], old['history'][-1]['input_sha256'])
            self.assertFalse(record['changes'])
            self.code('PROJECT_STALE', self.app.rerun, self.record['id'], 1)
            self.code('PROJECT_NO_CHANGE', self.app.rerun, self.record['id'], 2)


class EngineChangedResultChangedTests(Base):
    def test_archived_result_is_shown_but_cannot_carry_a_new_decision(self):
        first = self.app.decide(self.record['id'], self.decision_request(self.app.get(self.record['id'])))
        with newer_engine(), different_pilot_findings():
            record = self.app.get(self.record['id'])
            self.assertEqual(record['replay']['state'], 'CHANGED_UNDER_CURRENT_ENGINE')
            self.assertTrue(record['replay']['rerun_required'])
            self.assertEqual(record['replay']['divergence']['code'], 'ENGINE_RESULT_CHANGED')
            self.assertEqual(record['findings'], first['findings'])  # archive shown as recorded
            self.assertFalse(record['ready_for_review'])
            self.assertFalse(record['decisions'][0]['approval_applies'])
            self.assertIn('rerun', record['decisions'][0]['engine_note'])
            self.code('ENGINE_RESULT_CHANGED', self.app.decide, record['id'], self.decision_request(record))
            with zipfile.ZipFile(io.BytesIO(self.app.export(record['id']))) as archive:
                self.assertIn('the current engine computes a different result', archive.read('DESIGN.md').decode())
            rerun = self.app.rerun(record['id'], 1)
            self.assertEqual(rerun['replay']['state'], 'IDENTICAL')
            self.assertEqual(rerun['history'][-1]['previous_replay_state'], 'CHANGED_UNDER_CURRENT_ENGINE')
            self.assertNotEqual(rerun['run'], record['run'])
            self.assertTrue(any('wording changed by a newer engine' in f['message'] for f in rerun['findings']))
            self.assertFalse(rerun['decisions'])  # the earlier decision stays attached to revision 1 only
            self.app.decide(rerun['id'], self.decision_request(rerun))


class RealSourceChangeTests(unittest.TestCase):
    """The audit reproduction (probe_upgrade.py): one comment line in an unrelated module."""

    def test_comment_in_unrelated_module_keeps_projects_readable(self):
        work = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, work, True)
        package = Path(iaf.__file__).parent
        copy = work / 'pkg'
        shutil.copytree(package, copy / 'iaf', ignore=shutil.ignore_patterns('__pycache__'))
        root = work / 'projects'
        record = Pilot(root, demonstration=True).create(demo_input())
        with (copy / 'iaf' / 'demo.py').open('a', encoding='utf-8', newline='\n') as handle:
            handle.write('\n# upgrade probe: comment only\n')
        script = ('import json, io, zipfile, sys\n'
                  'from iaf.pilot import Pilot\n'
                  'from iaf.engine import fingerprint\n'
                  'app = Pilot(sys.argv[1], demonstration=True)\n'
                  'row = app.list()[0]\n'
                  'record = app.get(sys.argv[2])\n'
                  'names = zipfile.ZipFile(io.BytesIO(app.export(sys.argv[2]))).namelist()\n'
                  'print(json.dumps({"mode": row["mode"], "replay": record["replay"]["state"], '
                  '"engine": fingerprint(), "exported": "DESIGN.md" in names}))\n')
        env = {**os.environ, 'PYTHONPATH': str(copy)}
        done = subprocess.run([sys.executable, '-c', script, str(root), record['id']], capture_output=True, text=True,
                              env=env, cwd=work, timeout=120, encoding='utf-8')
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        result = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertNotEqual(result['engine'], fingerprint())  # the copy really is another executor
        self.assertEqual(result['mode'], record['mode'])
        self.assertEqual(result['replay'], 'IDENTICAL_UNDER_CURRENT_ENGINE')
        self.assertTrue(result['exported'])


class RerunHttpTests(unittest.TestCase):
    def test_rerun_endpoint_requires_confirmation_and_expected_revision(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        http_server = server(temp.name, demonstration=True)
        thread = threading.Thread(target=http_server.serve_forever, daemon=True); thread.start()
        self.addCleanup(lambda: (http_server.shutdown(), http_server.server_close(), thread.join()))
        port = http_server.server_port

        def request(method, path, data=None, token=None):
            headers = {'Host': '127.0.0.1:' + str(port)}
            if token:
                headers['X-IAF-Token'] = token
            body = None
            if data is not None:
                headers['Content-Type'] = 'application/json'; body = json.dumps(data)
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
            try:
                conn.request(method, path, body=body, headers=headers)
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()
        token = request('GET', '/api/bootstrap')[1]['token']
        status, record = request('POST', '/api/projects', demo_input(), token)
        self.assertEqual(status, 201)
        path = '/api/projects/' + record['id'] + '/rerun'
        self.assertEqual(request('POST', path, {'expected_revision': 1}, token)[0], 422)
        status, body = request('POST', path, {'expected_revision': 1, 'confirmed': True}, token)
        self.assertEqual((status, body['error']['code']), (422, 'PROJECT_NO_CHANGE'))
        with newer_engine():
            status, body = request('POST', path, {'expected_revision': 1, 'confirmed': True}, token)
        self.assertEqual(status, 200, body)
        self.assertEqual(body['history'][-1]['reason'], 'ENGINE_RERUN')


if __name__ == '__main__':
    unittest.main()
