"""Guided entry, governed rule boundaries and historical replay regression cases."""
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
import contextlib
import io
import tempfile
import unittest
from unittest.mock import patch

from iaf.cli import main
from iaf.design import build, revise, verify_document
from iaf.engine import applicability
from iaf.intake import guide, collect
from iaf.model import FrameworkError, read_json, digest
from iaf.policy import check_current, ORIGIN, CATALOG, SNAPSHOT, applies
from iaf.service import run, replay, record_decision, make_dossier
from iaf.store import Store, atomic_json

ROOT = Path(__file__).resolve().parents[1]


class GuidedPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.intake = read_json(ROOT / 'examples/guided/intake.json')
        self.answers = read_json(ROOT / 'examples/guided/answers.json')
        self.need = read_json(ROOT / 'examples/design/need.json')
        self.profile = read_json(ROOT / 'examples/design/workato.json')
        self.profile.update(schema='design-profile/0.2', organization='EXAMPLE_ONLY')

    def assert_code(self, code, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def policy(self, approved=False, organization=False, expires=None):
        filename = 'organization-rules.json' if organization else 'generic-rules.json'
        rule = read_json(ROOT / 'examples/governance' / filename)[0]
        if approved:
            # Synthetic lifecycle declarations for a test, not real approval evidence.
            rule['status'] = 'approved'
            rule['review'] = {'validated_by': 'synthetic-test-only', 'approval_pr': 'synthetic:review/1'}
            rule['valid_from'] = (date.today() - timedelta(days=2)).isoformat()
            rule['expires_on'] = (expires or date.today() + timedelta(days=2)).isoformat()
            for source in rule['sources']:
                source.update(url='synthetic:policy/1', version='1', locator='1', verified_on=rule['valid_from'])
        return rule

    def catalog(self, rules):
        root = self.root / ('catalog-' + digest(rules)[:12])
        root.mkdir(exist_ok=True)
        atomic_json(root / 'rules.json', rules)
        atomic_json(root / 'catalog.json', {'schema': 'governed-catalog/0.1', 'id': 'test-policy',
            'version': '1', 'owner': 'synthetic-test-only', 'files': ['rules.json']})
        return str(root / 'catalog.json')

    def design(self, rules):
        output = self.root / 'design'
        result = build(self.need, self.profile, output, classification='synthetic', catalogs=[self.catalog(rules)])
        store = Store(output / 'workspace')
        report = store.get(store.get(result['run'])['content']['validation'])['content']
        return result, store, report

    def test_initial_phrase_yields_questions_and_two_candidates_without_fabricated_design(self):
        result, code = guide(self.root / 'initial', objective='Transmettre une commande.')
        self.assertEqual(code, 2)
        self.assertEqual(result['stage'], 'QUESTIONS_REQUIRED')
        self.assertFalse((self.root / 'initial/project').exists())
        self.assertIn('Durable asynchronous', (self.root / 'initial/GUIDE.md').read_text(encoding='utf-8'))
        self.assertTrue(all(v is None for v in read_json(self.root / 'initial/answers.json')['values'].values()))

    def test_filled_answers_generate_replayable_design_with_exact_units_and_contract(self):
        result, code = guide(self.root / 'guided', intake=self.intake, answers=self.answers, classification='synthetic')
        self.assertEqual(code, 2)
        self.assertEqual(result['stage'], 'DESIGN_PROPOSED')
        path = self.root / 'guided/project/design.json'
        self.assertTrue(verify_document(path)['identical'])
        proposal = read_json(path)['proposal']
        self.assertEqual(proposal['target']['name'], 'UNBOUND')
        self.assertIn('30000', str(proposal['intent']['requirements']))
        self.assertIn('120', str(proposal['intent']['requirements']))
        self.assertEqual(proposal['intent']['contracts'][0]['sha256'], digest(self.answers['values']['contract']['document']))
        self.assertIn('enqueue', [s['id'] for s in proposal['steps']])
        store = Store(path.parent / 'workspace')
        sources = [store.get(r)['content'] for r in store.get(read_json(path)['dossier'])['content']['sources']]
        raw = next(s for s in sources if s['origin'] == 'urn:iaf:guided-input')
        self.assertEqual(read_json(self.root / 'guided/answers.json'), self.answers)
        self.assertIn(self.answers['values']['idempotency_mechanism'], raw['text'])
        self.assertEqual(store.all_refs('ArchitectureDecision'), [])

    def test_request_response_has_no_invented_durable_channel(self):
        self.answers['values'].update(preferred_pattern='request-response', response_required=True)
        guide(self.root / 'sync', intake=self.intake, answers=self.answers)
        brief = read_json(self.root / 'sync/need.json')
        self.assertNotIn('channel', [p['id'] for p in brief['participants']])
        self.assertNotIn('enqueue', [s['id'] for s in brief['steps']])

    def test_new_objective_rejects_answers_from_previous_need(self):
        self.intake['objective'] = 'Un autre besoin'
        self.assert_code('INTAKE_BASIS', guide, self.root / 'wrong', intake=self.intake, answers=self.answers)

    def test_async_business_response_contradiction_refused(self):
        self.answers['values']['response_required'] = True
        self.assert_code('INTAKE_CONFLICT', guide, self.root / 'wrong', intake=self.intake, answers=self.answers)
        self.assertFalse((self.root / 'wrong').exists())

    def test_false_unknown_and_zero_are_distinct(self):
        self.answers['values']['response_required'] = 'false'
        self.assert_code('CONTRACT_INVALID', guide, self.root / 'wrong', intake=self.intake, answers=self.answers)
        self.answers['values']['response_required'] = False
        self.answers['values']['deadline_ms'] = 0
        self.assert_code('CONTRACT_INVALID', guide, self.root / 'wrong', intake=self.intake, answers=self.answers)

    def test_empty_contract_and_unknown_fields_refused(self):
        self.answers['values']['contract']['document'] = {}
        self.assert_code('INTAKE_CONTRACT', guide, self.root / 'wrong', intake=self.intake, answers=self.answers)
        self.answers['values']['injected'] = True
        self.assert_code('CONTRACT_INVALID', guide, self.root / 'wrong', intake=self.intake, answers=self.answers)

    def test_missing_answers_stay_open_without_default_deadline(self):
        self.answers['values']['deadline_ms'] = None
        self.answers['values']['idempotency_mechanism'] = None
        result, _ = guide(self.root / 'unknown', intake=self.intake, answers=self.answers)
        self.assertGreater(result['pending_questions'], 0)
        brief = read_json(self.root / 'unknown/need.json')
        self.assertNotIn('deadline-ms', [r['id'] for r in brief['requirements']])
        self.assertIn('answer-deadline-ms', [q['id'] for q in brief['unknowns']])

    def test_explicit_choice_is_required_before_detailed_design(self):
        self.answers['values']['preferred_pattern'] = None
        result, _ = guide(self.root / 'unselected', intake=self.intake, answers=self.answers)
        self.assertEqual(result['stage'], 'QUESTIONS_REQUIRED')
        self.assertFalse((self.root / 'unselected/project').exists())

    def test_no_output_overwrite(self):
        guide(self.root / 'initial', objective='Un besoin')
        self.assert_code('OUTPUT_EXISTS', guide, self.root / 'initial', objective='Un autre')

    def test_guided_cli_no_workspace_or_api_required(self):
        with contextlib.redirect_stdout(io.StringIO()):
            result = main(['guide', '--objective', 'Un besoin', '--output', str(self.root / 'cli')])
        self.assertEqual(result, 2)

    def test_interactive_collection_asks_only_missing_values_and_preserves_unknowns(self):
        answers = deepcopy(self.answers)
        answers['values']['deadline_ms'] = None
        answers['values']['response_required'] = None
        answers['values']['idempotency_owner'] = None
        responses = iter(['non', '0', '30000', '?'])
        messages = []
        collected = collect(self.intake, answers, lambda prompt: next(responses), messages.append)
        self.assertEqual(collected['values']['response_required'], False)
        self.assertEqual(collected['values']['deadline_ms'], 30000)
        self.assertIsNone(collected['values']['idempotency_owner'])
        self.assertIsNone(answers['values']['deadline_ms'])
        self.assertTrue(any('positive' in m for m in messages))

    def test_interactive_cancellation_does_not_create_a_project(self):
        with patch('builtins.input', side_effect=EOFError), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = main(['guide', '--objective', 'Un besoin', '--interactive', '--output', str(self.root / 'cancelled')])
        self.assertEqual(code, 130)
        self.assertFalse((self.root / 'cancelled').exists())

    def test_contains_requires_explicit_new_rule_bundle_version(self):
        from iaf.model import validate, RULE_BUNDLE
        bundle = read_json(ROOT / 'examples/catalog/rules.json')
        validate(bundle, RULE_BUNDLE)
        bundle['schema'] = 'rule-bundle/1.0'
        self.assert_code('CONTRACT_INVALID', validate, bundle, RULE_BUNDLE)

    def test_financial_tag_is_membership_not_exact_list(self):
        rule = next(r for r in read_json(ROOT / 'examples/catalog/rules.json')['rules'] if r['id'] == 'example-decimal')
        self.assertEqual(applicability(rule, {'context': {'content': {'tags': ['financial', 'critical']}}}), 'YES')
        self.assertEqual(applicability(rule, {'context': {'content': {'tags': ['critical']}}}), 'NO')
        self.assertEqual(applicability(rule, {'context': {'content': {'tags': 'financial'}}}), 'UNKNOWN')
        self.assertEqual(applicability(rule, {'context': {'content': {}}}), 'UNKNOWN')

    def test_draft_policy_blocks_and_cannot_be_resolved_as_human(self):
        result, store, report = self.design([self.policy()])
        self.assertEqual(result['mode'], 'Blocked')
        lifecycle = next(r for r in report['checks'] if r['rule_id'].startswith('iaf-policy-') and r['status'] == 'FAIL')
        self.assertEqual(lifecycle['method'], 'deterministic')
        self.assert_code('RESOLUTION_INVALID', record_decision, store, 'test-only', result['run'], 'approve',
                         'synthetic', resolutions={lifecycle['rule_id']: 'synthetic'})
        self.assertEqual(store.all_refs('ArchitectureDecision'), [])

    def test_status_alone_does_not_make_approved_policy(self):
        rule = self.policy()
        rule['status'] = 'approved'
        self.assert_code('POLICY_APPROVAL', self.design, [rule])

    def test_expired_policy_rejected_on_new_analysis(self):
        rule = self.policy(True, expires=date.today() - timedelta(days=1))
        self.assert_code('POLICY_EXPIRED', self.design, [rule])

    def test_retired_policy_blocks(self):
        rule = self.policy()
        rule['status'] = 'retired'
        result, _, _ = self.design([rule])
        self.assertEqual(result['mode'], 'Blocked')

    def test_scope_is_selected_explicitly(self):
        self.assertEqual(applies(self.policy(organization=True), {'organization': 'OTHER'}), 'NO')
        self.assertEqual(applies(self.policy(organization=True), {'organization': 'UNSPECIFIED'}), 'UNKNOWN')
        self.profile['organization'] = 'OTHER'
        _, _, report = self.design([self.policy(organization=True)])
        findings = [r for r in report['checks'] if r['rule_id'].startswith('iaf-policy-')]
        self.assertTrue(all(r['status'] == 'NOT_APPLICABLE' for r in findings))

    def test_governed_catalog_cannot_read_outside_its_directory(self):
        from iaf.policy import prepare
        path = Path(self.catalog([self.policy()]))
        manifest = read_json(path)
        manifest['files'] = ['../outside.json']
        atomic_json(path, manifest)
        self.assert_code('PATH_ESCAPE', prepare, path)

    def test_duplicate_ids_across_governed_catalogs_refused(self):
        a = self.policy()
        b = deepcopy(a)
        b['title'] += ' changed'
        first, second = self.catalog([a]), self.catalog([b])
        self.assert_code('CATALOG_CONFLICT', build, self.need, self.profile, self.root / 'duplicate', catalogs=[first, second])

    def test_declared_conflict_between_distinct_ids_blocks(self):
        a = self.policy(True)
        b = deepcopy(a)
        b['id'] = 'OTHER-RULE'
        a['conflicts_with'] = [b['id']]
        result, _, report = self.design([a, b])
        self.assertEqual(result['mode'], 'Blocked')
        self.assertTrue(any(r['status'] == 'FAIL' and 'Declared conflict' in r['message'] for r in report['checks']))

    def test_conflict_to_unloaded_policy_is_unknown_not_pass(self):
        a = self.policy(True)
        a['conflicts_with'] = ['UNLOADED']
        _, _, report = self.design([a])
        row = next(r for r in report['checks'] if 'Declared conflict' in r['message'])
        self.assertEqual(row['status'], 'NOT_EVALUATED')
        self.assertEqual(row['method'], 'deterministic')

    def test_policy_retained_on_target_revision_and_not_bypassed_by_ordinary_rules(self):
        result, store, report = self.design([self.policy()])
        # Ordinary run already has a baseline policy that does not itself enforce governance.
        rules = store.get(store.get(result['run'])['content']['analysis'])['content']['rulesets']
        new_run = run(store, store.get(result['run'])['content']['dossier'], rules)
        self.assertEqual(replay(store, new_run)['mode'], 'Blocked')
        target = read_json(ROOT / 'examples/design/boomi.json')
        revised = revise(self.root / 'design/design.json', profile=target)
        self.assertEqual(revised['mode'], 'Blocked')
        self.assertTrue(verify_document(revised['document'])['identical'])
        doc = read_json(revised['document'])
        refs = store.get(doc['dossier'])['content']['sources']
        self.assertTrue(any(store.get(r)['content']['origin'] == ORIGIN for r in refs))

    def test_policy_cannot_be_stripped_from_same_canonical_context(self):
        result, store, _ = self.design([self.policy()])
        dossier = store.get(store.get(result['run'])['content']['dossier'])['content']
        sources = [r for r in dossier['sources'] if store.get(r)['content']['origin'] != ORIGIN]
        with store.transaction():
            altered = make_dossier(store, 'stripped', dossier['name'], dossier['requirement'],
                                   dossier['flow'], dossier['context'], sources)
        rules = store.get(store.get(result['run'])['content']['analysis'])['content']['rulesets']
        self.assert_code('POLICY_LINEAGE', run, store, altered, rules)

    def test_expiration_does_not_rewrite_history_but_prevents_new_approval(self):
        result, store, _ = self.design([self.policy(True)])
        self.assertTrue(replay(store, result['run'])['identical'])
        dossier = store.get(result['run'])['content']['dossier']
        self.assert_code('POLICY_EXPIRED', check_current, store, dossier, date.today() + timedelta(days=3))
        with patch('iaf.policy.date') as mocked:
            mocked.today.return_value = date.today() + timedelta(days=3)
            mocked.fromisoformat.side_effect = date.fromisoformat
            self.assert_code('POLICY_EXPIRED', record_decision, store, 'test-only', result['run'], 'approve', 'synthetic')
        self.assertTrue(replay(store, result['run'])['identical'])

    def test_new_schemas_are_published(self):
        from iaf.intake import INTAKE, ANSWERS
        for key, value in {'intake': INTAKE, 'guided-answers': ANSWERS,
                           'governed-catalog': CATALOG, 'governed-snapshot': SNAPSHOT}.items():
            self.assertEqual(read_json(ROOT / 'iaf/schemas' / (key + '.schema.json')), value)


if __name__ == '__main__':
    unittest.main()
