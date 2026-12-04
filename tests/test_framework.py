"""Behavioral acceptance tests, including negative and adversarial contract boundaries."""
import copy
import getpass
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from iaf.catalog import import_catalogs
from iaf.cli import main
from iaf.engine import collect_rules, evaluate, fingerprint, inputs
from iaf.service import validate_analysis
from iaf.model import (FrameworkError, ID, SCHEMAS, canonical, digest, loads, read_json,
                       ref_of, validate, validate_artifact)
from iaf.providers import FileProvider, NoAI
from iaf.report import markdown
from iaf.service import (analyze, impact, make_dossier, record_decision, replay, run, save, validate_result)
from iaf.store import Store, atomic_json

ROOT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def test_duplicate_json_keys_rejected(self):
        with self.assertRaisesRegex(FrameworkError, "Duplicate"):
            loads('{"revision":1,"revision":2}')

    def test_nonfinite_json_rejected(self):
        for value in ('NaN', 'Infinity', '-Infinity'):
            with self.subTest(value=value), self.assertRaises(FrameworkError):
                loads('{"x":' + value + '}')

    def test_boolean_is_not_revision(self):
        with self.assertRaises(FrameworkError):
            validate(True, {"type": "integer", "minimum": 1})

    def test_path_identifiers_rejected(self):
        for value in ('../escape', '/tmp/x', 'x/y', '.', '..', 'a@1', ''):
            with self.subTest(value=value), self.assertRaises(FrameworkError):
                validate(value, ID)

    def test_unsupported_schema_fails_closed(self):
        with self.assertRaisesRegex(FrameworkError, "Unsupported"):
            validate('x', {'unknownKeyword': True})

    def test_canonical_hash_independent_of_key_order(self):
        self.assertEqual(digest({'b': 2, 'a': 1}), digest({'a': 1, 'b': 2}))

    def test_published_schemas_match_executor(self):
        for name, value in SCHEMAS.items():
            self.assertEqual(read_json(ROOT / 'iaf' / 'schemas' / (name + '.schema.json')), value)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.catalog_root = self.root / 'independent catalog'
        shutil.copytree(ROOT / 'examples' / 'catalog', self.catalog_root)
        self.catalog = self.catalog_root / 'catalog.json'
        self.store = Store.initialize(self.root / 'workspace', demonstration=True)
        with self.store.transaction():
            self.sources, self.rulesets = import_catalogs(self.store, [self.catalog])
            self.req = save(self.store, 'IntegrationRequirement', 'delivery', read_json(ROOT / 'examples' / 'requirement.json'))
            self.flow = save(self.store, 'IntegrationFlow', 'delivery', read_json(ROOT / 'examples' / 'flow.json'))
            self.context = save(self.store, 'ArchitectureContext', 'example', read_json(ROOT / 'examples' / 'context.json'))
            self.dossier = make_dossier(self.store, 'delivery', 'Synthetic delivery', self.req, self.flow, self.context, self.sources)

    def tearDown(self):
        self.temp.cleanup()

    def assert_code(self, code, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def new_dossier(self, flow=None, context=None, sources=None):
        with self.store.transaction():
            if flow is not None:
                self.flow = save(self.store, 'IntegrationFlow', 'delivery', flow)
            if context is not None:
                self.context = save(self.store, 'ArchitectureContext', 'example', context)
            return make_dossier(self.store, 'delivery', 'Synthetic delivery', self.req,
                                self.flow, self.context, self.sources if sources is None else sources)

    def checked_run(self, dossier=None, provider=None):
        return run(self.store, dossier or self.dossier, self.rulesets, provider)

    def report(self, run_ref):
        return self.store.get(self.store.get(run_ref)['content']['validation'])['content']

    def decision(self, run_ref=None, identifier='decision-one', **kw):
        return record_decision(self.store, identifier, run_ref or self.checked_run(),
                               kw.pop('outcome', 'approve'), kw.pop('rationale', 'Synthetic explicit review'), **kw)


class StoreTests(Fixture):
    def test_same_content_is_idempotent(self):
        with self.store.transaction():
            ref = save(self.store, 'IntegrationFlow', 'delivery', self.store.get(self.flow)['content'])
        self.assertEqual(ref, self.flow)

    def test_new_revision_preserves_old_bytes(self):
        before = self.store.path('IntegrationFlow', 'delivery', 1).read_bytes()
        value = copy.deepcopy(self.store.get(self.flow)['content'])
        value['name'] = 'New revision'
        self.new_dossier(flow=value)
        self.assertEqual(before, self.store.path('IntegrationFlow', 'delivery', 1).read_bytes())
        self.assertEqual(self.flow['revision'], 2)

    def test_transaction_rollback(self):
        with self.assertRaises(RuntimeError):
            with self.store.transaction():
                save(self.store, 'IntegrationRequirement', 'will-rollback', {'name': 'x', 'description': 'x'})
                raise RuntimeError('Interrupted operation')
        self.assertIsNone(self.store.latest('IntegrationRequirement', 'will-rollback'))
        # T-D06: the lock file persists, but no writer holds it any more.
        with self.store.transaction():
            pass

    def test_writer_lock_blocks_concurrent_writer(self):
        with self.store.transaction():
            other = Store(self.store.root)
            with self.assertRaisesRegex(FrameworkError, 'Another writer holds'):
                with other.transaction():
                    pass

    def test_schema_version_mismatch(self):
        value = self.store.get(self.flow)
        value['schema_version'] = '2.0'
        self.assert_code('CONTRACT_INVALID', validate_artifact, value)

    def test_unknown_content_field_rejected(self):
        with self.store.transaction():
            self.assert_code('CONTRACT_INVALID', save, self.store, 'IntegrationFlow', 'invalid',
                             {'name': 'x', 'pattern': 'api', 'undeclared': True})

    def test_embedded_reference_cannot_be_hidden(self):
        value = self.store.get(self.dossier)
        value['links'] = []
        self.assert_code('LINEAGE_MISSING', validate_artifact, value)

    def test_missing_reference_is_blocking(self):
        fake = {**self.flow, 'id': 'absent'}
        self.assert_code('REFERENCE_MISSING', self.store.get, fake)

    def test_tampered_dependency_detected_transitively(self):
        result = self.checked_run()
        path = self.store.path('IntegrationFlow', 'delivery', 1)
        value = read_json(path)
        value['content']['name'] = 'Tampered'
        atomic_json(path, value)
        self.assert_code('INTEGRITY_ERROR', replay, self.store, result)

    def test_tampered_source_bytes_detected(self):
        source = self.sources[0]
        path = self.store.path(source['kind'], source['id'], source['revision'])
        value = read_json(path)
        value['content']['text'] += 'changed'
        atomic_json(path, value)
        self.assert_code('INTEGRITY_ERROR', self.store.get, source)

    def test_dossier_rejects_wrong_reference_kind(self):
        with self.store.transaction():
            self.assert_code('REFERENCE_TYPE', make_dossier, self.store, 'wrong', 'x', self.flow,
                             self.req, self.context, self.sources)


class CatalogTests(Fixture):
    def test_federation_snapshots_are_independent_of_later_files(self):
        original = self.store.get(self.sources[0])
        (self.catalog_root / 'source.txt').write_text('changed', encoding='utf-8', newline='\n')
        self.assertEqual(self.store.get(self.sources[0]), original)

    def test_source_update_creates_revision(self):
        (self.catalog_root / 'source.txt').write_text('changed', encoding='utf-8', newline='\n')
        with self.store.transaction():
            refs, _ = import_catalogs(self.store, [self.catalog])
        self.assertEqual(refs[0]['revision'], 2)
        self.assertNotEqual(refs[0]['sha256'], self.sources[0]['sha256'])

    def test_path_traversal_in_catalog_rejected(self):
        value = read_json(self.catalog)
        value['sources'][0]['path'] = '../outside.txt'
        atomic_json(self.catalog, value)
        with self.store.transaction():
            self.assert_code('PATH_ESCAPE', import_catalogs, self.store, [self.catalog])

    def test_missing_source_has_no_partial_writes(self):
        value = read_json(self.catalog)
        value['sources'][0]['path'] = 'absent.txt'
        atomic_json(self.catalog, value)
        before = self.store.all_refs()
        with self.store.transaction():
            self.assert_code('SOURCE_UNAVAILABLE', import_catalogs, self.store, [self.catalog])
        self.assertEqual(before, self.store.all_refs())

    def test_conflicting_independent_rules_block(self):
        second = self.root / 'other catalog'
        shutil.copytree(self.catalog_root, second)
        value = read_json(second / 'rules.json')
        value['id'] = 'other-policy'
        value['rules'][0]['description'] = 'Contradictory definition'
        atomic_json(second / 'rules.json', value)
        with self.store.transaction():
            self.assert_code('RULE_CONFLICT', import_catalogs, self.store, [self.catalog, second / 'catalog.json'])

    def test_identical_federated_catalogs_deduplicate(self):
        with self.store.transaction():
            sources, policies = import_catalogs(self.store, [self.catalog, self.catalog])
        self.assertEqual(sources, self.sources)
        self.assertEqual(policies, self.rulesets)

    def test_ruleset_owner_must_match_catalog(self):
        value = read_json(self.catalog_root / 'rules.json')
        value['owner'] = 'another-owner'
        atomic_json(self.catalog_root / 'rules.json', value)
        with self.store.transaction():
            self.assert_code('OWNER_MISMATCH', import_catalogs, self.store, [self.catalog])


class PipelineTests(Fixture):
    def test_complete_without_ai_has_meaningful_checks(self):
        report = self.report(self.checked_run())
        self.assertEqual(report['mode'], 'Continue')
        passed = {f['rule_id'] for f in report['checks'] if f['status'] == 'PASS'}
        self.assertEqual(passed, {'example-source', 'example-auth', 'example-idempotency', 'example-retry', 'example-decimal'})
        self.assertEqual(self.store.all_refs('ArchitectureDecision'), [])

    def test_public_missing_authentication_is_blocked(self):
        flow = self.store.get(self.flow)['content']
        del flow['authentication']
        result = self.checked_run(self.new_dossier(flow=flow))
        self.assertEqual(self.report(result)['mode'], 'Blocked')
        self.assertTrue(self.store.get(result)['content']['arbitrations'])

    def test_unknown_applicability_is_partial(self):
        context = self.store.get(self.context)['content']
        del context['public_exposure']
        result = self.checked_run(self.new_dossier(context=context))
        self.assertEqual(self.report(result)['mode'], 'Partial')
        auth = next(f for f in self.report(result)['checks'] if f['rule_id'] == 'example-auth')
        self.assertEqual(auth['status'], 'NOT_EVALUATED')

    def test_nonpublic_rule_not_applicable(self):
        context = self.store.get(self.context)['content']
        context['public_exposure'] = False
        flow = self.store.get(self.flow)['content']
        del flow['authentication']
        report = self.report(self.checked_run(self.new_dossier(flow=flow, context=context)))
        self.assertEqual(report['mode'], 'Continue')
        self.assertEqual(next(f['status'] for f in report['checks'] if f['rule_id'] == 'example-auth'), 'NOT_APPLICABLE')

    def test_missing_source_is_not_success(self):
        report = self.report(self.checked_run(self.new_dossier(sources=[])))
        self.assertEqual(report['mode'], 'Blocked')

    def test_declared_retry_4xx_violates_profile(self):
        value = self.store.get(self.flow)['content']
        value['transport']['retry_4xx'] = True
        self.assertEqual(self.report(self.checked_run(self.new_dossier(flow=value)))['mode'], 'Blocked')

    def test_event_idempotency_unknown_is_failure(self):
        value = self.store.get(self.flow)['content']
        value['transport']['idempotency'] = 'unknown'
        self.assertEqual(self.report(self.checked_run(self.new_dossier(flow=value)))['mode'], 'Blocked')

    def test_missing_decimal_strategy_fails_financial_profile(self):
        value = self.store.get(self.flow)['content']
        value['mapping'] = {}
        self.assertEqual(self.report(self.checked_run(self.new_dossier(flow=value)))['mode'], 'Blocked')

    def test_human_rule_produces_arbitration_not_approval(self):
        value = self.store.get(self.context)['content']
        value['organization'] = 'synthetic-regulated'
        result = self.checked_run(self.new_dossier(context=value))
        self.assertEqual(self.report(result)['mode'], 'Partial')
        reqs = [self.store.get(r)['content'] for r in self.store.get(result)['content']['arbitrations']]
        self.assertEqual([a['rule_id'] for a in reqs], ['example-human'])
        self.assertEqual(self.store.all_refs('ArchitectureDecision'), [])

    def test_validation_recomputes_rather_than_trusting_result(self):
        value = self.store.get(self.flow)['content']
        del value['authentication']
        dossier = self.new_dossier(flow=value)
        with self.store.transaction():
            result = analyze(self.store, dossier, self.rulesets)
            content = self.store.get(result)['content']
            next(f for f in content['findings'] if f['rule_id'] == 'example-auth')['status'] = 'PASS'
            fake = save(self.store, 'AnalysisResult', 'forged-analysis', content)
        self.assert_code('ANALYSIS_MISMATCH', validate_analysis, self.store, fake)

    def test_pipeline_is_idempotent_for_frozen_inputs(self):
        a, b = self.checked_run(), self.checked_run()
        self.assertEqual(a, b)

    def test_replay_pinned_inputs_after_source_change(self):
        result = self.checked_run()
        (self.catalog_root / 'source.txt').write_text('new text', encoding='utf-8', newline='\n')
        with self.store.transaction():
            import_catalogs(self.store, [self.catalog])
        self.assertTrue(replay(self.store, result)['identical'])

    def test_engine_change_refuses_exact_replay_claim(self):
        result = self.checked_run()
        with patch('iaf.service.fingerprint', return_value='f' * 64):
            self.assert_code('RUN_MISMATCH', replay, self.store, result)

    def test_run_cannot_drop_required_arbitration(self):
        value = self.store.get(self.context)['content']
        del value['public_exposure']
        result = self.checked_run(self.new_dossier(context=value))
        with self.store.transaction():
            content = self.store.get(result)['content']
            content['arbitrations'] = []
            forged = save(self.store, 'Run', 'forged-run', content)
        self.assert_code('ARBITRATION_MISMATCH', replay, self.store, forged)

    def test_result_from_wrong_module_rejected(self):
        self.assert_code('REFERENCE_TYPE', validate_analysis, self.store, self.dossier)


class ProviderTests(Fixture):
    def provider(self, **updates):
        value = {'provider': 'fixture-A', 'model': 'synthetic-only', 'prompt_version': 'p/1',
                 'findings': [{'rule_id': 'example-advice', 'message': 'Consultative only', 'evidence': self.sources}]}
        value.update(updates)
        path = self.root / 'contribution.json'
        atomic_json(path, value)
        return FileProvider(path)

    def test_advisory_never_passes_a_control(self):
        result = self.checked_run(provider=self.provider())
        finding = next(f for f in self.report(result)['checks'] if f['rule_id'] == 'example-advice')
        self.assertEqual(finding['status'], 'ADVISORY')
        self.assertEqual(self.report(result)['mode'], 'Continue')

    def test_provider_cannot_override_deterministic_rule(self):
        provider = self.provider(findings=[{'rule_id': 'example-auth', 'message': 'Trust me', 'evidence': self.sources}])
        self.assert_code('PROVIDER_INVALID', self.checked_run, provider=provider)

    def test_foreign_citation_rejected(self):
        provider = self.provider(findings=[{'rule_id': 'example-advice', 'message': 'x',
                                         'evidence': [{**self.sources[0], 'id': 'outside'}]}])
        self.assert_code('EVIDENCE_INVALID', self.checked_run, provider=provider)

    def test_missing_provider_citation_rejected(self):
        provider = self.provider(findings=[{'rule_id': 'example-advice', 'message': 'x', 'evidence': []}])
        self.assert_code('CONTRACT_INVALID', self.checked_run, provider=provider)

    def test_two_provider_labels_keep_contracts_and_checks(self):
        a = self.checked_run(provider=self.provider(provider='fixture-A'))
        b = self.checked_run(provider=self.provider(provider='fixture-B'))
        self.assertEqual(self.report(a)['checks'], self.report(b)['checks'])
        self.assertNotEqual(a, b)


class GovernanceTests(Fixture):
    def test_decision_requires_rationale(self):
        self.assert_code('RATIONALE_REQUIRED', self.decision, rationale=' ')

    def test_unauthorized_actor_rejected(self):
        with patch('iaf.service.getpass.getuser', return_value='intruder'):
            self.assert_code('ACTOR_UNAUTHORIZED', self.decision)

    def test_blocked_run_cannot_be_approved(self):
        value = self.store.get(self.flow)['content']
        del value['authentication']
        bad = self.checked_run(self.new_dossier(flow=value))
        self.assert_code('APPROVAL_BLOCKED', self.decision, bad)

    def test_nonwaivable_rule_cannot_be_waived(self):
        value = self.store.get(self.context)['content']
        del value['public_exposure']
        partial = self.checked_run(self.new_dossier(context=value))
        self.assert_code('NONWAIVABLE', self.decision, partial, outcome='approve_with_exceptions', exceptions=['example-auth'])

    def test_human_exception_requires_exact_unresolved_list(self):
        value = self.store.get(self.context)['content']
        value['organization'] = 'synthetic-regulated'
        pending = self.checked_run(self.new_dossier(context=value))
        self.assert_code('EXCEPTIONS_INCOMPLETE', self.decision, pending, outcome='approve_with_exceptions')
        decision = self.decision(pending, outcome='approve_with_exceptions', exceptions=['example-human'])
        self.assertEqual(self.store.get(decision)['content']['exceptions'], ['example-human'])

    def test_demonstration_is_never_a_real_approval(self):
        self.decision()
        self.assertFalse(impact(self.store)['decisions'][0]['approval_applies'])
        self.assertEqual(impact(self.store)['decisions'][0]['assurance'], 'demonstration')

    def test_new_flow_revision_is_not_covered(self):
        decision = self.decision()
        old = self.store.get(decision)
        value = self.store.get(self.flow)['content']
        value['name'] = 'Revised flow'
        self.new_dossier(flow=value)
        row = impact(self.store)['decisions'][0]
        self.assertEqual(row['state'], 'to_reconsider')
        self.assertEqual(self.store.get(decision), old)
        self.assertTrue(any(c['used']['kind'] == 'IntegrationFlow' for c in row['changes']))

    def test_indirect_source_impact_reaches_decision(self):
        decision = self.decision()
        old = canonical(self.store.get(decision))
        (self.catalog_root / 'source.txt').write_text('new source', encoding='utf-8', newline='\n')
        with self.store.transaction():
            import_catalogs(self.store, [self.catalog])
        row = impact(self.store)['decisions'][0]
        self.assertEqual(row['state'], 'to_reconsider')
        self.assertTrue(any(c['used']['kind'] == 'SourceSnapshot' for c in row['changes']))
        self.assertEqual(canonical(self.store.get(decision)), old)

    def test_successor_preserves_history_and_marks_previous(self):
        result = self.checked_run()
        first = self.decision(result)
        second = self.decision(result, identifier='second', previous=first, outcome='defer')
        rows = impact(self.store)['decisions']
        self.assertEqual(next(r['state'] for r in rows if r['decision'] == first), 'superseded')
        self.assertEqual(self.store.get(second)['content']['previous'], first)

    def test_conflicting_new_decision_requires_previous(self):
        result = self.checked_run()
        self.decision(result)
        self.assert_code('PREVIOUS_REQUIRED', self.decision, result, identifier='second')

    def test_identical_decision_command_is_idempotent(self):
        result = self.checked_run()
        self.assertEqual(self.decision(result), self.decision(result))

    def test_real_local_decision_requires_local_workspace(self):
        self.store.config['mode'] = 'local'
        atomic_json(self.store.root / 'workspace.json', self.store.config)
        decision = self.decision()
        self.assertEqual(self.store.get(decision)['content']['assurance'], 'local_os')
        self.assertTrue(impact(self.store)['decisions'][0]['approval_applies'])
        other = Store.initialize(self.root / 'other')
        other.import_bundle(self.store.bundle([decision]))
        row = impact(other)['decisions'][0]
        self.assertEqual(row['state'], 'requires_local_ratification')
        self.assertFalse(row['approval_applies'])


class BundleTests(Fixture):
    def test_portable_bundle_replays_in_another_workspace(self):
        result = self.checked_run()
        other = Store.initialize(self.root / 'other')
        other.import_bundle(self.store.bundle([result]))
        self.assertTrue(replay(other, result)['identical'])

    def test_checksum_tampering_rejected(self):
        bundle = self.store.bundle([self.checked_run()])
        bundle['sha256'] = '0' * 64
        other = Store.initialize(self.root / 'other')
        self.assert_code('INTEGRITY_ERROR', other.import_bundle, bundle)
        self.assertEqual(other.all_refs(), [])

    def test_missing_transitive_dependency_rejected(self):
        bundle = self.store.bundle([self.checked_run()])
        bundle['payload']['artifacts'] = [a for a in bundle['payload']['artifacts'] if a['kind'] != 'SourceSnapshot']
        bundle['sha256'] = digest(bundle['payload'])
        other = Store.initialize(self.root / 'other')
        self.assert_code('BUNDLE_INVALID', other.import_bundle, bundle)
        self.assertEqual(other.all_refs(), [])

    def test_existing_revision_conflict_is_atomic(self):
        result = self.checked_run()
        bundle = self.store.bundle([result])
        other = Store.initialize(self.root / 'other')
        with other.transaction():
            save(other, 'IntegrationFlow', 'delivery', {'name': 'Different', 'pattern': 'file'})
        before = other.all_refs()
        self.assert_code('REVISION_CONFLICT', other.import_bundle, bundle)
        self.assertEqual(before, other.all_refs())

    def test_bundle_import_is_idempotent(self):
        bundle = self.store.bundle([self.checked_run()])
        other = Store.initialize(self.root / 'other')
        other.import_bundle(bundle)
        before = other.all_refs()
        other.import_bundle(bundle)
        self.assertEqual(before, other.all_refs())

    def test_report_exposes_limits_and_no_implicit_approval(self):
        text = markdown(self.store, self.checked_run())
        self.assertIn('No decision recorded', text)
        self.assertIn('example-auth', text)
        self.assertIn('not to an observed deployment', text)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.workspace = self.root / 'workspace with spaces'

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *args):
        result = subprocess.run([sys.executable, '-m', 'iaf', '--workspace', str(self.workspace), *args],
                                cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        content = result.stdout if result.returncode in (0, 2, 3) else result.stderr
        return result.returncode, json.loads(content)

    def test_cli_real_lifecycle(self):
        self.assertEqual(self.invoke('init', '--git')[0], 0)
        refs = {}
        for name, kind in [('requirement', 'IntegrationRequirement'), ('flow', 'IntegrationFlow'), ('context', 'ArchitectureContext')]:
            code, value = self.invoke('put', '--kind', kind, '--id', name, '--file', str(ROOT / 'examples' / (name + '.json')))
            self.assertEqual(code, 0)
            refs[name] = value['token']
        code, catalog = self.invoke('catalog', str(ROOT / 'examples' / 'catalog' / 'catalog.json'))
        self.assertEqual(code, 0)
        def token(ref):
            return Store.token(ref)
        code, dossier = self.invoke('dossier', '--id', 'delivery', '--name', 'CLI test',
            '--requirement', refs['requirement'], '--flow', refs['flow'], '--context', refs['context'],
            '--source', token(catalog['sources'][0]))
        self.assertEqual(code, 0)
        code, result = self.invoke('run', '--dossier', dossier['token'], '--ruleset', token(catalog['rulesets'][0]))
        self.assertEqual(code, 0)
        self.assertEqual(result['approval'], 'not_recorded')
        self.assertTrue(self.invoke('replay', '--run', result['token'])[1]['identical'])
        code, value = self.invoke('report', '--run', result['token'], '--output', str(self.root / 'review.md'))
        self.assertEqual(code, 0)
        self.assertTrue((self.root / 'review.md').exists())
        self.assertEqual(self.invoke('verify')[0], 0)

    def test_structured_error_for_uninitialized_workspace(self):
        code, value = self.invoke('list')
        self.assertEqual(code, 4)
        self.assertEqual(value['mode'], 'Blocked')

    def test_cli_rejects_overwriting_workspace(self):
        self.invoke('init')
        code, value = self.invoke('init')
        self.assertEqual(code, 4)
        self.assertEqual(value['error']['code'], 'ALREADY_INITIALIZED')

    def test_demo_runs_complete_scenarios(self):
        output = self.root / 'demo'
        code, value = self.invoke('demo', '--output', str(output))
        self.assertEqual(code, 0, value)
        self.assertEqual(value['scenarios']['missing_auth'], 'Blocked')
        self.assertEqual(value['bundle_roundtrip'], 'passed')
        self.assertTrue((output / 'corrected.md').exists())


if __name__ == '__main__':
    unittest.main()
