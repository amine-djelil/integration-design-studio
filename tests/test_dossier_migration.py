"""ADR-033 step 3 (v1.27.0): one dossier store, one decision record, lossless migration."""
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

import dossier_fixtures as fx
from iaf import audit_log, cli, dossiers
from iaf.dossier_migration import apply, dry_run, rollback
from iaf.dossier_store import DECISION_SCHEMA, Layout
from iaf.model import FrameworkError, read_json
from iaf.pilot import Pilot, demo_input
from iaf.review_workbench import ReviewWorkbench, example, replay_review

TEMPLATE = None


def setUpModule():
    global TEMPLATE
    TEMPLATE = tempfile.mkdtemp(prefix='iaf-migration-template-')
    TEMPLATE_IDS.update(fx.build(Path(TEMPLATE) / 'root'))
    fx.legacyize(Path(TEMPLATE) / 'root')


def tearDownModule():
    shutil.rmtree(TEMPLATE, ignore_errors=True)


TEMPLATE_IDS = {}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'root'
        shutil.copytree(Path(TEMPLATE) / 'root', self.root, symlinks=True)
        self.ids = dict(TEMPLATE_IDS)

    def code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected, str(caught.exception))
        return caught.exception

    def apps(self, demonstration=True):
        return Pilot(self.root, demonstration=demonstration), ReviewWorkbench(self.root, demonstration=demonstration)


class LegacyLayoutTests(Base):
    def test_fixture_is_the_pre_127_layout(self):
        self.assertTrue((self.root / self.ids['design_decided'] / 'project.json').is_file())
        self.assertTrue((self.root / '_archived' / self.ids['design_archived']).is_dir())
        self.assertTrue((self.root / 'review-workbench' / self.ids['review_full'] / 'metadata.json').is_file())
        self.assertTrue((self.root / 'review-workbench' / '_archived' / self.ids['review_archived']).is_dir())
        self.assertFalse((self.root / 'dossiers').exists())
        self.assertEqual(len(Layout(self.root).legacy_inventory()), 6)

    def test_legacy_dossiers_are_readable_but_read_only_and_the_app_says_so(self):
        pilot, bench = self.apps()
        before = fx.snapshot(self.root)
        index = dossiers.index(pilot, bench)
        self.assertEqual(index['storage'], 'UNIFIED_WITH_LEGACY_READ_ONLY')
        self.assertEqual(index['migration']['legacy'], {'design': 3, 'review': 3})
        self.assertTrue(index['migration']['available'])
        self.assertEqual({r['storage'] for r in index['dossiers']}, {'LEGACY_READ_ONLY'})
        self.assertEqual(len(dossiers.archived(pilot, bench)['archived']), 2)
        design = pilot.get(self.ids['design_decided'])
        self.assertEqual((design['storage'], design['revision']), ('LEGACY_READ_ONLY', 2))
        self.assertEqual(design['decision_records'], {'complete': False, 'missing': 1})
        review = bench.get(self.ids['review_full'])
        self.assertEqual((review['storage'], review['approval']['status']), ('LEGACY_READ_ONLY', 'NOT_RECORDED'))
        dossiers.design_seed(bench, self.ids['review_full'])
        dossiers.review_seed(pilot, self.ids['design_decided'])
        self.assertEqual(fx.snapshot(self.root), before)  # reading writes nothing, not even the list cache
        data = demo_input()
        data['objective'] += ' x'
        self.code('MIGRATION_REQUIRED', pilot.update, self.ids['design_decided'], data, 2)
        self.code('MIGRATION_REQUIRED', pilot.archive, self.ids['design_decided'], 2)
        self.code('MIGRATION_REQUIRED', pilot.restore, self.ids['design_archived'])
        self.code('MIGRATION_REQUIRED', bench.archive, self.ids['review_full'])
        self.code('MIGRATION_REQUIRED', bench.restore, self.ids['review_archived'])
        self.code('MIGRATION_REQUIRED', bench.decide, self.ids['review_full'],
                  {'outcome': 'defer', 'rationale': 'x', 'expected_records': 0, 'confirmed': True})
        self.assertEqual(fx.snapshot(self.root), before)
        # New dossiers go to the unified store meanwhile.
        created = pilot.create(demo_input())
        self.assertTrue((self.root / 'dossiers' / created['id'] / 'dossier.json').is_file())


class MigrationTests(Base):
    def test_dry_run_verifies_everything_and_writes_nothing(self):
        before = fx.snapshot(self.root, exclude=())
        report, code = dry_run(self.root)
        self.assertEqual((code, report['status'], report['writes']), (0, 'WOULD_MIGRATE', 'NONE'))
        self.assertEqual(report['counts']['dossiers'], 6)
        for row in report['dossiers']:
            self.assertEqual(row['status'], 'VERIFIED', row)
            self.assertEqual(row['before']['fingerprint'], row['after']['fingerprint'])
            self.assertEqual(row['before']['payload_sha256'], row['after']['payload_sha256'])
        states = {row['id']: row['before']['replay_state'] for row in report['dossiers']}
        self.assertEqual(states[self.ids['design_decided']], 'IDENTICAL')
        self.assertEqual(sorted(s for i, s in states.items() if i.startswith('r-')),
                         ['IDENTICAL', 'IDENTICAL', 'IDENTICAL_LEGACY_SCOPE_ORDER'])
        self.assertEqual(fx.snapshot(self.root, exclude=()), before)

    def test_apply_then_rollback_restores_byte_identical_trees(self):
        before = fx.snapshot(self.root)
        report, code = apply(self.root)
        self.assertEqual((code, report['status'], report['counts']['migrated']), (0, 'MIGRATED', 6))
        saved = read_json(self.root / report['report'])
        self.assertEqual(saved['status'], 'MIGRATED')
        for row in saved['dossiers']:
            self.assertEqual(row['before']['fingerprint'], row['after']['fingerprint'])
            self.assertTrue((self.root / row['store_path'] / 'dossier.json').is_file())
            self.assertFalse((self.root / row['legacy_path']).exists())
        manifest = read_json(self.root / 'dossier-migration' / report['run'] / 'backup-manifest.json')
        self.assertEqual(len(manifest['files']), report['backup']['files'])
        # The application reads every migrated dossier from the unified store.
        pilot, bench = self.apps()
        index = dossiers.index(pilot, bench)
        self.assertEqual((index['storage'], index['counts']), ('UNIFIED', {'design': 2, 'review': 2}))
        design = pilot.get(self.ids['design_decided'])
        self.assertEqual((design['storage'], design['replay']['state']), ('DOSSIER_STORE', 'IDENTICAL'))
        self.assertEqual(design['decision_records'], {'complete': True, 'missing': 0})
        record = design['dossier_decisions'][0]
        self.assertEqual((record['schema'], record['outcome'], record['migrated_from']), (DECISION_SCHEMA, 'defer', 'canonical-store'))
        self.assertEqual(bench.get(self.ids['review_from_design'])['metadata']['origin']['project_id'], self.ids['design_decided'])
        self.assertEqual(pilot.get(self.ids['design_from_review'])['origin']['case_id'], self.ids['review_full'])
        self.assertEqual({r['id'] for r in dossiers.archived(pilot, bench)['archived']},
                         {self.ids['design_archived'], self.ids['review_archived']})
        events = [e['event'] for e in audit_log.read(self.root)]
        self.assertEqual(events[-1], 'dossiers.migrate')
        # Idempotent.
        again, code = apply(self.root)
        self.assertEqual((code, again['status']), (0, 'NOTHING_TO_MIGRATE'))
        pilot.list()  # writes list caches in the store: ignored by the rollback check
        result, code = rollback(self.root)
        self.assertEqual((code, result['status']), (0, 'ROLLED_BACK'))
        self.assertEqual(fx.snapshot(self.root), before)
        self.assertEqual([p.name for p in (self.root / 'dossiers').glob('[pr]-*')], [])
        again, code = rollback(self.root)
        self.assertEqual((code, again['status']), (0, 'NOTHING_TO_ROLL_BACK'))
        self.assertEqual(audit_log.verify(self.root)['status'], 'INTACT')
        self.assertEqual([e['event'] for e in audit_log.read(self.root)][-1], 'dossiers.rollback')
        # And it can be migrated again.
        self.assertEqual(apply(self.root)[0]['status'], 'MIGRATED')

    def assertAborts(self, culprit, expected_status=None):
        before = fx.snapshot(self.root)
        report, code = apply(self.root)
        self.assertEqual((code, report['status'], report.get('legacy_folders')), (1, 'ABORTED', 'UNTOUCHED'),
                         json.dumps({k: v for k, v in report.items() if k != 'dossiers'})[:1500]
                         + json.dumps([(r['id'], r.get('status'), r.get('before', {}).get('replay_state'), r.get('before', {}).get('error')) for r in report.get('dossiers', [])]))
        row = next(r for r in report['dossiers'] if r['id'] == culprit)
        self.assertNotEqual(row['status'], 'VERIFIED')
        if expected_status:
            self.assertEqual(row['before']['error']['code'], expected_status)
        self.assertEqual(fx.snapshot(self.root), before)
        self.assertEqual(list((self.root / 'dossiers').glob('[pr]-*')), [])
        self.assertTrue((self.root / report['report']).is_file())
        self.assertFalse((self.root / 'dossier-migration' / report['run'] / 'staging').exists())
        return row

    def tamper_validation(self, latest):
        folder = self.root / self.ids['design_decided']
        workspace = folder / 'generations/2/design/workspace'
        record = Pilot(self.root).get(self.ids['design_decided'])
        used = read_json(workspace / 'objects/Run' / record['run']['id'] / '1.json')['content']['validation']['id']
        targets = [p for p in sorted(workspace.glob('objects/ValidationReport/*/*.json')) if (p.parent.name == used) == latest]
        self.assertEqual(len(targets), 1)
        data = read_json(targets[0])
        data['content']['mode'] = 'Continue'
        targets[0].write_text(json.dumps(data), encoding='utf-8', newline='\n')

    def test_tampered_design_aborts_and_leaves_the_old_trees_untouched(self):
        self.tamper_validation(latest=True)
        self.assertAborts(self.ids['design_decided'])

    def test_tampered_copy_of_an_earlier_revision_also_aborts(self):
        # Not reachable from the latest run: found because every link of the revision's store is checked.
        self.tamper_validation(latest=False)
        self.assertAborts(self.ids['design_decided'])

    def test_tampered_review_report_aborts(self):
        report = self.root / 'review-workbench' / self.ids['review_full'] / 'reports' / 'HLD-DRAFT.md'
        report.write_text(report.read_text(encoding='utf-8') + '\nApproved by everyone.\n', encoding='utf-8', newline='\n')
        self.assertEqual(replay_review(report.parents[1])['state'], 'RESULT_CHANGED')
        self.assertAborts(self.ids['review_full'], 'REVIEW_RESULT_CHANGED')

    def test_tampered_review_input_aborts(self):
        path = self.root / 'review-workbench' / '_archived' / self.ids['review_archived'] / 'inputs' / 'assessment.json'
        data = read_json(path)
        data['title'] = 'Changed afterwards'
        path.write_text(json.dumps(data), encoding='utf-8', newline='\n')
        self.assertAborts(self.ids['review_archived'], 'REVIEW_INPUTS_TAMPERED')

    def test_skip_leaves_a_dossier_in_the_legacy_layout(self):
        report, code = apply(self.root, skip=[self.ids['review_full']])
        self.assertEqual((code, report['counts']['migrated'], report['skipped'][0]['id']), (0, 5, self.ids['review_full']))
        self.assertTrue(ReviewWorkbench(self.root).is_legacy(self.ids['review_full']))
        self.assertTrue(dossiers.index(*self.apps())['migration']['available'])

    def test_rollback_refused_after_a_change_in_the_new_store(self):
        apply(self.root)
        bench = ReviewWorkbench(self.root, demonstration=True)
        bench.decide(self.ids['review_full'], {'outcome': 'minutes', 'minutes': 'Synthetic meeting.', 'expected_records': 0,
                                               'confirmed': True})
        self.code('ROLLBACK_DIVERGED', rollback, self.root)
        self.assertEqual(len(bench.get(self.ids['review_full'])['decisions']), 1)

    def test_cli_defaults_to_dry_run(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(['migrate-dossiers', '--root', str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())['mode'], 'dry-run')
        self.assertFalse((self.root / 'dossiers').exists())


class DecisionRecordTests(unittest.TestCase):
    """Studio decisions and review decisions/minutes share iaf-dossier-decision/0.1."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pilot, self.bench = Pilot(self.root, demonstration=True), ReviewWorkbench(self.root, demonstration=True)

    def code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected, str(caught.exception))

    def test_one_record_format_for_both_entry_points(self):
        design = self.pilot.create(demo_input())
        design = self.pilot.decide(design['id'], {'run': design['run'], 'outcome': 'defer', 'confirmed': True, 'resolutions': {},
                                                  'rationale': 'SYNTHETIC TEST ONLY.'})
        review = self.bench.create(example())
        decided = self.bench.decide(review['id'], {'outcome': 'approve_with_exceptions', 'rationale': 'Synthetic.',
                                                   'exceptions': ['Document the acknowledgement'], 'minutes': 'Synthetic meeting.',
                                                   'expected_records': 0, 'confirmed': True})
        d, r = design['dossier_decisions'][0], decided['decisions'][0]
        self.assertEqual(set(d) - {'migrated_from'}, set(r))
        for record, kind in ((d, 'design'), (r, 'review')):
            self.assertEqual((record['schema'], record['dossier']['kind'], record['approval']),
                             (DECISION_SCHEMA, kind, 'DECLARED_NOT_AUTHENTICATED'))
            self.assertEqual(record['actor']['authentication'], 'LOCAL_OS_ACCOUNT_NOT_AUTHENTICATED')
        self.assertEqual(d['target']['architecture_decision'], design['decisions'][0]['decision'])
        self.assertEqual(r['target']['result_sha256'], replay_review(self.root / 'dossiers' / review['id'])['stored_sha256'])
        self.assertTrue(decided['approval']['declared_approval'])
        self.assertEqual(decided['metadata']['human_approval'], 'NOT_RECORDED')  # the case itself stays immutable
        later = self.bench.decide(review['id'], {'outcome': 'minutes', 'minutes': 'Follow-up.', 'expected_records': 1, 'confirmed': True})
        self.assertEqual(later['decisions'][1]['previous'], r['id'])
        self.assertEqual(later['approval']['latest_outcome'], 'approve_with_exceptions')  # minutes carry no verdict
        events = [e['event'] for e in audit_log.read(self.root)]
        self.assertEqual(events.count('review.decide'), 2)

    def test_review_decision_refusals(self):
        review = self.bench.create(example())
        rid = review['id']
        ok = {'outcome': 'defer', 'rationale': 'x', 'expected_records': 0, 'confirmed': True}
        self.code('DECISION_CONFIRMATION', self.bench.decide, rid, {**ok, 'confirmed': False})
        self.code('DECISION_CONFIRMATION', self.bench.decide, rid, {**ok, 'actor': 'someone'})
        self.code('DECISION_INVALID', self.bench.decide, rid, {**ok, 'outcome': 'approved'})
        self.code('DECISION_INVALID', self.bench.decide, rid, {**ok, 'rationale': ' '})
        self.code('DECISION_INVALID', self.bench.decide, rid, {**ok, 'outcome': 'minutes', 'rationale': None})
        self.code('EXCEPTIONS_INCOMPLETE', self.bench.decide, rid, {**ok, 'outcome': 'approve_with_exceptions'})
        self.code('REVIEW_STALE', self.bench.decide, rid, {**ok, 'expected_records': 3})
        self.bench.decide(rid, ok)
        self.code('REVIEW_STALE', self.bench.decide, rid, ok)
        folder = self.root / 'dossiers' / rid
        with self.bench.lock(folder):
            self.code('REVIEW_BUSY', self.bench.decide, rid, {**ok, 'expected_records': 1})
            self.code('REVIEW_BUSY', self.bench.archive, rid)
        (folder / 'reports' / 'ADR-DRAFT.md').write_text('edited', encoding='utf-8', newline='\n')
        self.code('REVIEW_RESULT_CHANGED', self.bench.decide, rid, {**ok, 'expected_records': 1})
        record = folder / 'decisions' / '000001.json'
        data = read_json(record)
        data['outcome'] = 'approve'
        record.write_text(json.dumps(data), encoding='utf-8', newline='\n')
        self.code('DOSSIER_INTEGRITY', self.bench.get, rid)

    def test_create_from_review_takes_the_review_lock(self):
        review = self.bench.create(example())
        seed = dossiers.design_seed(self.bench, review['id'])
        with self.bench.lock(self.root / 'dossiers' / review['id']):
            self.code('REVIEW_BUSY', dossiers.verify_review_origin, self.bench, seed['origin'])
        self.assertTrue(dossiers.verify_review_origin(self.bench, seed['origin'])['verified'])


if __name__ == '__main__':
    unittest.main()


class SafeExtractTests(unittest.TestCase):
    """Rollback extraction without the tarfile 'data' filter (Windows CI runs CPython 3.10.11, which lacks it)."""

    def archive(self, entries):
        import tarfile
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as tar:
            for name, kind in entries:
                info = tarfile.TarInfo(name)
                if kind == 'dir':
                    info.type = tarfile.DIRTYPE
                    info.mode = 0o644  # no search bit: extraction must still let the owner in (seen as non-root)
                    tar.addfile(info)
                elif kind == 'link':
                    info.type = tarfile.SYMTYPE
                    info.linkname = '/etc/passwd'
                    tar.addfile(info)
                else:
                    info.size = 2
                    tar.addfile(info, io.BytesIO(b'ok'))
        buffer.seek(0)
        return tarfile.open(fileobj=buffer, mode='r')

    @unittest.skipIf(sys.version_info >= (3, 14), 'extractall() itself needs data_filter since Python 3.14: '
                     'the fallback is never used there and cannot be simulated by removing the filter')
    def test_fallback_extracts_files_and_refuses_unsafe_members(self):
        import tarfile
        from pathlib import Path
        from iaf.dossier_migration import safe_extract
        # Remove the filter by hand and put it back only if this Python had it (CPython 3.10.11 on the Windows CI
        # has none: a mock.patch with create=True would then fail on exit, trying to delete it a second time).
        saved = tarfile.__dict__.get('data_filter')
        if saved is not None:
            del tarfile.data_filter
        try:
            with tempfile.TemporaryDirectory() as folder:
                with self.archive([('a', 'dir'), ('a/b.json', 'file')]) as tar:
                    safe_extract(tar, folder)
                self.assertEqual((Path(folder) / 'a/b.json').read_bytes(), b'ok')
            for bad in (('../escape', 'file'), ('/abs', 'file'), ('a/../../x', 'file'), ('link', 'link'), ('C:/x', 'file')):
                with self.subTest(member=bad), tempfile.TemporaryDirectory() as folder:
                    with self.assertRaises(FrameworkError) as ctx, self.archive([bad]) as tar:
                        safe_extract(tar, folder)
                    self.assertEqual(ctx.exception.code, 'ROLLBACK_INVALID')
        finally:
            if saved is not None:
                tarfile.data_filter = saved
