"""T-F06 (HTTP part): concurrent browser clients against a real local server.

A real ``iaf.web.server`` listens on 127.0.0.1 (synthetic-only mode, temporary root) and up to
ten threads hit it through ``http.client``. Every answer must be a well-formed JSON response with
an expected status: a lost race is a 404/409 with a stable code, never a dropped connection, a
5xx or a generic storage error. At the end no dossier is lost or duplicated and the audit chain
is intact.
"""
import http.client
import json
import tempfile
import threading
import unittest

from iaf import audit_log
from iaf.pilot import demo_input
from iaf.web import server

CLIENTS = 10
RACE_CODES = {'PROJECT_STALE', 'PROJECT_BUSY'}


class LocalServer:
    def __init__(self, root):
        self.http = server(root, 0, demonstration=True)
        self.port = self.http.server_port
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        status, body = self.call('GET', '/api/bootstrap', token=False)
        assert status == 200, body
        self.token = body['token']

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=10)

    def call(self, method, path, data=None, token=True):
        """One request on a fresh connection; returns (status, decoded JSON body).

        Transport failures (the handler crashed and the connection dropped) are returned as
        status 0 so that the assertions report them instead of a thread swallowing them."""
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=120)
        headers = {}
        if token:
            headers['X-IAF-Token'] = self.token
        body = None
        if data is not None:
            body = json.dumps(data).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            raw = response.read()
            mime = response.getheader('Content-Type', '')
            if mime.startswith('application/json'):
                return response.status, json.loads(raw.decode('utf-8'))
            return response.status, {'raw_bytes': len(raw), 'mime': mime}
        except (OSError, http.client.HTTPException, ValueError) as exc:
            return 0, {'transport_error': type(exc).__name__ + ': ' + str(exc)[:200]}
        finally:
            connection.close()


def race(target, count=CLIENTS):
    """Run ``target(n)`` in ``count`` threads released together; returns results in order."""
    # A client still blocked after the join timeout is reported as a transport error, not as a TypeError.
    results = [(0, {'transport_error': 'CLIENT: no answer before the join timeout'})] * count
    barrier = threading.Barrier(count)

    def run(n):
        barrier.wait()
        try:
            results[n] = target(n)
        except Exception as exc:  # a test helper defect must not hide as a missing result
            results[n] = (0, {'transport_error': 'CLIENT:' + type(exc).__name__ + ': ' + str(exc)[:200]})
    threads = [threading.Thread(target=run, args=(n,)) for n in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=300)
    return results


def variant(n):
    data = demo_input()
    data['values']['business_object'] = 'Synthetic concurrent order ' + str(n)
    return data


def code(body):
    return (body.get('error') or {}).get('code')


class HttpConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server = LocalServer(self.tmp.name)
        self.addCleanup(self.server.close)
        self.call = self.server.call

    # -- helpers -------------------------------------------------------------------------
    def assertWellFormed(self, results, allowed):
        """Every response is JSON with an allowed status; errors carry a stable code."""
        for status, body in results:
            self.assertNotEqual(status, 0, body)
            self.assertLess(status, 500, body)
            self.assertIn(status, allowed, body)
            if status >= 400:
                self.assertIsInstance(code(body), str, body)
                self.assertNotEqual(code(body), 'REQUEST_ERROR', body)

    def create(self, n=0):
        status, body = self.call('POST', '/api/projects', variant(n))
        self.assertEqual(status, 201, body)
        return body

    def active_ids(self):
        status, body = self.call('GET', '/api/projects')
        self.assertEqual(status, 200, body)
        ids = [p['id'] for p in body['projects']]
        self.assertEqual(len(ids), len(set(ids)), 'duplicated active project')
        return set(ids)

    def archived_ids(self):
        status, body = self.call('GET', '/api/projects/archived')
        self.assertEqual(status, 200, body)
        ids = [p['id'] for p in body['archived']]
        self.assertEqual(len(ids), len(set(ids)), 'duplicated archived project')
        return set(ids)

    def assertAuditIntact(self, entries=None):
        report = audit_log.verify(self.tmp.name)
        self.assertEqual(report['status'], 'INTACT', report)
        if entries is not None:
            self.assertEqual(report['entries'], entries, report)
        return [row['event'] for row in audit_log.read(self.tmp.name)]

    # -- tests ---------------------------------------------------------------------------
    def test_listen_backlog_admits_every_simultaneous_client(self):
        # socketserver's default backlog (5) is below CLIENTS: on macOS the overflowing
        # connections are reset while the accept loop lags (slow VM), which made this module flaky.
        self.assertGreaterEqual(self.server.http.request_queue_size, 2 * CLIENTS)

    def test_concurrent_creates_with_index_reads(self):
        def act(n):
            if n % 2:
                return self.call('GET', '/api/dossiers')
            return self.call('POST', '/api/projects', variant(n))
        results = race(act)
        self.assertWellFormed(results, {200, 201})
        created = {body['id'] for status, body in results if status == 201}
        self.assertEqual(len(created), CLIENTS // 2)
        for status, body in results:
            if status == 200:  # a read during the writes sees a consistent, duplicate-free index
                ids = [row['id'] for row in body['dossiers']]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(set(ids) <= created, body)
                self.assertEqual(body['counts']['design'], len(ids))
        self.assertEqual(self.active_ids(), created)
        status, index = self.call('GET', '/api/dossiers')
        self.assertEqual({row['id'] for row in index['dossiers'] if row['kind'] == 'design'}, created)
        self.assertEqual(self.assertAuditIntact(CLIENTS // 2), ['project.create'] * (CLIENTS // 2))

    def test_same_revision_updates_admit_exactly_one_winner(self):
        record = self.create()

        def act(n):
            return self.call('POST', '/api/projects/' + record['id'] + '/revisions',
                             {'input': variant(100 + n), 'expected_revision': record['revision']})
        results = race(act)
        self.assertWellFormed(results, {200, 409})
        winners = [body for status, body in results if status == 200]
        self.assertEqual(len(winners), 1, results)
        self.assertTrue({code(body) for status, body in results if status == 409} <= RACE_CODES, results)
        status, final = self.call('GET', '/api/projects/' + record['id'])
        self.assertEqual(status, 200, final)
        self.assertEqual(final['revision'], record['revision'] + 1)
        self.assertEqual([h['revision'] for h in final['history']], list(range(1, final['revision'] + 1)))
        self.assertEqual(final['input']['values']['business_object'],
                         winners[0]['input']['values']['business_object'])
        self.assertEqual(self.active_ids(), {record['id']})
        self.assertEqual(self.assertAuditIntact(2), ['project.create', 'project.update'])

    def test_concurrent_archive_of_one_project_archives_it_once(self):
        record = self.create()

        def act(n):
            return self.call('POST', '/api/projects/' + record['id'] + '/archive',
                             {'expected_revision': record['revision'], 'confirmed': True})
        results = race(act)
        self.assertWellFormed(results, {200, 404, 409})
        self.assertEqual(sum(status == 200 for status, _ in results), 1, results)
        self.assertEqual(self.active_ids(), set())
        self.assertEqual(self.archived_ids(), {record['id']})
        self.assertEqual(self.assertAuditIntact(2), ['project.create', 'project.archive'])

    def test_concurrent_restore_of_one_project_restores_it_once(self):
        record = self.create()
        status, body = self.call('POST', '/api/projects/' + record['id'] + '/archive',
                                 {'expected_revision': record['revision'], 'confirmed': True})
        self.assertEqual(status, 200, body)

        def act(n):
            return self.call('POST', '/api/projects/archived/' + record['id'] + '/restore', {'confirmed': True})
        results = race(act)
        self.assertWellFormed(results, {200, 404, 409})
        self.assertEqual(sum(status == 200 for status, _ in results), 1, results)
        self.assertEqual(self.active_ids(), {record['id']})
        self.assertEqual(self.archived_ids(), set())
        status, restored = self.call('GET', '/api/projects/' + record['id'])
        self.assertEqual((status, restored['revision']), (200, record['revision']))
        self.assertEqual(self.assertAuditIntact(3), ['project.create', 'project.archive', 'project.restore'])

    def test_archive_restore_update_mix_keeps_each_project_in_one_place(self):
        records = [self.create(n) for n in range(3)]

        def act(n):
            record = records[n % 3]
            kind = n // 3  # 0: archive, 1: update, 2: restore, 3: index read
            if kind == 0:
                return self.call('POST', '/api/projects/' + record['id'] + '/archive',
                                 {'expected_revision': record['revision'], 'confirmed': True})
            if kind == 1:
                return self.call('POST', '/api/projects/' + record['id'] + '/revisions',
                                 {'input': variant(200 + n), 'expected_revision': record['revision']})
            if kind == 2:
                return self.call('POST', '/api/projects/archived/' + record['id'] + '/restore', {'confirmed': True})
            return self.call('GET', '/api/dossiers')
        results = race(act)
        self.assertWellFormed(results, {200, 404, 409})
        ids = {r['id'] for r in records}
        active, archived = self.active_ids(), self.archived_ids()
        self.assertEqual(active | archived, ids, 'a project was lost')
        self.assertEqual(active & archived, set(), 'a project is both active and archived')
        events = self.assertAuditIntact()
        self.assertEqual(events.count('project.create'), 3)
        successes = sum(status == 200 for status, _ in results[:9])
        self.assertEqual(len(events) - 3, successes, 'every successful mutation is logged exactly once')

    def test_concurrent_review_creations_and_review_archive_races(self):
        status, example = self.call('GET', '/api/review/example')
        self.assertEqual(status, 200, example)

        def act(n):
            if n % 3 == 2:
                return self.call('GET', '/api/dossiers')
            return self.call('POST', '/api/review/cases', example)
        results = race(act)
        self.assertWellFormed(results, {200, 201})
        created = [body['id'] for status, body in results if status == 201]
        self.assertEqual(len(created), sum(n % 3 != 2 for n in range(CLIENTS)))
        self.assertEqual(len(created), len(set(created)))
        status, index = self.call('GET', '/api/dossiers')
        self.assertEqual(status, 200, index)
        self.assertEqual(sorted(row['id'] for row in index['dossiers'] if row['kind'] == 'review'), sorted(created))
        self.assertEqual(index['counts']['review'], len(created))

        target = created[0]
        results = race(lambda n: self.call('POST', '/api/review/cases/' + target + '/archive', {'confirmed': True}))
        self.assertWellFormed(results, {200, 404, 409})
        self.assertEqual(sum(status == 200 for status, _ in results), 1, results)
        results = race(lambda n: self.call('POST', '/api/review/archived/' + target + '/restore', {'confirmed': True}))
        self.assertWellFormed(results, {200, 404, 409})
        self.assertEqual(sum(status == 200 for status, _ in results), 1, results)
        status, index = self.call('GET', '/api/dossiers')
        self.assertEqual(sorted(row['id'] for row in index['dossiers'] if row['kind'] == 'review'), sorted(created))
        status, archived = self.call('GET', '/api/dossiers/archived')
        self.assertEqual((status, archived['archived']), (200, []))
        events = self.assertAuditIntact()
        self.assertEqual(events.count('review.create'), len(created))
        self.assertEqual((events.count('review.archive'), events.count('review.restore')), (1, 1))

    # -- ADR-033 step 3: per-review lock ---------------------------------------------------
    def review(self):
        status, example = self.call('GET', '/api/review/example')
        self.assertEqual(status, 200, example)
        status, meta = self.call('POST', '/api/review/cases', example)
        self.assertEqual(status, 201, meta)
        return meta

    def test_concurrent_review_decisions_admit_exactly_one_winner(self):
        meta = self.review()

        def act(n):
            return self.call('POST', '/api/review/cases/' + meta['id'] + '/decision',
                             {'outcome': 'defer', 'rationale': 'Synthetic concurrent decision ' + str(n),
                              'expected_records': 0, 'confirmed': True})
        results = race(act)
        self.assertWellFormed(results, {200, 409})
        self.assertEqual(sum(status == 200 for status, _ in results), 1, results)
        self.assertTrue({code(body) for status, body in results if status == 409} <= {'REVIEW_BUSY', 'REVIEW_STALE'}, results)
        status, case = self.call('GET', '/api/review/cases/' + meta['id'])
        self.assertEqual((status, len(case['decisions']), case['approval']['status']), (200, 1, 'DECLARED_NOT_AUTHENTICATED'))
        events = self.assertAuditIntact()
        self.assertEqual(events.count('review.decide'), 1)

    def test_review_decide_archive_and_create_from_mix_keeps_the_review_in_one_place(self):
        meta = self.review()
        status, seed = self.call('GET', '/api/review/cases/' + meta['id'] + '/design-seed')
        self.assertEqual(status, 200, seed)

        def act(n):
            kind = n % 4
            if kind == 0:
                return self.call('POST', '/api/review/cases/' + meta['id'] + '/archive', {'confirmed': True})
            if kind == 1:
                return self.call('POST', '/api/review/cases/' + meta['id'] + '/decision',
                                 {'outcome': 'minutes', 'minutes': 'Synthetic minutes ' + str(n), 'expected_records': 0, 'confirmed': True})
            if kind == 2:
                return self.call('POST', '/api/projects/from-review', {'input': variant(300 + n), 'origin': seed['origin']})
            return self.call('GET', '/api/review/cases/' + meta['id'])
        results = race(act)
        self.assertWellFormed(results, {200, 201, 404, 409})
        # A lost race is a clean 409 (REVIEW_BUSY while another operation holds the review lock).
        self.assertTrue({code(body) for status, body in results if status == 409} <= {'REVIEW_BUSY', 'REVIEW_STALE'})
        archived_ok = sum(status == 200 for status, _ in results[0::4])
        self.assertLessEqual(archived_ok, 1)
        status, active = self.call('GET', '/api/review/cases')
        status, archived = self.call('GET', '/api/review/archived')
        places = [c['id'] for c in active['cases']] + [a['id'] for a in archived['archived']]
        self.assertEqual(places, [meta['id']], 'the review must be in exactly one place')
        if archived_ok:
            status, restored = self.call('POST', '/api/review/archived/' + meta['id'] + '/restore', {'confirmed': True})
        else:
            status, restored = self.call('GET', '/api/review/cases/' + meta['id'])
        self.assertEqual(status, 200, restored)
        decided = sum(status == 200 for status, _ in results[1::4])
        self.assertEqual(len(restored['decisions']), decided)
        self.assertLessEqual(decided, 1)
        events = self.assertAuditIntact()
        self.assertEqual(events.count('review.decide'), decided)
        self.assertEqual(events.count('project.create'), sum(status == 201 for status, _ in results[2::4]))

    def test_legacy_review_is_read_only_with_a_clean_409(self):
        import os
        from pathlib import Path
        meta = self.review()
        root = Path(self.tmp.name)
        legacy = root / 'review-workbench' / meta['id']
        legacy.parent.mkdir()
        os.replace(root / 'dossiers' / meta['id'], legacy)
        (legacy / 'dossier.json').unlink()
        status, index = self.call('GET', '/api/dossiers')
        self.assertEqual((status, index['storage'], index['migration']['legacy']['review']), (200, 'UNIFIED_WITH_LEGACY_READ_ONLY', 1))
        status, case = self.call('GET', '/api/review/cases/' + meta['id'])
        self.assertEqual((status, case['storage']), (200, 'LEGACY_READ_ONLY'))
        results = race(lambda n: self.call('POST', '/api/review/cases/' + meta['id'] + ('/archive' if n % 2 else '/decision'),
                                           {'confirmed': True} if n % 2 else
                                           {'outcome': 'defer', 'rationale': 'x', 'expected_records': 0, 'confirmed': True}))
        self.assertWellFormed(results, {409})
        self.assertEqual({code(body) for _, body in results}, {'MIGRATION_REQUIRED'})
        self.assertTrue((legacy / 'metadata.json').is_file())


if __name__ == '__main__':
    unittest.main()
