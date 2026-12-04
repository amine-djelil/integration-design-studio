"""Scenario reasoning is a bounded, deterministic analysis of authored assertions.

It is intentionally not a proof of fitness or a platform execution test.
"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.decision_evaluation import evaluate as evaluate_decision
from iaf.decision_stress import _direction, check, evaluate, render
from iaf.model import FrameworkError, digest

ROOT = Path(__file__).resolve().parents[1]


def bundle(domain='api', mandatory=None, scenarios=1):
    """A synthetic decision, reviewer statements and scenario, with no production data."""
    criteria = ['integrity', 'latency', 'cost']
    if mandatory is None:
        mandatory = {'integrity'}
    values = {
        'api': [('favorable', 'unfavorable', 'favorable'), ('unfavorable', 'favorable', 'unfavorable')],
        'event': [('favorable', 'unfavorable', 'favorable'), ('unfavorable', 'favorable', 'unfavorable')],
        'file': [('uncertain', 'unfavorable', 'favorable'), ('unfavorable', 'favorable', 'unfavorable')],
        'agent': [('uncertain', 'favorable', 'unfavorable'), ('unfavorable', 'unfavorable', 'favorable')],
    }[domain]
    option_ids = ['baseline', 'alternative']
    decision = {
        'classification': 'synthetic',
        'options': {
            'criteria': [{'id': x} for x in criteria],
            'alternatives': [
                {'id': oid, 'assessments': [
                    {'criterion_id': cid, 'assessment': state}
                    for cid, state in zip(criteria, vals)]}
                for oid, vals in zip(option_ids, values)],
        },
        'criterion_links': [{'criterion_id': c, 'importance': 'mandatory' if c in mandatory else 'tradeoff',
                             'owner': 'synthetic-owner', 'question': 'Verify ' + c,
                             'requirement_ids': ['req-' + c], 'control_ids': ['ctl-' + c]}
                            for c in criteria],
    }
    reviewed = {
        'classification': 'synthetic', 'request_sha256': digest(decision),
        'source': {'sha256': '0'*64}, 'candidate': 'baseline',
        'matrix': [{'option_id': oid, 'criterion_id': c,
                    'evidence_status': 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED'}
                   for oid in option_ids for c in criteria],
    }
    input_scenarios = []
    for i in range(scenarios):
        input_scenarios.append({
            'id': f'case-{i}', 'title': f'{domain} hypothetical case {i}',
            'trigger': 'Change the stated assumptions', 'owner': 'reviewer',
            'hypotheses': ['An explicitly authored sensitivity scenario'],
            'affected_criterion_ids': criteria,
            'effects': [
                {'option_id': oid, 'criterion_id': cid, 'assessment': state,
                 'rationale': 'A scenario assumption, not a verified observation'}
                for oid, vals in zip(option_ids, values)
                for cid, state in zip(criteria, vals)],
        })
    stress = {'schema': 'architecture-stress-cases/0.1', 'id': domain+'-stress',
              'classification': 'synthetic', 'decision_request_sha256': digest(decision),
              'scenarios': input_scenarios}
    return decision, reviewed, stress


class ScenarioDecisionTests(unittest.TestCase):
    def reject(self, code, stress, decision, reviewed):
        with self.assertRaises(FrameworkError) as error:
            evaluate(stress, decision, reviewed)
        self.assertEqual(error.exception.code, code)

    def test_four_domains_no_implicit_approval(self):
        for domain in ('api', 'event', 'file', 'agent'):
            with self.subTest(domain=domain):
                d, r, s = bundle(domain)
                out = evaluate(s, d, r)
                self.assertEqual(out['status'], 'HUMAN_SCENARIO_REVIEW_REQUIRED')
                self.assertEqual(out['assurance'], 'DECLARED_HYPOTHESES_ONLY')
                self.assertEqual(out['human_approval'], 'NOT_RECORDED')
                self.assertFalse(out['automated_ranking'])
                self.assertFalse(out['contextual_rules_recomputed'])
                self.assertFalse(out['scenario_dependencies_evaluated'])
                self.assertEqual(out['scenario_count'], 1)
                self.assertEqual(out['affected_option_slices'], 2)
                self.assertEqual([x['option_id'] for x in out['option_exposure']], ['baseline', 'alternative'])

    def test_explicit_two_way_tradeoff_only_for_tradeable_criteria(self):
        d, r, s = bundle()
        out = evaluate(s, d, r)
        tradeoffs = out['scenarios'][0]['declared_tradeoffs']
        self.assertEqual(len(tradeoffs), 1)
        self.assertEqual(tradeoffs[0]['criteria_declared_favoring_first'], ['cost'])
        self.assertEqual(tradeoffs[0]['criteria_declared_favoring_second'], ['latency'])
        self.assertFalse(tradeoffs[0]['evidence_verified'])
        self.assertTrue(tradeoffs[0]['arbitration_required'])

    def test_mandatory_conflicts_never_offset_by_cost_or_latency(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'][0]['assessment'] = 'unfavorable'
        out = evaluate(s, d, r)
        state = out['scenarios'][0]['options'][0]
        self.assertEqual(state['state'], 'POTENTIAL_MANDATORY_CONFLICT')
        self.assertEqual(state['scenario_introduced_mandatory_conflicts'], ['integrity'])
        self.assertEqual(state['preexisting_mandatory_conflicts'], [])
        self.assertEqual(out['scenarios'][0]['declared_tradeoffs'][0]['criteria_declared_favoring_first'], ['cost'])

    def test_preexisting_conflict_is_not_attributed_to_scenario(self):
        d, r, s = bundle()
        d['options']['alternatives'][0]['assessments'][0]['assessment'] = 'unfavorable'
        r['request_sha256'] = s['decision_request_sha256'] = digest(d)
        s['scenarios'][0]['effects'][0]['assessment'] = 'unfavorable'
        result = evaluate(s, d, r)['scenarios'][0]['options'][0]
        self.assertEqual(result['preexisting_mandatory_conflicts'], ['integrity'])
        self.assertEqual(result['scenario_introduced_mandatory_conflicts'], [])

    def test_uncertain_is_not_a_favorable_unfavorable_midpoint(self):
        self.assertEqual(_direction('uncertain', 'unfavorable'), 'HYPOTHETICAL_UNCERTAINTY_RESOLUTION')
        self.assertEqual(_direction('favorable', 'uncertain'), 'SHIFT_TO_UNCERTAIN')
        self.assertEqual(_direction('favorable', 'unfavorable'), 'DECLARED_REVERSAL_TO_UNFAVORABLE')
        self.assertEqual(_direction('uncertain', 'uncertain'), 'UNCHANGED_DECLARATION')
        d, r, s = bundle()
        s['scenarios'][0]['effects'][1]['assessment'] = 'uncertain'
        s['scenarios'][0]['effects'][4]['assessment'] = 'uncertain'
        result = evaluate(s, d, r)
        self.assertEqual(result['scenarios'][0]['declared_tradeoffs'], [])

    def test_unaffected_criteria_are_reported_as_unreassessed(self):
        d, r, s = bundle()
        case = s['scenarios'][0]
        case['affected_criterion_ids'] = ['integrity']
        case['effects'] = [x for x in case['effects'] if x['criterion_id'] == 'integrity']
        out = evaluate(s, d, r)
        for option in out['scenarios'][0]['options']:
            self.assertEqual(option['unreassessed_criterion_ids'], ['latency', 'cost'])
            self.assertEqual(len(option['affected_assessments']), 1)

    def test_tasks_trace_back_to_requirements_controls_and_owner(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'][0]['assessment'] = 'unfavorable'
        out = evaluate(s, d, r)
        target = next(task for task in out['review_tasks']
                      if task['option_id'] == 'baseline' and task['criterion_id'] == 'integrity')
        self.assertEqual(target['kind'], 'POTENTIAL_MANDATORY_CONFLICT')
        self.assertEqual(target['owner'], 'synthetic-owner')
        self.assertEqual(target['requirement_ids'], ['req-integrity'])
        self.assertEqual(target['control_ids'], ['ctl-integrity'])
        self.assertEqual(target['source_interpretation'], 'NOT_REVERIFIED_FOR_SCENARIO')
        self.assertIn('Traceable review requests', render(out))

    def test_original_documentary_evidence_is_never_rechecked(self):
        d, r, s = bundle()
        r['matrix'][0]['evidence_status'] = 'SOURCE_UNVERIFIED'
        out = evaluate(s, d, r)
        self.assertIn('integrity', out['scenarios'][0]['options'][0]['documentary_gaps'])
        self.assertEqual(out['evidence_reinterpretation'], 'NOT_PERFORMED')
        self.assertTrue(all(not p['evidence_rechecked'] for v in out['scenarios'][0]['options']
                            for p in v['affected_assessments']))

    def test_exposure_is_descriptive_not_an_ordinal_score(self):
        d, r, s = bundle(scenarios=3)
        out = evaluate(s, d, r)
        self.assertEqual(out['exposure_semantics'], 'DESCRIPTIVE_SCENARIO_IDS_NOT_SCORES')
        self.assertEqual(len(out['option_exposure']), 2)
        self.assertFalse(any('score' in x for x in out['option_exposure']))
        self.assertEqual(out['scenario_count'], 3)
        self.assertEqual(out['affected_option_slices'], 6)

    def test_replay_is_deterministic(self):
        d, r, s = bundle()
        self.assertEqual(evaluate(s, d, r), evaluate(copy.deepcopy(s), copy.deepcopy(d), copy.deepcopy(r)))
        self.assertEqual(render(evaluate(s, d, r)), render(evaluate(s, d, r)))
        self.assertIn('Opposed tradeoffs', render(evaluate(s, d, r)))

    def test_stale_decision_is_rejected(self):
        d, r, s = bundle()
        d['options']['alternatives'][0]['assessments'][0]['assessment'] = 'unfavorable'
        self.reject('STRESS_STALE_DECISION', s, d, r)

    def test_stale_review_is_rejected(self):
        d, r, s = bundle()
        r['request_sha256'] = '0'*64
        self.reject('STRESS_STALE_DECISION', s, d, r)

    def test_wrong_classification_rejected(self):
        d, r, s = bundle()
        s['classification'] = 'restricted'
        self.reject('STRESS_CLASSIFICATION', s, d, r)

    def test_duplicate_scenario_id_rejected(self):
        d, r, s = bundle()
        s['scenarios'].append(copy.deepcopy(s['scenarios'][0]))
        self.reject('STRESS_DUPLICATE', s, d, r)

    def test_duplicate_criterion_rejected(self):
        d, r, s = bundle()
        s['scenarios'][0]['affected_criterion_ids'].append('cost')
        self.reject('STRESS_DUPLICATE', s, d, r)

    def test_unknown_criterion_rejected(self):
        d, r, s = bundle()
        s['scenarios'][0]['affected_criterion_ids'].append('ghost')
        self.reject('STRESS_REFERENCE', s, d, r)

    def test_missing_option_cell_rejected(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'].pop()
        self.reject('STRESS_INCOMPLETE', s, d, r)

    def test_extra_nonaffected_cell_rejected(self):
        d, r, s = bundle()
        case = s['scenarios'][0]
        case['affected_criterion_ids'] = ['integrity', 'latency']
        self.reject('STRESS_INCOMPLETE', s, d, r)

    def test_duplicate_option_criterion_pair_rejected(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'].append(copy.deepcopy(s['scenarios'][0]['effects'][0]))
        self.reject('STRESS_DUPLICATE', s, d, r)

    def test_extra_unknown_option_cell_rejected(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'][0]['option_id'] = 'ghost'
        self.reject('STRESS_INCOMPLETE', s, d, r)

    def test_duplicate_criterion_link_rejected(self):
        d, r, s = bundle()
        d['criterion_links'].append(copy.deepcopy(d['criterion_links'][0]))
        r['request_sha256'] = s['decision_request_sha256'] = digest(d)
        self.reject('STRESS_CRITERIA', s, d, r)

    def test_too_many_scenarios_rejected(self):
        d, r, s = bundle(scenarios=21)
        self.reject('STRESS_LIMIT', s, d, r)

    def test_invalid_schema_version_rejected(self):
        d, r, s = bundle()
        s['schema'] = 'architecture-stress-cases/9.9'
        self.reject('CONTRACT_INVALID', s, d, r)

    def test_unknown_request_fields_rejected(self):
        d, r, s = bundle()
        s['approved'] = True
        self.reject('CONTRACT_INVALID', s, d, r)

    def test_blank_rationale_rejected(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'][0]['rationale'] = '  '
        self.reject('CONTRACT_INVALID', s, d, r)

    def test_report_escapes_untrusted_presentation_content(self):
        d, r, s = bundle()
        s['scenarios'][0]['title'] = '<img src=x onerror=alert(1)> | `test`'
        out = render(evaluate(s, d, r))
        self.assertNotIn('<img', out)
        self.assertIn('&lt;img', out)
        self.assertIn('\\|', out)

    def test_missing_scenario_matrix_is_invalid_even_if_candidate_is_fully_covered(self):
        d, r, s = bundle()
        s['scenarios'][0]['effects'] = [x for x in s['scenarios'][0]['effects'] if x['option_id'] == 'baseline']
        self.reject('STRESS_INCOMPLETE', s, d, r)

    def test_inputs_unchanged_by_evaluation(self):
        d, r, s = bundle()
        frozen = copy.deepcopy((d, r, s))
        evaluate(s, d, r)
        self.assertEqual((d, r, s), frozen)


class IntegratedCommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = ROOT/'examples/evidence/synthetic-orders.pptx'
        self.assessment = ROOT/'examples/evidence/synthetic-assessment.json'
        self.decision = ROOT/'examples/decision/synthetic-order-decision.json'
        self.stress = ROOT/'examples/stress/synthetic-order-stress.json'

    def test_cli_writes_separate_report_and_preserves_decision_status(self):
        out = self.root/'result'
        args = ['--source', str(self.source), '--assessment', str(self.assessment),
                '--file', str(self.decision), '--stress', str(self.stress), '--output', str(out)]
        cmd = subprocess.run([sys.executable, '-m', 'iaf', 'evaluate-decision', *args],
                             cwd=ROOT, text=True, capture_output=True, timeout=30, encoding='utf-8')
        self.assertEqual(cmd.returncode, 0, cmd.stdout + cmd.stderr)
        value = json.loads((out/'result.json').read_text(encoding='utf-8'))
        self.assertEqual(value['status'], 'REVISION_REQUIRED')
        self.assertEqual(value['stress_analysis']['scenario_count'], 3)
        self.assertTrue((out/'STRESS-REVIEW.md').is_file())
        self.assertIn('Robustness test', (out/'DECISION-REVIEW.md').read_text(encoding='utf-8'))
        self.assertIn('PROPOSED', (out/'ADR-DRAFT.md').read_text(encoding='utf-8'))

    def test_cli_rejects_outdated_stress_without_writing_partial_files(self):
        request = json.loads(self.stress.read_text(encoding='utf-8'))
        request['decision_request_sha256'] = 'f'*64
        tmp_stress = self.root/'wrong.json'
        tmp_stress.write_text(json.dumps(request), encoding='utf-8', newline='\n')
        output = self.root/'no-result'
        cmd = subprocess.run([sys.executable, '-m', 'iaf', 'evaluate-decision',
                              '--source', str(self.source), '--assessment', str(self.assessment),
                              '--file', str(self.decision), '--stress', str(tmp_stress),
                              '--output', str(output)], cwd=ROOT, text=True, capture_output=True, timeout=30, encoding='utf-8')
        self.assertNotEqual(cmd.returncode, 0)
        self.assertFalse(output.exists())

    def test_integrated_function_preserves_evidence_status(self):
        decision = json.loads(self.decision.read_text(encoding='utf-8'))
        assessment = json.loads(self.assessment.read_text(encoding='utf-8'))
        stress = json.loads(self.stress.read_text(encoding='utf-8'))
        report = evaluate_decision(decision, self.source, assessment, stress=stress)
        self.assertEqual(report['human_approval'], 'NOT_RECORDED')
        self.assertFalse(report['automated_ranking'])
        self.assertEqual(report['stress_analysis']['decision_request_sha256'], report['request_sha256'])
        self.assertEqual(report['stress_analysis']['source_document_sha256'], report['source']['sha256'])

    def test_older_run_without_stress_remains_compatible(self):
        decision = json.loads(self.decision.read_text(encoding='utf-8'))
        assessment = json.loads(self.assessment.read_text(encoding='utf-8'))
        result = evaluate_decision(decision, self.source, assessment)
        self.assertNotIn('stress_analysis', result)


if __name__ == '__main__':
    unittest.main()
