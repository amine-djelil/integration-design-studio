"""Behavior design constraints and finite traces; never real platform evidence."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from iaf.behavior import check, findings, simulate, graph, from_answers
from iaf.design import revise, verify_document
from iaf.intake import guide, design_inputs
from iaf.model import FrameworkError, digest, read_json
from iaf.service import record_decision, run
from iaf.store import Store, atomic_json

ROOT = Path(__file__).resolve().parents[1]


class BehaviorTests(unittest.TestCase):
    def setUp(self):
        self.behavior = read_json(ROOT / 'examples/behavior/behavior.json')
        self.intake = read_json(ROOT / 'examples/guided/intake.json')
        self.answers = read_json(ROOT / 'examples/guided/answers.json')
        self.extra = read_json(ROOT / 'examples/behavior/answers.json')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def assert_code(self, code, fn, *args, **kwargs):
        with self.assertRaises(FrameworkError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def trace(self, events, behavior=None):
        b = behavior or self.behavior
        return simulate(b, {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(b), 'events': events})

    def project(self, extra=None):
        result, _ = guide(self.root / 'project', intake=self.intake, answers=self.answers,
                           behavior_answers=self.extra if extra is None else extra, classification='synthetic')
        path = self.root / 'project/project/design.json'
        doc = read_json(path)
        store = Store(path.parent / 'workspace')
        return result, path, doc, store

    def test_nominal(self):
        result = self.trace(['valid', 'persisted', 'business_success'])
        self.assertEqual(result['state'], 'COMPLETED')
        self.assertEqual(result['attempts'], 1)
        self.assertTrue(result['receipt_acknowledged'])

    def test_invalid_payload_is_rejected_before_delivery(self):
        result = self.trace(['invalid'])
        self.assertEqual(result['state'], 'REJECTED')
        self.assertEqual(result['attempts'], 0)
        self.assertFalse(result['receipt_acknowledged'])

    def test_failed_persistence_does_not_acknowledge(self):
        result = self.trace(['valid', 'persistence_failed'])
        self.assertEqual(result['state'], 'HOLD')
        self.assertFalse(result['receipt_acknowledged'])
        self.assertEqual(result['attempts'], 0)

    def test_technical_receipt_is_not_business_success(self):
        result = self.trace(['valid', 'persisted', 'permanent_rejection'])
        self.assertTrue(result['receipt_acknowledged'])
        self.assertFalse(result['business_success'])
        self.assertEqual(result['state'], 'REJECTED')

    def test_known_no_effect_can_use_retry_budget(self):
        result = self.trace(['valid', 'persisted', 'temporary_failure_no_effect', 'business_success'])
        self.assertEqual(result['attempts'], 2)
        self.assertEqual(result['declared_retry_wait_ms'], 1000)

    def test_unknown_effect_never_blindly_retries(self):
        for event in ('response_lost', 'temporary_failure_unknown_effect'):
            result = self.trace(['valid', 'persisted', event, 'inconclusive'])
            self.assertEqual(result['attempts'], 1)
            self.assertEqual(result['state'], 'HOLD')

    def test_lost_response_matching_record_completes_without_second_delivery(self):
        result = self.trace(['valid', 'persisted', 'response_lost', 'matching_record'])
        self.assertEqual(result['state'], 'COMPLETED')
        self.assertEqual(result['attempts'], 1)

    def test_conflict_does_not_resend(self):
        result = self.trace(['valid', 'persisted', 'response_lost', 'conflicting_record'])
        self.assertEqual(result['state'], 'HOLD')
        self.assertEqual(result['attempts'], 1)

    def test_confirmed_no_effect_allows_a_new_attempt(self):
        result = self.trace(['valid', 'persisted', 'response_lost', 'confirmed_no_effect', 'business_success'])
        self.assertEqual(result['attempts'], 2)
        self.assertEqual(result['state'], 'COMPLETED')

    def test_attempt_budget_exhaustion(self):
        result = self.trace(['valid', 'persisted'] + ['temporary_failure_no_effect'] * 3)
        self.assertEqual(result['state'], 'HOLD')
        self.assertEqual(result['attempts'], 3)

    def test_single_attempt_needs_no_retry_delay(self):
        self.behavior['declarations'].update(max_attempts=1, retry_delay_ms=None)
        result = self.trace(['valid', 'persisted', 'temporary_failure_no_effect'])
        self.assertEqual(result['state'], 'HOLD')

    def test_partial_trace_does_not_invent_final_outcome(self):
        result = self.trace(['valid', 'persisted', 'response_lost'])
        self.assertEqual(result['state'], 'RECONCILE')
        self.assertFalse(result['business_success'])

    def test_events_after_terminal_are_refused(self):
        self.assert_code('BEHAVIOR_TRACE_TERMINAL', self.trace, ['invalid', 'business_success'])

    def test_delivery_before_persistence_is_refused(self):
        self.assert_code('BEHAVIOR_TRACE_ORDER', self.trace, ['valid', 'business_success'])

    def test_unqualified_not_found_is_not_an_accepted_event(self):
        self.assert_code('CONTRACT_INVALID', self.trace, ['valid', 'persisted', 'response_lost', 'not_found'])

    def test_stale_trace_is_refused(self):
        trace = {'schema': 'behavior-trace/0.1', 'behavior_sha256': '0' * 64, 'events': []}
        self.assert_code('BEHAVIOR_TRACE_BASIS', simulate, self.behavior, trace)

    def test_unknown_configuration_is_not_executed(self):
        self.behavior['declarations']['max_attempts'] = None
        self.assert_code('BEHAVIOR_INCOMPLETE', self.trace, ['valid'])

    def test_inconsistent_deadline_blocks(self):
        self.behavior['declarations']['timeout_ms'] = 15000
        self.assertEqual(next(r for r in findings(self.behavior) if r['id'] == 'retry-budget')['status'], 'FAIL')
        self.assert_code('BEHAVIOR_INCOMPLETE', self.trace, ['valid'])

    def test_wrong_receipt_boundary_blocks(self):
        self.behavior['declarations']['receipt_boundary'] = 'after_business_success'
        self.assertEqual(next(r for r in findings(self.behavior) if r['id'] == 'receipt-boundary')['status'], 'FAIL')

    def test_unknown_deadline_is_not_runtime_compliance(self):
        self.behavior['end_to_end_deadline_ms'] = None
        row = next(r for r in findings(self.behavior) if r['id'] == 'retry-budget')
        self.assertEqual(row['status'], 'NOT_EVALUATED')
        self.assertEqual(row['method'], 'human')

    def test_synchronous_reconciliation_does_not_invent_a_delivered_response(self):
        self.behavior['pattern'] = 'request-response'
        self.behavior['declarations']['receipt_boundary'] = 'after_business_success'
        result = self.trace(['valid', 'response_lost', 'matching_record'])
        self.assertTrue(result['business_success'])
        self.assertFalse(result['receipt_acknowledged'])

    def test_graph_has_explicit_error_branches_and_bounded_retry(self):
        value = graph(self.behavior)
        self.assertTrue({'RECONCILE', 'REJECTED', 'RETRY_WAIT', 'HOLD'} <= set(value['nodes']))
        self.assertEqual(value['retry_limit'], 3)

    def test_trace_is_explicitly_synthetic_and_does_not_deploy(self):
        result = self.trace(['valid', 'persisted', 'business_success'])
        self.assertEqual(result['platform_execution'], 'NOT_RUN')
        self.assertFalse(result['deployment_authorized'])

    def test_behavior_is_bound_to_exact_brief_and_delivery_step(self):
        brief, _, _ = design_inputs(self.intake, self.answers['values'])
        changed = deepcopy(brief)
        changed['objective'] += ' amended'
        self.assert_code('BEHAVIOR_BASIS', check, self.behavior, changed)
        self.assertEqual(self.behavior['brief_sha256'], digest(brief))
        self.behavior['delivery_step'] = 'receive'
        self.assert_code('BEHAVIOR_REFERENCE', check, self.behavior, brief)

    def test_answers_are_bound_to_exact_intake(self):
        self.extra['intake_sha256'] = '0' * 64
        brief, _, _ = design_inputs(self.intake, self.answers['values'])
        self.assert_code('BEHAVIOR_BASIS', from_answers, brief, self.intake, self.extra, self.answers['values'])

    def test_guided_design_pins_behavior_and_exposes_review(self):
        result, path, doc, store = self.project()
        self.assertTrue(verify_document(path)['identical'])
        self.assertIsNotNone(doc['proposal']['behavior'])
        validation = store.get(store.get(doc['run'])['content']['validation'])['content']
        self.assertTrue(any(f['message'].startswith('behavior-semantics-review:') for f in validation['checks']))
        self.assertEqual(result['design']['mode'], 'Partial')
        self.assertIn('## Proposed behaviour', (path.parent / 'DESIGN.md').read_text(encoding='utf-8'))

    def test_guided_budget_conflict_blocks_ordinary_review(self):
        self.extra['values']['timeout_ms'] = 15000
        result, _, doc, store = self.project()
        self.assertEqual(result['design']['mode'], 'Blocked')
        original = store.get(doc['run'])['content']
        repeated = run(store, doc['dossier'], store.get(original['validation'])['content']['rulesets'])
        self.assertEqual(store.get(store.get(repeated)['content']['validation'])['content']['mode'], 'Blocked')

    def test_missing_behavior_fields_cannot_be_accepted_as_simple_human_review(self):
        self.extra['values']['correlation_key'] = None
        _, _, doc, store = self.project()
        validation = store.get(store.get(doc['run'])['content']['validation'])['content']
        resolutions = {f['rule_id']: 'SYNTHETIC TEST ONLY: reviewed' for f in validation['checks'] if f['method'] == 'human'}
        self.assert_code('APPROVAL_BLOCKED', record_decision, store, 'must-not-approve', doc['run'], 'approve',
                         'SYNTHETIC TEST ONLY', resolutions=resolutions)

    def test_revision_changes_review_basis_and_preserves_old_document(self):
        _, path, doc, _ = self.project()
        original = path.read_bytes()
        behavior = deepcopy(doc['proposal']['behavior'])
        behavior['declarations']['timeout_ms'] = 4000
        result = revise(path, behavior=behavior)
        self.assertEqual(path.read_bytes(), original)
        new = read_json(result['document'])
        self.assertNotEqual(new['proposal']['decision_basis_sha256'], doc['proposal']['decision_basis_sha256'])
        self.assertEqual(new['proposal']['intent'], doc['proposal']['intent'])
        self.assertTrue(verify_document(result['document'])['identical'])

    def test_generated_behavior_keeps_unknowns_null(self):
        result, _ = guide(self.root / 'unknowns', intake=self.intake, answers=self.answers, classification='synthetic')
        behavior = read_json(self.root / 'unknowns/behavior.json')
        self.assertTrue(all(v is None for v in behavior['declarations'].values()))
        self.assertEqual(result['design']['mode'], 'Partial')

    def test_trace_transition_chain_is_continuous(self):
        result = self.trace(['valid', 'persisted', 'temporary_failure_no_effect', 'business_success'])
        rows = result['transitions']
        self.assertTrue(all(a['to'] == b['from'] for a, b in zip(rows, rows[1:])))

    def test_numeric_booleans_and_unsupported_fields_are_refused(self):
        self.behavior['declarations']['max_attempts'] = True
        self.assert_code('CONTRACT_INVALID', check, self.behavior)
        self.behavior['declarations']['max_attempts'] = 3
        self.behavior['declarations']['execute_url'] = 'not-an-execution-interface'
        self.assert_code('CONTRACT_INVALID', check, self.behavior)

    def test_target_change_preserves_behavior_and_business_intent(self):
        _, path, doc, _ = self.project()
        result = revise(path, profile=read_json(ROOT / 'examples/design/boomi.json'))
        new = read_json(result['document'])
        self.assertEqual(new['proposal']['behavior'], doc['proposal']['behavior'])
        self.assertEqual(new['proposal']['intent'], doc['proposal']['intent'])
        self.assertNotEqual(new['proposal']['decision_basis_sha256'], doc['proposal']['decision_basis_sha256'])

    def test_trace_cli_and_refusal_to_overwrite(self):
        import io, contextlib
        from iaf.cli import main
        path = self.root / 'trace.json'
        output = self.root / 'result.json'
        atomic_json(path, {'schema': 'behavior-trace/0.1', 'behavior_sha256': digest(self.behavior),
                           'events': ['valid', 'persisted', 'business_success']})
        args = ['behavior-trace', '--behavior', str(ROOT / 'examples/behavior/behavior.json'),
                '--events', str(path), '--output', str(output)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 0)
            self.assertEqual(main(args), 4)
        self.assertEqual(read_json(output)['state'], 'COMPLETED')

    def test_guided_pending_count_includes_behavior_unknowns(self):
        result, _ = guide(self.root / 'questions', intake=self.intake, answers=self.answers, classification='synthetic')
        self.assertGreater(result['pending_behavior_questions'], 0)
        self.assertEqual(result['total_pending_questions'], result['pending_questions'] + result['pending_behavior_questions'])
        self.assertIn('correlation_key', (self.root / 'questions/GUIDE.md').read_text(encoding='utf-8'))

    def test_trace_resource_limit(self):
        self.assert_code('BEHAVIOR_TRACE_LIMIT', self.trace, ['valid'] * 1001)


if __name__ == '__main__':
    unittest.main()
