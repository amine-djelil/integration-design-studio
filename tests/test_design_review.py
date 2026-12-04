"""Unified design acceptance boundaries; all decision exercises are synthetic."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from iaf.design import build, revise, review_status, verify_document
from iaf.design_contracts import check_options, check_justifications
from iaf.engine import UNKNOWN_APPLICABILITY, applicability
from iaf.service import validate_analysis
from iaf.model import FrameworkError, digest, read_json
from iaf.service import impact, make_dossier, record_decision, run, save
from iaf.store import Store

ROOT = Path(__file__).resolve().parents[1]


class DesignReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project'
        base = ROOT / 'examples/design'
        self.brief = read_json(base / 'need.json')
        self.profile = read_json(base / 'workato.json')
        self.options = read_json(base / 'options.json')
        self.justifications = read_json(base / 'justifications.json')

    def assert_code(self, expected, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, expected)

    def create(self, detailed=True):
        result = build(self.brief, self.profile, self.root, classification='synthetic',
                       options=self.options if detailed else None,
                       justifications=self.justifications if detailed else None)
        self.store = Store(self.root / 'workspace')
        self.doc = read_json(self.root / 'design.json')
        return result

    def validation(self, ref=None):
        content = self.store.get(ref or self.doc['run'])['content']
        return self.store.get(content['validation'])['content']

    def synthetic_decision(self, run_ref=None, identifier='synthetic-review'):
        run_ref = run_ref or self.doc['run']
        findings = self.validation(run_ref)['checks']
        resolutions = {f['rule_id']: 'SYNTHETIC TEST ONLY: reviewed exact archived inputs and accepted design assumption.'
                       for f in findings if f['method'] == 'human' and f['status'] == 'NOT_EVALUATED'}
        return record_decision(self.store, identifier, run_ref, 'approve',
                               'SYNTHETIC TEST ONLY, no real approval', resolutions=resolutions)

    def minimal_policy(self):
        value = {'schema': 'rule-bundle/1.0', 'id': 'minimal', 'version': '1', 'owner': 'synthetic',
            'rules': [{'id': 'name-present', 'version': '1', 'description': 'A deliberately weak policy',
                      'owner': 'synthetic', 'scope': 'generic', 'method': 'deterministic',
                      'severity': 'error', 'mandatory': True, 'waivable': False, 'applies': [],
                      'predicate': {'op': 'nonempty', 'path': 'flow.content.name'}}]}
        with self.store.transaction():
            return save(self.store, 'RuleSet', 'minimal', value)

    def test_build_creates_analysis_validation_arbitrations_and_run(self):
        result = self.create()
        kinds = {r['kind'] for r in self.store.all_refs()}
        self.assertTrue({'AnalysisResult', 'ValidationReport', 'ArbitrationRequest', 'Run'} <= kinds)
        self.assertNotIn('ArchitectureDecision', kinds)
        self.assertEqual(result['mode'], self.validation()['mode'])
        self.assertTrue(verify_document(self.root / 'design.json')['identical'])

    def test_missing_requirement_blocks_even_a_legacy_run_with_weak_rules(self):
        self.brief['requirements'].append({'id': 'lost', 'statement': 'Audit trail', 'acceptance': 'Trace exists'})
        self.create(detailed=False)
        legacy = run(self.store, self.doc['dossier'], [self.minimal_policy()])
        self.assertEqual(self.validation(legacy)['mode'], 'Blocked')
        self.assert_code('APPROVAL_BLOCKED', self.synthetic_decision, legacy)

    def test_ordinary_run_cannot_skip_pending_design_checks(self):
        self.create()
        legacy = run(self.store, self.doc['dossier'], [self.minimal_policy()])
        self.assertEqual(self.validation(legacy)['mode'], 'Partial')
        self.assertTrue(any(c['rule_id'].startswith('iaf-design-') for c in self.validation(legacy)['checks']))

    def test_missing_structured_records_prevent_approval_despite_human_resolutions(self):
        self.create(detailed=False)
        self.assert_code('APPROVAL_BLOCKED', self.synthetic_decision)

    def test_no_proposed_option_is_a_nonwaivable_failure(self):
        self.options['proposed_option'] = None
        self.create()
        self.assertEqual(self.validation()['mode'], 'Blocked')
        self.assert_code('APPROVAL_BLOCKED', self.synthetic_decision)

    def test_documented_mechanisms_still_require_human_satisfaction_review(self):
        self.create()
        checks = self.validation()['checks']
        pending = [c for c in checks if c['message'].startswith('satisfaction-no-duplicate:')]
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]['status'], 'NOT_EVALUATED')
        self.assertEqual(pending[0]['method'], 'human')

    def test_reception_link_is_not_enough_to_approve_idempotency(self):
        self.brief['steps'][0]['requirement_ids'].append('no-duplicate')
        self.brief['steps'][2]['requirement_ids'].remove('no-duplicate')
        self.create(detailed=False)
        checks = self.validation()['checks']
        self.assertTrue(any(c['message'].startswith('coverage-no-duplicate:') and c['status'] == 'PASS' for c in checks))
        self.assertTrue(any(c['message'].startswith('mechanism-no-duplicate:') and c['status'] == 'NOT_EVALUATED' for c in checks))
        self.assert_code('APPROVAL_BLOCKED', self.synthetic_decision)

    def test_synthetic_human_approval_is_bound_to_full_design(self):
        self.create()
        ref = self.synthetic_decision()
        content = self.store.get(ref)['content']
        self.assertEqual(content['assurance'], 'demonstration')
        self.assertEqual(content['run'], self.doc['run'])
        closure = self.store.closure([ref])
        origins = {a['content']['origin'] for a in closure if a['kind'] == 'SourceSnapshot'}
        self.assertTrue({'urn:iaf:design-options', 'urn:iaf:design-justifications', 'urn:iaf:design-proposal'} <= origins)
        self.assertFalse(review_status(self.root / 'design.json')['approval_applies'])

    def test_unsupported_target_cannot_be_accepted_as_ordinary_arbitration(self):
        self.profile['capabilities'][0]['status'] = 'unsupported'
        self.create()
        self.assertEqual(self.validation()['mode'], 'Blocked')
        self.assert_code('APPROVAL_BLOCKED', self.synthetic_decision)

    def test_removed_builtin_findings_fail_independent_validation(self):
        self.create()
        analysis = self.store.get(self.store.get(self.doc['run'])['content']['analysis'])['content']
        analysis['findings'] = [f for f in analysis['findings'] if not f['rule_id'].startswith('iaf-design-')]
        with self.store.transaction():
            forged = save(self.store, 'AnalysisResult', 'omitted-controls', analysis)
        self.assert_code('ANALYSIS_MISMATCH', validate_analysis, self.store, forged)

    def test_removing_all_design_sources_cannot_hide_flow_lineage(self):
        self.create()
        original = self.store.get(self.doc['dossier'])['content']
        with self.store.transaction():
            stripped = make_dossier(self.store, 'stripped', original['name'], original['requirement'],
                                    original['flow'], original['context'], [])
        self.assert_code('DESIGN_LINEAGE', run, self.store, stripped, [self.minimal_policy()])

    def test_options_must_use_identical_criteria(self):
        self.options['alternatives'][0]['assessments'].pop()
        self.assert_code('DESIGN_COMPARISON', check_options, self.options, self.brief)

    def test_options_and_justifications_are_bound_to_exact_brief(self):
        changed = deepcopy(self.brief)
        changed['objective'] += ' Updated'
        self.assert_code('DESIGN_BASIS', check_options, self.options, changed)
        self.assert_code('DESIGN_BASIS', check_justifications, self.justifications, changed)

    def test_justification_cannot_reference_unrelated_step(self):
        self.justifications['items'][1]['step_ids'] = ['receive-order']
        self.assert_code('DESIGN_REFERENCE', check_justifications, self.justifications, self.brief)

    def test_revision_preserves_old_document_and_signals_decision_impact(self):
        self.create()
        decision = self.synthetic_decision()
        before = (self.root / 'design.json').read_bytes()
        changed = deepcopy(self.options)
        changed['proposed_option'] = 'direct-request'
        result = revise(self.root / 'design.json', options=changed)
        self.assertEqual((self.root / 'design.json').read_bytes(), before)
        self.assertTrue(verify_document(self.root / 'design.json')['identical'])
        self.assertTrue(verify_document(result['document'])['identical'])
        new = read_json(result['document'])
        self.assertNotEqual(new['run'], self.doc['run'])
        self.assertEqual(new['dossier']['revision'], self.doc['dossier']['revision'] + 1)
        row = next(r for r in impact(self.store)['decisions'] if r['decision'] == decision)
        self.assertEqual(row['state'], 'to_reconsider')
        self.assertEqual(review_status(result['document'])['decisions'], [])

    def test_stale_revision_base_is_rejected(self):
        self.create()
        changed = deepcopy(self.options)
        changed['proposed_option'] = 'direct-request'
        revise(self.root / 'design.json', options=changed)
        self.assert_code('DESIGN_STALE_BASE', revise, self.root / 'design.json', options=self.options)

    def test_no_change_does_not_create_revision(self):
        self.create()
        self.assert_code('DESIGN_NO_CHANGE', revise, self.root / 'design.json')

    def test_scope_without_matching_context_selector_remains_unknown(self):
        rule = {'scope': 'organization', 'applies': []}
        data = {'context': {'content': {'organization': 'company-a'}}}
        self.assertEqual(applicability(rule, data), 'UNKNOWN')
        rule['applies'] = [{'path': 'context.content.organization', 'equals': 'company-b'}]
        self.assertEqual(applicability(rule, data), 'NO')
        rule['applies'][0]['equals'] = 'company-a'
        self.assertEqual(applicability(rule, data), 'YES')

    def test_unbound_platform_is_unknown_not_nonapplicable(self):
        rule = {'scope': 'technology', 'applies': [{'path': 'context.content.platform', 'equals': 'target-a'}]}
        self.assertEqual(applicability(rule, {'context': {'content': {'platform': 'UNBOUND'}}}), 'UNKNOWN')

    def test_organization_profile_requires_explicit_organization_before_approval(self):
        self.profile['organization_rules'] = [{'id': 'example-policy', 'statement': 'Use project gateway', 'owner': 'synthetic'}]
        self.create()
        self.assertTrue(any(f['message'].startswith('organization-context:') for f in self.validation()['checks']))
        self.assert_code('APPROVAL_BLOCKED', self.synthetic_decision)

    def test_explicit_organization_is_pinned_in_context(self):
        self.profile.update(schema='design-profile/0.2', organization='fictional-company')
        self.create()
        dossier = self.store.get(self.doc['dossier'])['content']
        context = self.store.get(dossier['context'])['content']
        self.assertEqual(context['organization'], 'fictional-company')
        self.assertEqual(context['platform'], self.profile['target'])

    def test_arbitrations_explain_design_question(self):
        self.create()
        records = [self.store.get(ref)['content'] for ref in self.store.get(self.doc['run'])['content']['arbitrations']]
        choice = next(a for a in records if 'option-review:' in a['question'])
        self.assertIn('event-orchestration', choice['question'])
        self.assertIn('accept_proposal', choice['options'])

    def test_report_exposes_options_and_mechanisms(self):
        self.create()
        text = (self.root / 'DESIGN.md').read_text(encoding='utf-8')
        for value in ('Direct request and response', 'Revisit when', 'Requirement justification', 'satisfaction-no-duplicate', 'Expected arbitrations'):
            self.assertIn(value, text)

    def test_human_rule_cannot_resolve_unknown_applicability(self):
        self.create()
        ref = self.minimal_policy()
        content = self.store.get(ref)['content']
        content['rules'][0].update(scope='organization', method='human', applies=[])
        with self.store.transaction():
            ref = save(self.store, 'RuleSet', 'minimal', content)
        result = run(self.store, self.doc['dossier'], [ref])
        check = next(f for f in self.validation(result)['checks'] if f['rule_id'] == 'name-present')
        self.assertEqual(check['status'], 'NOT_EVALUATED')
        # The finding keeps the declared method (the report must not relabel a human rule),
        # but the unknown applicability is neither acceptable as proposed nor resolvable.
        self.assertEqual(check['method'], 'human')
        self.assertEqual(check['message'], UNKNOWN_APPLICABILITY)
        pending = next(a for a in self.store.get(result)['content']['arbitrations']
                       if self.store.get(a)['content']['rule_id'] == 'name-present')
        self.assertNotIn('accept_proposal', self.store.get(pending)['content']['options'])
        self.assert_code('RESOLUTION_INVALID', self.synthetic_decision, result)
        self.assert_code('APPROVAL_BLOCKED', record_decision, self.store, 'synthetic-review', result, 'approve',
                         'SYNTHETIC TEST ONLY, no real approval')

    def test_changed_canonical_context_cannot_bypass_pinned_profile(self):
        self.create()
        dossier = self.store.get(self.doc['dossier'])['content']
        with self.store.transaction():
            context = save(self.store, 'ArchitectureContext', 'wrong-context',
                           {'name': 'Forged context', 'platform': 'other-target', 'organization': 'other-company'})
            forged = make_dossier(self.store, 'wrong-context', dossier['name'], dossier['requirement'],
                                  dossier['flow'], context, dossier['sources'])
        self.assert_code('DESIGN_CONTEXT', run, self.store, forged, [self.minimal_policy()])

    def test_schema_valid_document_tamper_is_rejected(self):
        self.create()
        from iaf.store import atomic_json
        self.doc['proposal']['intent']['objective'] += ' altered'
        atomic_json(self.root / 'design.json', self.doc)
        self.assert_code('DESIGN_TAMPERED', verify_document, self.root / 'design.json')

    def test_empty_human_form_does_not_approve_anything(self):
        self.create()
        from iaf.review_forms import make_form, load_resolutions
        from iaf.store import atomic_json
        path = self.root / 'review.json'
        atomic_json(path, make_form(self.store, self.doc['run']))
        self.assert_code('RESOLUTION_INVALID', load_resolutions, self.store, self.doc['run'], path)
        self.assertEqual(self.store.all_refs('ArchitectureDecision'), [])

    def test_completed_synthetic_form_is_bound_to_exact_run(self):
        self.create()
        from iaf.review_forms import make_form, load_resolutions
        from iaf.store import atomic_json
        form = make_form(self.store, self.doc['run'])
        for item in form['items']:
            item['rationale'] = 'SYNTHETIC TEST ONLY: explicit reviewed design assumption'
        path = self.root / 'review.json'
        atomic_json(path, form)
        resolutions = load_resolutions(self.store, self.doc['run'], path)
        self.assertEqual(len(resolutions), len(form['items']))
        ref = record_decision(self.store, 'form-example', self.doc['run'], 'approve',
                              'SYNTHETIC TEST ONLY', resolutions=resolutions)
        self.assertEqual(self.store.get(ref)['content']['assurance'], 'demonstration')
        changed = deepcopy(self.options)
        changed['proposed_option'] = 'direct-request'
        result = revise(self.root / 'design.json', options=changed)
        self.assert_code('REVIEW_FORM_STALE', load_resolutions, self.store, result['run'], path)

    def test_human_form_cannot_change_question_or_duplicate_items(self):
        self.create()
        from iaf.review_forms import make_form, load_resolutions
        from iaf.store import atomic_json
        form = make_form(self.store, self.doc['run'])
        for item in form['items']:
            item['rationale'] = 'SYNTHETIC TEST ONLY: reviewed'
        form['items'][0]['question'] = 'Different question'
        path = self.root / 'review.json'
        atomic_json(path, form)
        self.assert_code('REVIEW_FORM_SCOPE', load_resolutions, self.store, self.doc['run'], path)

    def test_review_demo_requires_demonstration_workspace(self):
        self.create()
        from iaf.review_demo import synthetic_decision
        self.store.config['mode'] = 'local'
        self.assert_code('DEMO_ONLY', synthetic_decision, self.store, self.doc['run'], 'forbidden')

    def test_cli_revision_form_decision_and_status_are_consistent(self):
        self.create()
        import contextlib, io, json
        from iaf.cli import main
        from iaf.store import atomic_json
        changed = deepcopy(self.options)
        changed['proposed_option'] = 'direct-request'
        options_path = self.root / 'changed-options.json'
        atomic_json(options_path, changed)
        def call(args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(args)
            return code, json.loads(out.getvalue()) if out.getvalue() else err.getvalue()
        code, revised = call(['design-revise', '--file', str(self.root / 'design.json'), '--options', str(options_path)])
        self.assertEqual(code, 2)
        form_path = self.root / 'review.json'
        workspace_args = ['--workspace', str(self.root / 'workspace')]
        code, _ = call(workspace_args + ['review-form', '--run', revised['run_token'], '--output', str(form_path)])
        self.assertEqual(code, 0)
        form = read_json(form_path)
        for item in form['items']:
            item['rationale'] = 'SYNTHETIC CLI TEST ONLY: explicit review'
        atomic_json(form_path, form)
        code, _ = call(workspace_args + ['decision', '--id', 'cli-synthetic', '--run', revised['run_token'],
                                        '--outcome', 'approve', '--rationale', 'SYNTHETIC TEST ONLY',
                                        '--resolutions-file', str(form_path)])
        self.assertEqual(code, 0)
        code, status = call(['design-status', '--file', revised['document']])
        self.assertEqual(code, 0)
        self.assertEqual(len(status['decisions']), 1)
        self.assertFalse(status['approval_applies'])

    def test_generated_question_cannot_collide_with_user_question(self):
        self.brief['unknowns'].append({'id': 'migration-reconciliation', 'owner': 'synthetic', 'question': 'Another question'})
        from iaf.design import propose
        from iaf.design_adapters import source_observations
        evidence = source_observations(read_json(ROOT / 'examples/design/migration-plan.synthetic.json'))
        self.assert_code('DESIGN_DUPLICATE', propose, self.brief, self.profile, evidence)


if __name__ == '__main__':
    unittest.main()
