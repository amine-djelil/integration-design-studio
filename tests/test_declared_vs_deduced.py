"""Chantier 4 — declared vs deduced, discriminating verdict, governance against the document, conditional opinion."""
import copy
import unittest
from pathlib import Path

from iaf.decision_evaluation import evaluate
from iaf.model import FrameworkError, digest, read_json
from iaf.organization_governance import _compatible, check_pack

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / 'iaf/fixtures/architecture_benchmark'
PACK = read_json(BENCH / 'organization-pack.json')


def case(name):
    base = BENCH / 'cases' / name
    return base / 'source.pptx', read_json(base / 'assessment.json'), read_json(base / 'decision.json'), read_json(base / 'organization-context.json')


def with_org(decision, context, pack=PACK):
    context = copy.deepcopy(context)
    context['decision_sha256'] = digest(decision)
    return dict(organization_pack=pack, organization_context=context, organization_source_root=BENCH)


class DeclaredVsDeducedTests(unittest.TestCase):
    def test_declared_conflict_is_separated_from_engine_findings(self):
        source, assessment, decision, context = case('sap-synchronous-order')
        result = evaluate(decision, source, assessment, **with_org(decision, context))
        rows = {(r['option_id'], r['criterion_id']): r for r in result['matrix']}
        self.assertEqual(rows[('risky', 'ack')]['declared_rating'], 'unfavorable')
        self.assertEqual(rows[('risky', 'ack')]['engine_finding'], 'NONE')
        self.assertEqual(rows[('risky', 'identity')]['engine_finding'], 'DIVERGENT_DECLARATIONS')
        self.assertEqual([d['criterion_id'] for d in result['declared_conflicts']], ['ack'])
        kinds = {f['kind'] for f in result['findings']}
        self.assertIn('DIVERGENT_DECLARATIONS', kinds)
        self.assertIn('DECLARED_POLICY_VIOLATION', kinds)
        self.assertEqual(result['verdict'], 'MANDATORY_CONFLICT')
        self.assertEqual(result['verdict_basis'], 'declared_and_deduced')
        self.assertTrue(all(p['kind'] != 'DECLARED_UNCERTAINTY' or p['option_id'] for p in result['open_points']))
        # uncertain ratings are open points, no longer mixed with deduced findings
        self.assertFalse(any(f['kind'] == 'DECLARED_UNCERTAINTY' for f in result['findings']))
        self.assertTrue(any(p['kind'] == 'DECLARED_UNCERTAINTY' for p in result['open_points']))

    def test_flipping_the_declared_rating_no_longer_hides_the_engine_findings(self):
        source, assessment, decision, context = case('sap-synchronous-order')
        flipped = copy.deepcopy(decision)
        for option in flipped['options']['alternatives']:
            if option['id'] == 'risky':
                for row in option['assessments']:
                    if row['criterion_id'] == 'ack':
                        row['assessment'] = 'favorable'
        result = evaluate(flipped, source, assessment, **with_org(flipped, context))
        self.assertEqual(result['declared_conflicts'], [])
        self.assertEqual(result['verdict'], 'MANDATORY_CONFLICT')
        self.assertEqual(result['verdict_basis'], 'deduced_only')
        opinion = {o['option_id']: o for o in result['conditional_opinion']}
        self.assertEqual(opinion['risky']['state'], 'BLOCKED_UNTIL_RESOLVED')
        self.assertTrue(any('DECLARED_POLICY_VIOLATION' in b for b in opinion['risky']['blocked_by']))

    def test_verdict_is_open_points_only_when_nothing_blocks(self):
        source, assessment, decision, _ = case('sap-synchronous-order')
        clean = copy.deepcopy(decision)
        # remove the divergent identity claims and the unfavorable rating: only uncertainties remain
        assessment = copy.deepcopy(assessment)
        assessment['claims'] = [c for c in assessment['claims'] if c['id'] != 'identity-b']
        clean['assessment_sha256'] = digest(assessment)
        for option in clean['options']['alternatives']:
            for row in option['assessments']:
                if row['assessment'] == 'unfavorable':
                    row['assessment'] = 'uncertain'
        for binding in clean['evidence_bindings']:
            binding['claim_ids'] = [c for c in binding['claim_ids'] if c != 'identity-b']
        result = evaluate(clean, source, assessment)
        self.assertEqual(result['verdict'], 'OPEN_POINTS_ONLY')
        self.assertEqual(result['findings'], [])
        self.assertTrue(result['open_points'])
        states = {o['state'] for o in result['conditional_opinion']}
        self.assertEqual(states, {'ACCEPTABLE_IF'})
        # status keeps its historical meaning
        self.assertEqual(result['status'], 'REVISION_REQUIRED')

    def test_render_shows_two_columns_and_opinions(self):
        from iaf.decision_evaluation import render
        source, assessment, decision, _ = case('event-fanout')
        text = render(evaluate(decision, source, assessment))
        self.assertIn('Declared (author) | Deduced (engine)', text)
        self.assertIn('Conditional opinion per option', text)
        self.assertIn('Open points', text)


class GovernanceAgainstDocumentTests(unittest.TestCase):
    def test_numeric_obligations_in_conflict_are_detected(self):
        self.assertIs(_compatible({'facet': 'design.x', 'operator': 'lte', 'value': 200}, {'facet': 'design.x', 'operator': 'gte', 'value': 500}), False)
        self.assertIs(_compatible({'facet': 'design.x', 'operator': 'lte', 'value': 500}, {'facet': 'design.x', 'operator': 'gte', 'value': 200}), True)
        self.assertIsNone(_compatible({'facet': 'design.x', 'operator': 'lte', 'value': 500}, {'facet': 'design.x', 'operator': 'in', 'value': ['a']}))
        source, assessment, decision, context = case('transco-governance')
        pack = copy.deepcopy(PACK)
        src = pack['sources'][0]['id']
        for pid, op, val in (('P-LAT-A', 'lte', 200), ('P-LAT-B', 'gte', 500)):
            pack['policies'].append({'id': pid, 'version': '1', 'title': pid, 'kind': 'standard', 'lifecycle': 'declared_approved',
                                     'severity': 'mandatory', 'owner': 'x', 'source_ids': [src], 'effective_from': '2026-01-01',
                                     'applies_when': [{'facet': 'context.transco', 'operator': 'eq', 'value': True}],
                                     'expectation': {'facet': 'design.lookup_latency', 'operator': op, 'value': val}, 'rationale': 't',
                                     'approval': {'record_id': 'r1', 'authority': 'board', 'approved_on': '2026-01-01', 'source_id': src}})
        context = copy.deepcopy(context)
        for option in context['options']:
            option['facts'].append({'facet': 'design.lookup_latency', 'value': 300, 'basis': 'design_declaration', 'author': 'x', 'claim_ids': []})
        result = evaluate(decision, source, assessment, **with_org(decision, context, pack))
        conflicts = result['organization_governance']['conflicting_obligations']
        self.assertTrue(any(set(c['policy_ids']) == {'P-LAT-A', 'P-LAT-B'} for c in conflicts))
        self.assertIn('POLICY_CONFLICT', {f['kind'] for f in result['findings']})

    def test_document_contradicts_declared_alignment_of_the_candidate(self):
        source, assessment, decision, context = case('edi-cross-boundary')
        # The author declares the candidate 'risky' stores secrets in a vault, but the document says shared_document.
        context = copy.deepcopy(context)
        for option in context['options']:
            if option['option_id'] == 'risky':
                for fact in option['facts']:
                    if fact['facet'] == 'design.secret_store':
                        fact['value'] = 'vault'
        result = evaluate(decision, source, assessment, **with_org(decision, context))
        rows = {(r['option_id'], r['policy_id']): r for r in result['organization_governance']['matrix']}
        risky = rows[('risky', 'P-SECRETS')]
        self.assertEqual(risky['finding'], 'DECLARED_ALIGNMENT_NOT_APPROVAL')
        self.assertEqual(risky['document_support'], 'DOCUMENT_CONTRADICTS')
        self.assertEqual(risky['document_claim_ids_for_facet'], ['secret'])
        self.assertIn('DOCUMENT_CONTRADICTS_POLICY', {f['kind'] for f in result['findings']})
        # The non-documented alternative is not compared to the document.
        self.assertEqual(rows[('guarded', 'P-SECRETS')]['document_support'], 'OPTION_NOT_DOCUMENTED')
        self.assertEqual(result['verdict'], 'MANDATORY_CONFLICT')

    def test_false_alignment_declaration_is_caught_by_the_document(self):
        source, assessment, decision, context = case('event-fanout')
        swapped = copy.deepcopy(context)
        for option in swapped['options']:
            if option['option_id'] == 'risky':
                for fact in option['facts']:
                    fact['value'] = 'independent_subscribers'
        result = evaluate(decision, source, assessment, **with_org(decision, swapped))
        row = next(r for r in result['organization_governance']['matrix'] if r['option_id'] == 'risky' and r['policy_id'] == 'P-FANOUT')
        self.assertEqual(row['finding'], 'DECLARED_ALIGNMENT_NOT_APPROVAL')
        # the document says three_independent_subscribers on consumer-count (alias of consumer_topology): contradiction surfaced
        self.assertTrue(row['document_support'].startswith('DOCUMENT_CONTRADICTS'))
        self.assertIn('DOCUMENT_CONTRADICTS_POLICY', {f['kind'] for f in result['findings']})

    def test_declaration_without_source_is_an_open_point(self):
        source, assessment, decision, context = case('agentic-erp-write')
        # The document never states write authorization; the candidate 'risky' declares a human gate.
        swapped = copy.deepcopy(context)
        for option in swapped['options']:
            if option['option_id'] == 'risky':
                for fact in option['facts']:
                    fact['value'] = 'human_gate'
        result = evaluate(decision, source, assessment, **with_org(decision, swapped))
        row = next(r for r in result['organization_governance']['matrix'] if r['option_id'] == 'risky' and r['policy_id'] == 'P-AGENT')
        self.assertEqual(row['finding'], 'DECLARED_ALIGNMENT_NOT_APPROVAL')
        self.assertEqual(row['document_support'], 'NO_DOCUMENT_FACT')
        self.assertTrue(row['declaration_without_source'])
        self.assertIn('DESIGN_DECLARATION_WITHOUT_SOURCE', {p['kind'] for p in result['open_points']})

    def test_composite_expectation_all_any_not(self):
        source, assessment, decision, context = case('agentic-erp-write')
        pack = copy.deepcopy(PACK)
        src = pack['sources'][0]['id']
        pack['policies'].append({'id': 'P-COMPOSITE', 'version': '1', 'title': 'gate and audit', 'kind': 'policy', 'lifecycle': 'declared_approved',
                                 'severity': 'mandatory', 'owner': 'x', 'source_ids': [src], 'effective_from': '2026-01-01',
                                 'applies_when': [{'facet': 'context.agent_write', 'operator': 'eq', 'value': True}],
                                 'expectation': {'all': [{'facet': 'design.agent_write_approval', 'operator': 'eq', 'value': 'human_gate'}],
                                                 'not': [{'facet': 'design.audit_events', 'operator': 'eq', 'value': 'none'}]},
                                 'rationale': 't', 'approval': {'record_id': 'r1', 'authority': 'board', 'approved_on': '2026-01-01', 'source_id': src}})
        check_pack(pack)
        context = copy.deepcopy(context)
        for option in context['options']:
            option['facts'].append({'facet': 'design.audit_events', 'value': 'none' if option['option_id'] == 'guarded' else 'tool_call_tracing',
                                    'basis': 'design_declaration', 'author': 'x', 'claim_ids': []})
        result = evaluate(decision, source, assessment, **with_org(decision, context, pack))
        rows = {(r['option_id'], r['policy_id']): r for r in result['organization_governance']['matrix']}
        self.assertEqual(rows[('guarded', 'P-COMPOSITE')]['finding'], 'POTENTIAL_VIOLATION_REVIEW_REQUIRED')  # audit none
        self.assertEqual(rows[('risky', 'P-COMPOSITE')]['finding'], 'POTENTIAL_VIOLATION_REVIEW_REQUIRED')  # approval none
        self.assertEqual(rows[('risky', 'P-COMPOSITE')]['check_operator'], 'composite')
        bad = copy.deepcopy(pack)
        bad['policies'][-1]['expectation'] = {'all': []}
        with self.assertRaises(FrameworkError):
            check_pack(bad)


class SymmetricSemanticTests(unittest.TestCase):
    def test_unfavorable_vs_declared_alignment_is_signalled(self):
        from iaf.semantic_challenges import analyze
        source, assessment, decision, context = case('event-fanout')
        swapped = copy.deepcopy(context)
        for option in swapped['options']:
            if option['option_id'] == 'risky':
                for fact in option['facts']:
                    fact['value'] = 'independent_subscribers'
        result = evaluate(decision, source, assessment, **with_org(decision, swapped))
        bridge = {'schema': 'architecture-semantic-bridge/0.1', 'id': 'b', 'classification': 'synthetic',
                  'decision_sha256': digest(decision), 'organization_pack_sha256': result['organization_governance']['pack_sha256'],
                  'mappings': [{'policy_id': 'P-FANOUT', 'criterion_ids': ['distribution'], 'owner': 'x', 'rationale': 'r'}],
                  'review_status': 'HUMAN_MAPPING_NOT_AUTHENTICATED'}
        checks = analyze(bridge, decision, result)
        self.assertTrue(any(s['signal'] == 'UNFAVORABLE_VS_DECLARED_ALIGNMENT' and s['option_id'] == 'risky' for s in checks['signals']))


if __name__ == '__main__':
    unittest.main()
