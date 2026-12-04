"""Evidence-to-architecture safeguards: no spurious approval or unsupported ranking."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from iaf.architecture_assessment import analyze
from iaf.decision_evaluation import evaluate, render, run, validate_request
from iaf.model import FrameworkError, digest

ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT/'examples/evidence/synthetic-orders.pptx'
ASSESSMENT = ROOT/'examples/evidence/synthetic-assessment.json'
DECISION = ROOT/'examples/decision/synthetic-order-decision.json'


class EvidenceDecisionTests(unittest.TestCase):
    def setUp(self):
        self.assessment_input = json.loads(ASSESSMENT.read_text(encoding='utf-8'))
        self.request = json.loads(DECISION.read_text(encoding='utf-8'))
        self.assessment = analyze(self.assessment_input, PPTX)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def error(self, code, func, *args):
        with self.assertRaises(FrameworkError) as captured:
            func(*args)
        self.assertEqual(captured.exception.code, code)

    def test_synthetic_risks_and_matrix_are_not_approvals(self):
        result = evaluate(self.request, PPTX, self.assessment_input)
        self.assertEqual(result['status'], 'REVISION_REQUIRED')
        self.assertEqual(result['candidate'], 'sync')
        self.assertEqual(result['human_approval'], 'NOT_RECORDED')
        self.assertEqual(result['architectural_validity'], 'NOT_DECIDED')
        self.assertFalse(result['automated_ranking'])
        self.assertEqual(len(result['matrix']), 6)
        self.assertEqual(len(result['differentiators']), 1)
        self.assertEqual(result['unmapped_requirements'], [])
        self.assertEqual(result['unmapped_controls'], [])
        cells = {(x['option_id'],x['criterion_id']):x for x in result['matrix']}
        self.assertEqual(cells['sync','acceptance']['evidence_status'], 'EVIDENCE_GAP')
        self.assertEqual(cells['sync','idempotency']['evidence_status'], 'DIVERGENT_DECLARATIONS')
        self.assertEqual(cells['sync','service']['evidence_status'], 'DECLARATIONS_SOURCED_INTERPRETATION_REQUIRED')
        self.assertEqual(cells['durable','service']['declared_assessment'], 'uncertain')
        self.assertTrue(all(x['semantic_validity'] == 'NOT_VERIFIED' for x in result['matrix']))

    def test_repeatable_results_and_readable_report(self):
        a = evaluate(self.request, PPTX, self.assessment_input)
        b = evaluate(copy.deepcopy(self.request), PPTX, copy.deepcopy(self.assessment_input))
        self.assertEqual(a, b)
        self.assertEqual(render(a), render(b))
        self.assertIn('All declared requirements',render(a))
        self.assertIn('EIP pattern documentation', render(a))
        self.assertIn('source', render(a).lower())
        self.assertIn('Architecture',render(a).title())

    def test_pin_prevents_changed_assessment(self):
        self.request['assessment_sha256'] = '0'*64
        self.error('DECISION_STALE_SOURCE',validate_request,self.request,self.assessment)

    def test_source_pptx_hash_mismatch(self):
        self.assessment_input['source_sha256'] = '0'*64
        self.error('ASSESSMENT_SOURCE_HASH',evaluate,self.request,PPTX,self.assessment_input)

    def test_requirement_change_invalidates_options(self):
        self.request['brief']['requirements'][0]['acceptance'] = 'changed criterion'
        self.error('DESIGN_BASIS',validate_request,self.request,self.assessment)

    def test_alternative_assessment_requires_full_criteria(self):
        self.request['options']['alternatives'][0]['assessments'].pop()
        self.error('DESIGN_COMPARISON',validate_request,self.request,self.assessment)

    def test_unknown_and_duplicate_criterion_links(self):
        self.request['criterion_links'][0]['criterion_id']='unknown'
        self.error('DECISION_CRITERIA',validate_request,self.request,self.assessment)
        self.request['criterion_links'][0]['criterion_id']='acceptance'
        self.request['criterion_links'][1]['criterion_id']='acceptance'
        self.error('DECISION_CRITERIA',validate_request,self.request,self.assessment)

    def test_unknown_critical_control(self):
        self.request['criterion_links'][0]['control_ids']=['not-a-control']
        self.error('DECISION_REFERENCE',validate_request,self.request,self.assessment)

    def test_invalid_requirement_and_duplicate_reference(self):
        self.request['criterion_links'][0]['requirement_ids']=['unknown']
        self.error('DECISION_REFERENCE',validate_request,self.request,self.assessment)
        self.request['criterion_links'][0]['requirement_ids']=['order-acceptance','order-acceptance']
        self.error('DECISION_REFERENCE',validate_request,self.request,self.assessment)

    def test_binding_cannot_point_at_unrelated_claim(self):
        self.request['evidence_bindings'][0]['claim_ids']=['partner-overview']
        self.error('DECISION_UNRELATED_EVIDENCE',validate_request,self.request,self.assessment)

    def test_scope_mismatch_not_disguised_as_evidence(self):
        self.request['evidence_bindings'][2]['claim_ids']=['sync-pattern']
        self.error('DECISION_UNRELATED_EVIDENCE',validate_request,self.request,self.assessment)

    def test_duplicate_claim_or_option_criterion_binding(self):
        self.request['evidence_bindings'][2]['claim_ids']=['api','api']
        self.error('DECISION_REFERENCE',validate_request,self.request,self.assessment)
        self.request['evidence_bindings'][2]['claim_ids']=['api']
        self.request['evidence_bindings'].append(copy.deepcopy(self.request['evidence_bindings'][2]))
        self.error('DECISION_LIMIT',validate_request,self.request,self.assessment)

    def test_missing_binding_is_visible_and_not_validated(self):
        self.request['evidence_bindings']=[x for x in self.request['evidence_bindings']
                                           if (x['option_id'],x['criterion_id']) != ('sync','service')]
        result=evaluate(self.request,PPTX,self.assessment_input)
        cell=next(x for x in result['matrix'] if x['option_id']=='sync' and x['criterion_id']=='service')
        self.assertEqual(cell['evidence_status'],'JUSTIFICATION_MISSING')
        self.assertEqual(result['status'],'REVISION_REQUIRED')

    def test_incomplete_other_alternative_prevents_comparison_readiness(self):
        self.request['evidence_bindings'] = [x for x in self.request['evidence_bindings']
                                               if (x['option_id'], x['criterion_id']) != ('durable','service')]
        outcome = evaluate(self.request, PPTX, self.assessment_input)
        cell = next(x for x in outcome['matrix'] if x['option_id']=='durable' and x['criterion_id']=='service')
        self.assertEqual(cell['evidence_status'],'JUSTIFICATION_MISSING')
        self.assertEqual(outcome['status'],'REVISION_REQUIRED')

    def test_unmapped_critical_control_blocks_readiness(self):
        self.request['criterion_links'][0]['control_ids']=['service']
        self.request['evidence_bindings']=[x for x in self.request['evidence_bindings'] if x['criterion_id']!='acceptance']
        result=evaluate(self.request,PPTX,self.assessment_input)
        self.assertEqual([x['id'] for x in result['unmapped_controls']],['ack'])
        self.assertEqual(result['status'],'REVISION_REQUIRED')

    def test_unmapped_requirement_is_reported(self):
        self.request['criterion_links'][0]['requirement_ids']=['order-identity']
        result=evaluate(self.request,PPTX,self.assessment_input)
        self.assertEqual(result['unmapped_requirements'],['order-acceptance'])
        self.assertEqual(result['status'],'REVISION_REQUIRED')

    def test_required_unfavorable_is_not_overridden_by_source_present(self):
        self.request['options']['alternatives'][0]['assessments'][2]['assessment']='unfavorable'
        result=evaluate(self.request,PPTX,self.assessment_input)
        cell=next(x for x in result['matrix'] if x['option_id']=='sync' and x['criterion_id']=='service')
        self.assertEqual(cell['architectural_judgement'],'POTENTIAL_MANDATORY_CONFLICT')
        self.assertEqual(result['status'],'REVISION_REQUIRED')

    def test_no_candidate_fails_review_gate_not_schema(self):
        self.request['options']['proposed_option']=None
        result=evaluate(self.request,PPTX,self.assessment_input)
        self.assertIsNone(result['candidate'])
        self.assertEqual(result['status'],'REVISION_REQUIRED')

    def test_clean_documentary_scope_still_not_architecturally_approved(self):
        # Build a deliberately small consistent case limited to the sourced ERP API claim.
        self.assessment_input['controls']=[x for x in self.assessment_input['controls'] if x['id']=='service']
        self.assessment_input['claims']=[x for x in self.assessment_input['claims'] if x['id']=='api']
        self.assessment_input['reconciliations']=[]
        self.request['assessment_sha256']=digest(self.assessment_input)
        self.request['brief']['requirements']=[x for x in self.request['brief']['requirements'] if x['id']=='erp-contract']
        for step in self.request['brief']['steps']:
            step['requirement_ids']=['erp-contract']
        self.request['options']['brief_sha256']=digest(self.request['brief'])
        self.request['options']['criteria']=[x for x in self.request['options']['criteria'] if x['id']=='service']
        for alternative in self.request['options']['alternatives']:
            alternative['assessments']=[x for x in alternative['assessments'] if x['criterion_id']=='service']
        self.request['criterion_links']=[x for x in self.request['criterion_links'] if x['criterion_id']=='service']
        self.request['evidence_bindings']=[x for x in self.request['evidence_bindings'] if x['criterion_id']=='service']
        self.request['options']['alternatives'][1]['assessments'][0]['assessment']='favorable'
        outcome=evaluate(self.request,PPTX,self.assessment_input)
        self.assertEqual(outcome['status'],'HUMAN_REVIEW_REQUIRED')
        self.assertEqual(outcome['human_approval'],'NOT_RECORDED')
        self.assertEqual(outcome['source_review_status'],'REVIEW_REQUIRED')
        self.assertEqual(outcome['risks'],[])

    def test_invalid_unapproved_field_and_classification(self):
        self.request['approved']=True
        self.error('CONTRACT_INVALID', validate_request, self.request,self.assessment)
        self.request.pop('approved')
        self.request['classification']='internal'
        self.error('DECISION_CLASSIFICATION',validate_request,self.request,self.assessment)

    def test_missing_original_or_oversized_review(self):
        path=self.root/'review.json'
        path.write_text('{}', encoding='utf-8', newline='\n')
        self.error('DECISION_LIMIT',run,path,PPTX,self.root/'not-found.json',self.root/'out')

    def test_local_outputs_have_no_auto_approval(self):
        out=self.root/'report'
        x=run(DECISION,PPTX,ASSESSMENT,out)
        self.assertEqual(x['matrix_rows'],6)
        self.assertEqual(sorted(y.name for y in out.iterdir()), ['ADR-DRAFT.md','ARCHITECTURE-DESIGN-ANNEX.md','DECISION-REVIEW.md','result.json'])
        self.assertIn('HUMAN_REVIEW_REQUIRED',(out/'ADR-DRAFT.md').read_text(encoding='utf-8'))
        self.error('OUTPUT_EXISTS',run,DECISION,PPTX,ASSESSMENT,out)
        self.assertNotIn('synthetic-orders.pptx',{y.name for y in out.iterdir()})

    def test_cli_smoke(self):
        out=self.root/'cli'
        cmd=[sys.executable,'-m','iaf','evaluate-decision','--file',str(DECISION),
             '--source',str(PPTX),'--assessment',str(ASSESSMENT),'--output',str(out)]
        proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True, encoding='utf-8')
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['status'],'REVISION_REQUIRED')

    def test_restricted_output_inside_git_is_refused(self):
        self.request['classification']='restricted'
        self.assessment_input['classification']='restricted'
        self.request['assessment_sha256']=digest(self.assessment_input)
        decision_file=self.root/'restricted.json'
        assessment_file=self.root/'restricted-assessment.json'
        decision_file.write_text(json.dumps(self.request), encoding='utf-8', newline='\n')
        assessment_file.write_text(json.dumps(self.assessment_input), encoding='utf-8', newline='\n')
        self.error('DECISION_RESTRICTED_GIT',run,decision_file,PPTX,assessment_file,ROOT/'restricted-report-should-not-exist')


if __name__=='__main__':
    unittest.main()
