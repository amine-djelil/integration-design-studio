"""v1.27.1: the decision records (iaf-dossier-decision/0.1) as the Studio and the workbench show them.

The project and review payloads carry the verified records, the SHA-256 chain status
(``decision_chain``: EMPTY, INTACT or BROKEN) and, for a design dossier, the canonical decisions
that have no record yet (``missing_decision_records``). A broken chain is reported to the reader
of the page (GET) and still refused by every write and by the export."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import dossier_fixtures as fx
from test_http_concurrency import LocalServer
from iaf.model import FrameworkError, read_json
from iaf.pilot import Pilot, demo_input
from iaf.review_workbench import ReviewWorkbench, example

DEFER = {'outcome': 'defer', 'confirmed': True, 'resolutions': {}, 'rationale': 'SYNTHETIC TEST ONLY: deferred.'}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pilot = Pilot(self.root, demonstration=True)

    def code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected, str(caught.exception))

    def decided(self):
        project = self.pilot.create(demo_input())
        return self.pilot.decide(project['id'], {**DEFER, 'run': project['run']})

    def tamper(self, folder, seq=1):
        file = folder / 'decisions' / ('%06d.json' % seq)
        data = read_json(file)
        data['rationale'] = 'Edited after the fact.'
        file.write_text(json.dumps(data), encoding='utf-8', newline='\n')


class DesignRecordTests(Base):
    def test_project_payload_carries_records_and_an_intact_chain(self):
        project = self.decided()
        view = self.pilot.get(project['id'], tolerate_broken_chain=True)
        self.assertEqual(view['decision_chain']['status'], 'INTACT')
        self.assertEqual((view['decision_chain']['verified'], view['decision_chain']['broken_at']), (1, None))
        self.assertEqual(view['missing_decision_records'], [])
        self.assertEqual(view['decision_records'], {'complete': True, 'missing': 0})
        record = view['dossier_decisions'][0]
        self.assertEqual((record['outcome'], record['rationale'], record['approval']),
                         ('defer', 'SYNTHETIC TEST ONLY: deferred.', 'DECLARED_NOT_AUTHENTICATED'))
        self.assertEqual(record['target']['revision'], 1)
        self.assertEqual(record['target']['run'], project['run'])
        self.assertTrue(record['recorded_at'])
        self.assertEqual(view['approval']['status'], 'DECLARED_NOT_AUTHENTICATED')

    def test_draft_and_undecided_dossiers_have_an_empty_chain(self):
        project = self.pilot.create(demo_input())
        view = self.pilot.get(project['id'], tolerate_broken_chain=True)
        self.assertEqual((view['dossier_decisions'], view['missing_decision_records'], view['decision_chain']['status']),
                         ([], [], 'EMPTY'))

    def test_broken_chain_is_reported_to_the_reader_and_refused_elsewhere(self):
        project = self.decided()
        project = self.pilot.decide(project['id'], {**DEFER, 'run': project['run'], 'outcome': 'reject'})
        folder = self.root / 'dossiers' / project['id']
        self.tamper(folder, 2)
        view = self.pilot.get(project['id'], tolerate_broken_chain=True)
        chain = view['decision_chain']
        self.assertEqual((chain['status'], chain['broken_at'], chain['verified'], chain['files']), ('BROKEN', 2, 1, 2))
        self.assertEqual([r['seq'] for r in view['dossier_decisions']], [1])  # the verified prefix only
        self.assertEqual(view['approval']['status'], 'CHAIN_BROKEN')
        self.assertFalse(view['approval']['declared_approval'])
        self.assertFalse(view['decision_records']['complete'])
        self.assertEqual(view['missing_decision_records'], [])
        self.code('DOSSIER_INTEGRITY', self.pilot.get, project['id'])
        self.code('DOSSIER_INTEGRITY', self.pilot.export, project['id'])
        self.code('DOSSIER_INTEGRITY', self.pilot.decide, project['id'], {**DEFER, 'run': project['run']})
        row = [r for r in self.pilot.list() if r['id'] == project['id']][0]
        self.assertEqual(row['error']['code'], 'DOSSIER_INTEGRITY')

    def test_removed_record_is_a_missing_marker_not_an_invented_record(self):
        project = self.decided()
        shutil.rmtree(self.root / 'dossiers' / project['id'] / 'decisions')  # an interrupted write
        view = self.pilot.get(project['id'], tolerate_broken_chain=True)
        self.assertEqual((view['dossier_decisions'], view['decision_chain']['status']), ([], 'EMPTY'))
        [marker] = view['missing_decision_records']
        self.assertEqual((marker['record'], marker['outcome'], marker['rationale']), ('MISSING', 'defer', 'SYNTHETIC TEST ONLY: deferred.'))
        self.assertEqual(marker['architecture_decision'], project['decisions'][0]['decision'])
        self.assertEqual(view['decision_records'], {'complete': False, 'missing': 1})

    def test_http_get_reports_the_chain(self):
        local = LocalServer(self.root)
        self.addCleanup(local.close)
        project = self.decided()
        status, body = local.call('GET', '/api/projects/' + project['id'])
        self.assertEqual((status, body['decision_chain']['status'], len(body['dossier_decisions'])), (200, 'INTACT', 1))
        self.tamper(self.root / 'dossiers' / project['id'])
        status, body = local.call('GET', '/api/projects/' + project['id'])
        self.assertEqual((status, body['decision_chain']['status'], body['dossier_decisions']), (200, 'BROKEN', []))
        status, body = local.call('POST', '/api/projects/' + project['id'] + '/decision', {**DEFER, 'run': project['run']})
        self.assertEqual((status, body['error']['code']), (422, 'DOSSIER_INTEGRITY'))


class ReviewRecordTests(Base):
    def test_review_payload_reports_intact_then_broken(self):
        bench = ReviewWorkbench(self.root, demonstration=True)
        review = bench.create(example())
        self.assertEqual(bench.get(review['id'])['decision_chain']['status'], 'EMPTY')
        ok = {'outcome': 'defer', 'rationale': 'Synthetic.', 'expected_records': 0, 'confirmed': True}
        decided = bench.decide(review['id'], ok)
        self.assertEqual((decided['decision_chain']['status'], decided['decisions'][0]['approval']), ('INTACT', 'DECLARED_NOT_AUTHENTICATED'))
        self.tamper(self.root / 'dossiers' / review['id'])
        view = bench.get(review['id'], tolerate_broken_chain=True)
        self.assertEqual((view['decision_chain']['status'], view['decisions'], view['approval']['status']), ('BROKEN', [], 'CHAIN_BROKEN'))
        self.code('DOSSIER_INTEGRITY', bench.get, review['id'])
        self.code('DOSSIER_INTEGRITY', bench.decide, review['id'], {**ok, 'expected_records': 1})


class LegacyReadOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='iaf-records-legacy-')
        cls.root = Path(cls.tmp) / 'root'
        cls.ids = fx.build(cls.root)
        fx.legacyize(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_legacy_dossier_shows_missing_markers_without_error_and_writes_nothing(self):
        before = fx.snapshot(self.root)
        pilot = Pilot(self.root, demonstration=True)
        view = pilot.get(self.ids['design_decided'], tolerate_broken_chain=True)
        self.assertEqual((view['storage'], view['dossier_decisions'], view['decision_chain']['status']), ('LEGACY_READ_ONLY', [], 'EMPTY'))
        [marker] = view['missing_decision_records']
        self.assertEqual((marker['record'], marker['outcome']), ('MISSING', 'defer'))
        undecided = pilot.get(self.ids['design_from_review'], tolerate_broken_chain=True)
        self.assertEqual((undecided['dossier_decisions'], undecided['missing_decision_records']), ([], []))
        review = ReviewWorkbench(self.root, demonstration=True).get(self.ids['review_full'], tolerate_broken_chain=True)
        self.assertEqual((review['decisions'], review['decision_chain']['status']), ([], 'EMPTY'))
        self.assertEqual(fx.snapshot(self.root), before)


if __name__ == '__main__':
    unittest.main()
