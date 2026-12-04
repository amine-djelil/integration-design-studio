"""v1.23 (ADR-033 steps 1-2): one dossier index, and pinned bridges between design and review."""
import copy
import tempfile
import unittest
from pathlib import Path

from iaf import audit_log, dossiers
from iaf.model import FrameworkError, digest
from iaf.pilot import Pilot, demo_input
from iaf.review_workbench import ReviewWorkbench, example, validate_inputs


def linked(decision, assessment):
    """What the reviewer does in the step-03 form: link criteria to controls, then repin."""
    d = copy.deepcopy(decision)
    req = d['brief']['requirements'][0]['id']
    d['criterion_links'] = [{'criterion_id': c['id'], 'importance': 'mandatory', 'requirement_ids': [req],
                             'control_ids': ['service'], 'owner': 'synthetic-reviewer',
                             'question': 'Is the service contract described for ' + c['id'] + '?'}
                            for c in d['options']['criteria']]
    d['assessment_sha256'] = digest(assessment)
    return d


class DossierBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pilot = Pilot(self.root, demonstration=True)
        self.bench = ReviewWorkbench(self.root, demonstration=True)
        self.project = self.pilot.create(demo_input())
        self.demo = example()

    def review_from_seed(self, **change):
        seed = dossiers.review_seed(self.pilot, self.project['id'])
        decision = linked(seed['decision'], self.demo['assessment'])
        for key, value in change.items():
            decision['options'][key] = value
        data = {'source': self.demo['source'], 'assessment': self.demo['assessment'],
                'decision': decision, 'origin': seed['origin']}
        return seed, self.bench.create(data)

    def test_seed_carries_brief_and_alternatives_pinned_to_revision(self):
        seed = dossiers.review_seed(self.pilot, self.project['id'])
        d = seed['decision']
        self.assertEqual(seed['origin']['revision'], self.project['revision'])
        self.assertEqual(seed['origin']['brief_sha256'], digest(d['brief']))
        self.assertEqual(d['options']['brief_sha256'], digest(d['brief']))
        self.assertGreaterEqual(len(d['options']['alternatives']), 2)
        self.assertEqual((d['criterion_links'], d['evidence_bindings']), ([], []))
        # Not valid as is: criteria must still be linked to the controls of the reviewed document.
        r = validate_inputs({'assessment': self.demo['assessment'], 'decision': d})['fields']['decision']
        self.assertEqual(r['status'], 'INVALID')

    def test_linked_seed_validates_and_review_records_verified_origin(self):
        seed, meta = self.review_from_seed()
        self.assertTrue(meta['origin']['verified'])
        self.assertEqual((meta['origin']['brief'], meta['origin']['options']), ('AS_SEEDED', 'AS_SEEDED'))
        self.assertEqual(meta['origin']['project_id'], self.project['id'])
        self.assertTrue(meta['origin']['source_revision_is_latest'])
        rows = dossiers.index(self.pilot, self.bench)['dossiers']
        review = next(r for r in rows if r['kind'] == 'review')
        self.assertEqual(review['origin'], {'kind': 'design', 'id': self.project['id']})
        events = [(e['event'], e['details'].get('origin_kind')) for e in audit_log.read(self.root)]
        self.assertIn(('review.create', 'design'), events)

    def test_edited_options_are_flagged_not_hidden(self):
        _, meta = self.review_from_seed(proposed_option=None)
        self.assertEqual((meta['origin']['brief'], meta['origin']['options']), ('AS_SEEDED', 'EDITED_AFTER_SEED'))

    def test_forged_or_stale_origin_is_refused(self):
        seed = dossiers.review_seed(self.pilot, self.project['id'])
        decision = linked(seed['decision'], self.demo['assessment'])
        base = {'source': self.demo['source'], 'assessment': self.demo['assessment'], 'decision': decision}
        for bad, code in (({**seed['origin'], 'brief_sha256': '1' * 64}, 'ORIGIN_STALE'),
                          ({**seed['origin'], 'revision': 99}, 'NOT_FOUND'),
                          ({**seed['origin'], 'schema': 'x'}, 'ORIGIN_INVALID'),
                          ({**seed['origin'], 'project_id': 'p-' + '0' * 32}, 'NOT_FOUND')):
            with self.assertRaises(FrameworkError) as caught:
                self.bench.create({**base, 'origin': bad})
            self.assertEqual(caught.exception.code, code)

    def test_newer_design_revision_is_reported(self):
        seed = dossiers.review_seed(self.pilot, self.project['id'])
        changed = demo_input()
        changed['values']['peak_per_minute'] = 240
        self.pilot.update(self.project['id'], changed, self.project['revision'])
        decision = linked(seed['decision'], self.demo['assessment'])
        meta = self.bench.create({'source': self.demo['source'], 'assessment': self.demo['assessment'],
                                  'decision': decision, 'origin': seed['origin']})
        self.assertFalse(meta['origin']['source_revision_is_latest'])

    def test_incomplete_need_cannot_seed_a_review(self):
        draft = demo_input()
        draft['values']['contract'] = None
        project = self.pilot.create(draft)
        with self.assertRaises(FrameworkError) as caught:
            dossiers.review_seed(self.pilot, project['id'])
        self.assertEqual(caught.exception.code, 'SEED_INCOMPLETE')

    def test_round_trip_review_back_to_design(self):
        _, meta = self.review_from_seed()
        seed = dossiers.design_seed(self.bench, meta['id'])
        self.assertEqual(seed['origin']['decision_sha256'], meta['decision_sha256'])
        self.assertEqual(seed['classification'], 'synthetic')
        self.assertEqual((seed['values']['source'], seed['values']['target']),
                         (demo_input()['values']['source'], demo_input()['values']['target']))
        self.assertIn('contract', seed['left_unknown'])
        data = demo_input()
        data['objective'] = seed['objective'] or data['objective']
        origin = dossiers.verify_review_origin(self.bench, seed['origin'])
        project = self.pilot.create(data, origin=origin)
        self.assertEqual(project['origin']['case_id'], meta['id'])
        row = next(r for r in dossiers.index(self.pilot, self.bench)['dossiers'] if r['id'] == project['id'])
        self.assertEqual(row['origin'], {'kind': 'review', 'id': meta['id']})
        self.assertEqual(digest(project['input']), project['history'][-1]['input_sha256'])  # origin outside input

    def test_review_without_decision_cannot_seed_a_design(self):
        meta = self.bench.create({'source': self.demo['source'], 'assessment': self.demo['assessment']})
        with self.assertRaises(FrameworkError) as caught:
            dossiers.design_seed(self.bench, meta['id'])
        self.assertEqual(caught.exception.code, 'SEED_INCOMPLETE')

    def test_stale_review_origin_refused(self):
        _, meta = self.review_from_seed()
        seed = dossiers.design_seed(self.bench, meta['id'])
        with self.assertRaises(FrameworkError) as caught:
            dossiers.verify_review_origin(self.bench, {**seed['origin'], 'decision_sha256': '2' * 64})
        self.assertEqual(caught.exception.code, 'ORIGIN_STALE')


class DossierIndexTests(unittest.TestCase):
    def test_index_lists_both_kinds_and_existing_folders_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            pilot, bench = Pilot(tmp, demonstration=True), ReviewWorkbench(tmp, demonstration=True)
            project = pilot.create(demo_input())
            e = example()
            case = bench.create({'source': e['source'], 'assessment': e['assessment']})
            before = sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob('*') if p.name != 'list-cache.json')
            index = dossiers.index(pilot, bench)
            after = sorted(str(p.relative_to(tmp)) for p in Path(tmp).rglob('*') if p.name != 'list-cache.json')
            self.assertEqual(before, after)  # listing writes nothing but the list cache
            self.assertEqual(index['counts'], {'design': 1, 'review': 1})
            self.assertEqual({r['kind'] for r in index['dossiers']}, {'design', 'review'})
            self.assertEqual(index['storage'], 'UNIFIED')  # ADR-033 step 3 (v1.27.0)
            self.assertFalse(index['migration']['available'])
            pilot.archive(project['id'], project['revision'])
            bench.archive(case['id'])
            self.assertEqual(dossiers.index(pilot, bench)['dossiers'], [])
            self.assertEqual({r['kind'] for r in dossiers.archived(pilot, bench)['archived']}, {'design', 'review'})

    def test_project_saved_before_v123_has_no_origin(self):
        with tempfile.TemporaryDirectory() as tmp:
            pilot = Pilot(tmp, demonstration=True)
            project = pilot.create(demo_input())
            self.assertNotIn('origin', pilot.get(project['id']))
            self.assertIsNone(pilot.list()[0]['origin'])


if __name__ == '__main__':
    unittest.main()
