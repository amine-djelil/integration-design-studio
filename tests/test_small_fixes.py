"""v1.20.1 — archive/restore (T-E06), no local paths in errors (T-D02), document names (T-D03),
crash-safe writer lock (T-D06), loopback preview (T-D08)."""
import base64
import copy
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from iaf.model import FrameworkError, read_json
from iaf.pilot import Pilot, demo_input, document_name, extract_document
from iaf.review_workbench import ReviewWorkbench, example
from iaf.store import Store
from iaf.web import server


def code(test, expected, fn, *args, **kwargs):
    with test.assertRaises(FrameworkError) as caught:
        fn(*args, **kwargs)
    test.assertEqual(caught.exception.code, expected, str(caught.exception))
    return caught.exception


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_project_archive_is_reversible_and_checks_the_revision(self):
        app = Pilot(self.root, demonstration=True)
        record = app.create(demo_input())
        code(self, 'PROJECT_STALE', app.archive, record['id'], 2)
        note = app.archive(record['id'], 1)
        self.assertEqual((note['id'], note['revision']), (record['id'], 1))
        self.assertEqual(app.list(), [])
        self.assertEqual([a['id'] for a in app.archived()['archived']], [record['id']])
        code(self, 'NOT_FOUND', app.get, record['id'])
        restored = app.restore(record['id'])
        self.assertEqual((restored['id'], restored['revision'], restored['replay']['state']), (record['id'], 1, 'IDENTICAL'))
        self.assertFalse((app.project(record['id']) / 'archived.json').exists())
        self.assertEqual(app.archived()['archived'], [])
        code(self, 'NOT_FOUND', app.restore, record['id'])

    def test_review_archive_is_reversible(self):
        bench = ReviewWorkbench(self.root, demonstration=True)
        meta = bench.create(example())
        note = bench.archive(meta['id'])
        self.assertEqual(note['id'], meta['id'])
        self.assertEqual(bench.list()['cases'], [])
        self.assertEqual([a['id'] for a in bench.archived()['archived']], [meta['id']])
        code(self, 'NOT_FOUND', bench.get, meta['id'])
        self.assertEqual(bench.restore(meta['id'])['metadata']['id'], meta['id'])
        self.assertEqual(len(bench.list()['cases']), 1)


class PathAndNameTests(unittest.TestCase):
    def test_read_errors_do_not_disclose_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            exc = code(self, 'READ_ERROR', read_json, Path(tmp) / 'deep' / 'missing.json')
            self.assertNotIn(tmp, str(exc))
            self.assertIn('missing.json', str(exc))

    def test_unknown_project_is_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            code(self, 'NOT_FOUND', Pilot(tmp, demonstration=True).get, 'p-' + '0' * 32)

    def test_document_name_is_reduced_to_a_plain_file_name(self):
        self.assertEqual(document_name('../../etc/notes.txt'), 'notes.txt')
        self.assertEqual(document_name('C:\\Users\\x\\brief.md'), 'brief.md')
        self.assertEqual(document_name('a\x00b\x1f.txt'), 'ab.txt')
        for bad in ('', '..', '/', 'x' * 181, 3):
            code(self, 'DOCUMENT_NAME', document_name, bad)
        doc = extract_document({'name': '../../x.txt', 'content_base64': base64.b64encode(b'hello').decode()})
        self.assertEqual(doc['name'], 'x.txt')


class WriterLockTests(unittest.TestCase):
    def test_a_crashed_writer_does_not_block_the_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            Store.initialize(tmp)
            script = ('import os, sys\nfrom iaf.store import Store\ns = Store(sys.argv[1])\n'
                      'with s.transaction():\n    os._exit(9)\n')
            env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1])}
            done = subprocess.run([sys.executable, '-c', script, tmp], env=env, capture_output=True, timeout=60)
            self.assertEqual(done.returncode, 9, done.stderr)
            self.assertTrue((Path(tmp) / '.iaf.lock').exists())  # the stale file is still there…
            with Store(tmp).transaction():                   # …but it no longer blocks
                pass


class BindingAndHttpTests(unittest.TestCase):
    def test_preview_stays_on_loopback_unless_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            http_server = server(tmp, demonstration=True, preview=True)
            try:
                self.assertEqual(http_server.server_address[0], '127.0.0.1')
            finally:
                http_server.server_close()
            code(self, 'PREVIEW_DEMO_ONLY', server, tmp, demonstration=True, host='0.0.0.0')
            code(self, 'PREVIEW_DEMO_ONLY', server, tmp, preview=True, demonstration=False)
            code(self, 'HOST_INVALID', server, tmp, host='10.0.0.1')

    def test_archive_routes_and_path_free_errors(self):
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
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=60)
            try:
                conn.request(method, path, body=body, headers=headers)
                response = conn.getresponse()
                raw = response.read()
                return response.status, json.loads(raw)
            finally:
                conn.close()
        token = request('GET', '/api/bootstrap')[1]['token']
        status, body = request('GET', '/api/projects/p-' + '0' * 32, token=token)
        self.assertEqual((status, body['error']['code']), (404, 'NOT_FOUND'))
        self.assertNotIn(temp.name, json.dumps(body))
        status, record = request('POST', '/api/projects', demo_input(), token)
        self.assertEqual(status, 201)
        path = '/api/projects/' + record['id'] + '/archive'
        self.assertEqual(request('POST', path, {'expected_revision': 1}, token)[0], 422)
        self.assertEqual(request('POST', path, {'expected_revision': 1, 'confirmed': True}, token)[0], 200)
        self.assertEqual(request('GET', '/api/projects', token=token)[1]['projects'], [])
        self.assertEqual(len(request('GET', '/api/projects/archived', token=token)[1]['archived']), 1)
        status, restored = request('POST', '/api/projects/archived/' + record['id'] + '/restore', {'confirmed': True}, token)
        self.assertEqual((status, restored['id']), (200, record['id']))
        status, case = request('POST', '/api/review/cases', example(), token)
        self.assertEqual(status, 201)
        self.assertEqual(request('POST', '/api/review/cases/' + case['id'] + '/archive', {'confirmed': True}, token)[0], 200)
        self.assertEqual(len(request('GET', '/api/review/archived', token=token)[1]['archived']), 1)
        self.assertEqual(request('POST', '/api/review/archived/' + case['id'] + '/restore', {'confirmed': True}, token)[0], 200)


if __name__ == '__main__':
    unittest.main()
